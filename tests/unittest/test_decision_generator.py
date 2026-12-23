"""Unit and gcc runtime tests for core.decision and core.generator."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from core.decision import decide_all, decide_loop
from core.generator import generate


def find_line(code: str, needle: str) -> int:
    for idx, line in enumerate(code.splitlines(), start=1):
        if needle in line:
            return idx
    raise AssertionError(f"Could not find {needle!r} in code")


def compile_and_compare(seq_code: str, par_code: str, threads: int = 4, tol: float = 1e-6) -> None:
    env = dict(os.environ, OMP_NUM_THREADS=str(threads))
    with tempfile.TemporaryDirectory() as d:
        seq_c = os.path.join(d, "seq.c")
        par_c = os.path.join(d, "par.c")
        seq_exe = os.path.join(d, "seq")
        par_exe = os.path.join(d, "par")
        with open(seq_c, "w") as f:
            f.write(seq_code)
        with open(par_c, "w") as f:
            f.write(par_code)

        r_seq = subprocess.run(
            ["gcc", "-O2", seq_c, "-o", seq_exe, "-lm"],
            capture_output=True,
            text=True,
        )
        assert r_seq.returncode == 0, f"seq compile failed:\n{r_seq.stderr}"

        r_par = subprocess.run(
            ["gcc", "-O2", "-fopenmp", par_c, "-o", par_exe, "-lm"],
            capture_output=True,
            text=True,
        )
        assert r_par.returncode == 0, f"par compile failed:\n{r_par.stderr}\nCode:\n{par_code}"

        out_seq = subprocess.run([seq_exe], capture_output=True, text=True, env=env, check=True).stdout
        out_par = subprocess.run([par_exe], capture_output=True, text=True, env=env, check=True).stdout

        ta, tb = out_seq.split(), out_par.split()
        assert len(ta) == len(tb), f"token length mismatch: {out_seq!r} vs {out_par!r}"
        for x, y in zip(ta, tb):
            try:
                fx, fy = float(x), float(y)
                assert abs(fx - fy) <= tol * max(1.0, abs(fx), abs(fy)), (
                    f"value mismatch: {fx} vs {fy} ({out_seq!r} vs {out_par!r})"
                )
            except ValueError:
                assert x == y, f"token mismatch: {x!r} vs {y!r}"


class TestDecisionAndGenerator(unittest.TestCase):
    def test_independent_case(self) -> None:
        code = (
            "#include <stdio.h>\n"
            "#define N 1000\n"
            "int main(void) {\n"
            "    double a[N], b[N], c[N];\n"
            "    for (int i = 0; i < N; i++) { a[i] = i; b[i] = 2.0 * i; }\n"
            "    for (int i = 0; i < N; i++) {\n"
            "        c[i] = a[i] + b[i];\n"
            "    }\n"
            "    double s = 0.0;\n"
            "    for (int i = 0; i < N; i++) s += c[i];\n"
            '    printf("%.2f\\n", s);\n'
            "    return 0;\n"
            "}\n"
        )
        loop_line = find_line(code, "c[i] = a[i] + b[i];") - 1
        loops = [
            {
                "id": 1,
                "line": loop_line,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"a": "readonly", "b": "readonly", "c": "independent"},
                "reduction_ops": {},
                "atomic_lines": [],
                "blocking_reasons": [],
            }
        ]
        decisions = decide_all(loops)
        self.assertTrue(decisions[0]["parallelize"])
        self.assertEqual(decisions[0]["pragma"], "#pragma omp parallel for")

        par_code = generate(code, decisions)
        self.assertIn("#include <omp.h>", par_code)
        self.assertIn("#pragma omp parallel for", par_code)
        compile_and_compare(code, par_code)

    def test_private_temp_case(self) -> None:
        code = (
            "#include <stdio.h>\n"
            "#define N 1000\n"
            "int main(void) {\n"
            "    double a[N], c[N];\n"
            "    double t = 0.0;\n"
            "    for (int i = 0; i < N; i++) a[i] = i * 0.5;\n"
            "    for (int i = 0; i < N; i++) {\n"
            "        t = a[i] * 2.0;\n"
            "        c[i] = t + 1.0;\n"
            "    }\n"
            "    double s = 0.0;\n"
            "    for (int i = 0; i < N; i++) s += c[i];\n"
            '    printf("%.2f\\n", s);\n'
            "    return 0;\n"
            "}\n"
        )
        loop_line = find_line(code, "t = a[i] * 2.0;") - 1
        loops = [
            {
                "id": 1,
                "line": loop_line,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"a": "readonly", "c": "independent", "t": "private", "i": "private"},
                "reduction_ops": {},
                "atomic_lines": [],
                "blocking_reasons": [],
            }
        ]
        decisions = decide_all(loops)
        self.assertTrue(decisions[0]["parallelize"])
        # loop_var "i" must not be included in private(...)
        self.assertEqual(decisions[0]["pragma"], "#pragma omp parallel for private(t)")

        par_code = generate(code, decisions)
        compile_and_compare(code, par_code)

    def test_reduction_sum_case(self) -> None:
        code = (
            "#include <stdio.h>\n"
            "#define N 1000\n"
            "int main(void) {\n"
            "    double a[N];\n"
            "    for (int i = 0; i < N; i++) a[i] = i + 1.0;\n"
            "    double sum = 0.0;\n"
            "    for (int i = 0; i < N; i++) {\n"
            "        sum += a[i];\n"
            "    }\n"
            '    printf("%.2f\\n", sum);\n'
            "    return 0;\n"
            "}\n"
        )
        loop_line = find_line(code, "sum += a[i];") - 1
        loops = [
            {
                "id": 1,
                "line": loop_line,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"a": "readonly", "sum": "reduction"},
                "reduction_ops": {"sum": "+"},
                "atomic_lines": [],
                "blocking_reasons": [],
            }
        ]
        decisions = decide_all(loops)
        self.assertTrue(decisions[0]["parallelize"])
        self.assertEqual(decisions[0]["pragma"], "#pragma omp parallel for reduction(+:sum)")

        par_code = generate(code, decisions)
        compile_and_compare(code, par_code)

    def test_reduction_multi_op_case(self) -> None:
        code = (
            "#include <stdio.h>\n"
            "#define N 20\n"
            "int main(void) {\n"
            "    double a[N];\n"
            "    for (int i = 0; i < N; i++) a[i] = 1.0 + (i % 4) * 0.1;\n"
            "    double prod = 1.0;\n"
            "    double mx = a[0];\n"
            "    for (int i = 0; i < N; i++) {\n"
            "        prod *= a[i];\n"
            "        if (a[i] > mx) mx = a[i];\n"
            "    }\n"
            '    printf("%.6f %.6f\\n", prod, mx);\n'
            "    return 0;\n"
            "}\n"
        )
        loop_line = find_line(code, "prod *= a[i];") - 1
        loops = [
            {
                "id": 1,
                "line": loop_line,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"a": "readonly", "prod": "reduction", "mx": "reduction"},
                "reduction_ops": {"prod": "*", "mx": "max"},
                "atomic_lines": [],
                "blocking_reasons": [],
            }
        ]
        decisions = decide_all(loops)
        self.assertTrue(decisions[0]["parallelize"])
        self.assertEqual(
            decisions[0]["pragma"],
            "#pragma omp parallel for reduction(*:prod) reduction(max:mx)",
        )

        par_code = generate(code, decisions)
        compile_and_compare(code, par_code)

    def test_atomic_histogram_case(self) -> None:
        code = (
            "#include <stdio.h>\n"
            "#define N 5000\n"
            "#define BINS 10\n"
            "int main(void) {\n"
            "    int data[N];\n"
            "    int hist[BINS] = {0};\n"
            "    int bin = 0;\n"
            "    for (int i = 0; i < N; i++) data[i] = (i * 7 + 3) % BINS;\n"
            "    for (int i = 0; i < N; i++) {\n"
            "        bin = data[i];\n"
            "        hist[bin] += 1;\n"
            "    }\n"
            "    for (int b = 0; b < BINS; b++) printf(\"%d \", hist[b]);\n"
            '    printf("\\n");\n'
            "    return 0;\n"
            "}\n"
        )
        loop_line = find_line(code, "bin = data[i];") - 1
        atomic_line = find_line(code, "hist[bin] += 1;")
        loops = [
            {
                "id": 1,
                "line": loop_line,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"data": "readonly", "bin": "private", "hist": "atomic"},
                "reduction_ops": {},
                "atomic_lines": [atomic_line],
                "blocking_reasons": [],
            }
        ]
        decisions = decide_all(loops)
        self.assertTrue(decisions[0]["parallelize"])
        self.assertEqual(decisions[0]["pragma"], "#pragma omp parallel for private(bin)")
        self.assertEqual(decisions[0]["atomic_vars"], {"hist"})
        self.assertEqual(decisions[0]["atomic_pragmas"], [(atomic_line, "#pragma omp atomic")])

        par_code = generate(code, decisions)
        self.assertIn("        #pragma omp atomic\n        hist[bin] += 1;", par_code)
        compile_and_compare(code, par_code, threads=4)

    def test_skipped_cases_leave_code_unchanged(self) -> None:
        code = (
            "#include <stdio.h>\n"
            "int main(void) {\n"
            "    int a[10] = {0};\n"
            "    for (int i = 1; i < 10; i++) {\n"
            "        a[i] = a[i - 1] + 1;\n"
            "    }\n"
            "    return 0;\n"
            "}\n"
        )
        loop_line = find_line(code, "for (int i = 1;")
        skip_inputs = [
            # dependency.c
            {
                "id": 1,
                "line": loop_line,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"a": "blocking"},
                "reduction_ops": {},
                "atomic_lines": [],
                "blocking_reasons": ["writes a[i], reads a[i-1]"],
            },
            # indirect.c
            {
                "id": 2,
                "line": loop_line,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"a": "blocking", "b": "readonly"},
                "reduction_ops": {},
                "atomic_lines": [],
                "blocking_reasons": ["indirect access a[b[i]]"],
            },
            # break
            {
                "id": 3,
                "line": loop_line,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"a": "independent"},
                "reduction_ops": {},
                "atomic_lines": [],
                "blocking_reasons": ["contains break"],
            },
            # printf
            {
                "id": 4,
                "line": loop_line,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"a": "readonly"},
                "reduction_ops": {},
                "atomic_lines": [],
                "blocking_reasons": ["contains printf"],
            },
            # unknown variable class
            {
                "id": 5,
                "line": loop_line,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"a": "mystery"},
                "reduction_ops": {},
                "atomic_lines": [],
                "blocking_reasons": [],
            },
            # missing reduction operator
            {
                "id": 6,
                "line": loop_line,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"s": "reduction"},
                "reduction_ops": {},
                "atomic_lines": [],
                "blocking_reasons": [],
            },
            # unsupported reduction operator
            {
                "id": 7,
                "line": loop_line,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"s": "reduction"},
                "reduction_ops": {"s": "/"},
                "atomic_lines": [],
                "blocking_reasons": [],
            },
            # atomic variable without atomic_lines
            {
                "id": 8,
                "line": loop_line,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"hist": "atomic"},
                "reduction_ops": {},
                "atomic_lines": [],
                "blocking_reasons": [],
            },
        ]
        for loop in skip_inputs:
            with self.subTest(loop_id=loop["id"]):
                d = decide_loop(loop)
                self.assertFalse(d["parallelize"])
                self.assertIsNone(d["pragma"])
                self.assertTrue(d["reason"])
                out = generate(code, [d])
                self.assertEqual(out, code)
                self.assertNotIn("#include <omp.h>", out)

    def test_nested_loops_skip_inner_when_outer_parallel(self) -> None:
        code = (
            "#include <stdio.h>\n"
            "int main(void) {\n"
            "    int a[4][4];\n"
            "    for (int i = 0; i < 4; i++) {\n"
            "        for (int j = 0; j < 4; j++) {\n"
            "            a[i][j] = i + j;\n"
            "        }\n"
            "    }\n"
            "    return 0;\n"
            "}\n"
        )
        outer_line = find_line(code, "for (int i = 0;")
        inner_line = find_line(code, "for (int j = 0;")
        # Deliberately pass inner loop before outer loop to test parent-first ordering.
        loops = [
            {
                "id": 2,
                "line": inner_line,
                "loop_var": "j",
                "parent_id": 1,
                "classes": {"a": "independent"},
                "reduction_ops": {},
                "atomic_lines": [],
                "blocking_reasons": [],
            },
            {
                "id": 1,
                "line": outer_line,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"a": "independent"},
                "reduction_ops": {},
                "atomic_lines": [],
                "blocking_reasons": [],
            },
        ]
        decisions = decide_all(loops)
        # Returned in original order: [inner, outer]
        self.assertEqual(decisions[0]["id"], 2)
        self.assertFalse(decisions[0]["parallelize"])
        self.assertIn("outer loop 1", decisions[0]["reason"])
        self.assertEqual(decisions[1]["id"], 1)
        self.assertTrue(decisions[1]["parallelize"])

        par_code = generate(code, decisions)
        self.assertEqual(par_code.count("#pragma omp parallel for"), 1)
        self.assertIn("    #pragma omp parallel for\n    for (int i = 0; i < 4; i++) {", par_code)

    def test_multi_loop_bottom_to_top_indentation(self) -> None:
        code = (
            "#include <stdio.h>\n"
            "int main(void) {\n"
            "    int a[10] = {0}, b[10] = {0}, sum = 0;\n"
            "    for (int i = 0; i < 10; i++) {\n"
            "        a[i] = i;\n"
            "    }\n"
            "    for (int i = 1; i < 10; i++) {\n"
            "        a[i] = a[i - 1] + 1;\n"
            "    }\n"
            "    for (int i = 0; i < 10; i++) {\n"
            "        sum += b[i];\n"
            "    }\n"
            '    printf("%d\\n", sum);\n'
            "    return 0;\n"
            "}\n"
        )
        l1 = find_line(code, "a[i] = i;") - 1
        l2 = find_line(code, "a[i] = a[i - 1] + 1;") - 1
        l3 = find_line(code, "sum += b[i];") - 1
        loops = [
            {
                "id": 1,
                "line": l1,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"a": "independent"},
                "reduction_ops": {},
                "atomic_lines": [],
                "blocking_reasons": [],
            },
            {
                "id": 2,
                "line": l2,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"a": "blocking"},
                "reduction_ops": {},
                "atomic_lines": [],
                "blocking_reasons": ["writes a[i], reads a[i-1]"],
            },
            {
                "id": 3,
                "line": l3,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"b": "readonly", "sum": "reduction"},
                "reduction_ops": {"sum": "+"},
                "atomic_lines": [],
                "blocking_reasons": [],
            },
        ]
        decisions = decide_all(loops)
        par_code = generate(code, decisions)
        lines = par_code.splitlines()

        i1 = lines.index("    #pragma omp parallel for")
        self.assertEqual(lines[i1 + 1], "    for (int i = 0; i < 10; i++) {")
        i3 = lines.index("    #pragma omp parallel for reduction(+:sum)")
        self.assertEqual(lines[i3 + 1], "    for (int i = 0; i < 10; i++) {")
        self.assertEqual(lines[i3 + 2], "        sum += b[i];")
        # Skipped loop must remain untouched
        i2 = lines.index("    for (int i = 1; i < 10; i++) {")
        self.assertNotIn("pragma", lines[i2 - 1])

    def test_header_dedup_and_restore_includes(self) -> None:
        # Existing #include <omp.h> must not be duplicated.
        code_with_omp = (
            "#include <stdio.h>\n"
            "#include <omp.h>\n"
            "int main(void) {\n"
            "    int a[4];\n"
            "    for (int i = 0; i < 4; i++) a[i] = i;\n"
            "    return 0;\n"
            "}\n"
        )
        d = decide_loop(
            {
                "id": 1,
                "line": find_line(code_with_omp, "for (int i = 0;"),
                "loop_var": "i",
                "parent_id": None,
                "classes": {"a": "independent"},
                "reduction_ops": {},
                "atomic_lines": [],
                "blocking_reasons": [],
            }
        )
        out = generate(code_with_omp, [d])
        self.assertEqual(out.count("#include <omp.h>"), 1)

        # Stripped includes passed via includes=[...] are restored cleanly with <omp.h>.
        stripped_code = (
            "int main(void) {\n"
            "    int a[4];\n"
            "    for (int i = 0; i < 4; i++) a[i] = i;\n"
            "    return 0;\n"
            "}\n"
        )
        d2 = decide_loop(
            {
                "id": 1,
                "line": find_line(stripped_code, "for (int i = 0;"),
                "loop_var": "i",
                "parent_id": None,
                "classes": {"a": "independent"},
                "reduction_ops": {},
                "atomic_lines": [],
                "blocking_reasons": [],
            }
        )
        out2 = generate(stripped_code, [d2], includes=["#include <stdio.h>", "#include <math.h>"])
        self.assertTrue(out2.startswith("#include <stdio.h>\n#include <math.h>\n#include <omp.h>\n"))
        self.assertIn("    #pragma omp parallel for\n    for (int i = 0; i < 4; i++) a[i] = i;", out2)

    def test_firstprivate_lastprivate_and_collapse2(self) -> None:
        # firstprivate
        fp_code = (
            "#include <stdio.h>\n"
            "#define N 100\n"
            "int main(void) {\n"
            "    int a[N], b[N];\n"
            "    int offset = 10;\n"
            "    for (int i = 0; i < N; i++) a[i] = i;\n"
            "    for (int i = 0; i < N; i++) {\n"
            "        int local = offset;\n"
            "        offset = local + 5;\n"
            "        b[i] = a[i] + offset;\n"
            "        offset = local;\n"
            "    }\n"
            "    int s = 0;\n"
            "    for (int i = 0; i < N; i++) s += b[i];\n"
            '    printf("%d\\n", s);\n'
            "    return 0;\n"
            "}\n"
        )
        fp_loop = {
            "id": 1,
            "line": find_line(fp_code, "int local = offset;") - 1,
            "loop_var": "i",
            "parent_id": None,
            "classes": {"a": "readonly", "b": "independent", "offset": "firstprivate"},
            "reduction_ops": {},
            "atomic_lines": [],
            "blocking_reasons": [],
        }
        fp_dec = decide_all([fp_loop])
        self.assertEqual(fp_dec[0]["pragma"], "#pragma omp parallel for firstprivate(offset)")
        compile_and_compare(fp_code, generate(fp_code, fp_dec))

        # lastprivate
        lp_code = (
            "#include <stdio.h>\n"
            "#define N 100\n"
            "int main(void) {\n"
            "    int a[N];\n"
            "    int last_val = 0;\n"
            "    for (int i = 0; i < N; i++) a[i] = i * 3 + 1;\n"
            "    for (int i = 0; i < N; i++) {\n"
            "        last_val = a[i];\n"
            "    }\n"
            '    printf("%d\\n", last_val);\n'
            "    return 0;\n"
            "}\n"
        )
        lp_loop = {
            "id": 1,
            "line": find_line(lp_code, "last_val = a[i];") - 1,
            "loop_var": "i",
            "parent_id": None,
            "classes": {"a": "readonly", "last_val": "lastprivate"},
            "reduction_ops": {},
            "atomic_lines": [],
            "blocking_reasons": [],
        }
        lp_dec = decide_all([lp_loop])
        self.assertEqual(lp_dec[0]["pragma"], "#pragma omp parallel for lastprivate(last_val)")
        compile_and_compare(lp_code, generate(lp_code, lp_dec))

        # collapse(2)
        c2_code = (
            "#include <stdio.h>\n"
            "#define R 16\n"
            "#define C 16\n"
            "int main(void) {\n"
            "    int a[R][C], b[R][C], c[R][C];\n"
            "    for (int i = 0; i < R; i++) for (int j = 0; j < C; j++) { a[i][j] = i; b[i][j] = j; }\n"
            "    for (int i = 0; i < R; i++) {\n"
            "        for (int j = 0; j < C; j++) {\n"
            "            c[i][j] = a[i][j] + b[i][j];\n"
            "        }\n"
            "    }\n"
            "    int s = 0;\n"
            "    for (int i = 0; i < R; i++) s += c[i][i];\n"
            '    printf("%d\\n", s);\n'
            "    return 0;\n"
            "}\n"
        )
        c2_outer = find_line(c2_code, "for (int i = 0; i < R; i++) {")
        c2_inner = find_line(c2_code, "for (int j = 0; j < C; j++) {")
        c2_loops = [
            {
                "id": 1,
                "line": c2_outer,
                "loop_var": "i",
                "parent_id": None,
                "classes": {"a": "readonly", "b": "readonly", "c": "independent", "j": "private"},
                "reduction_ops": {},
                "atomic_lines": [],
                "blocking_reasons": [],
                "collapse": 2,
                "collapsed_loop_vars": ["j"],
            },
            {
                "id": 2,
                "line": c2_inner,
                "loop_var": "j",
                "parent_id": 1,
                "classes": {"a": "readonly", "b": "readonly", "c": "independent"},
                "reduction_ops": {},
                "atomic_lines": [],
                "blocking_reasons": [],
            },
        ]
        c2_dec = decide_all(c2_loops)
        self.assertEqual(c2_dec[0]["pragma"], "#pragma omp parallel for collapse(2)")
        self.assertFalse(c2_dec[1]["parallelize"])
        compile_and_compare(c2_code, generate(c2_code, c2_dec))


if __name__ == "__main__":
    unittest.main()
