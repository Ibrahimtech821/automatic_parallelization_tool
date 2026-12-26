"""Full-pipeline tests and coverage table for tests/cases/*.c."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from main import parallelize
from core.verifier import verify

CASES_DIR = Path(__file__).resolve().parent / "cases"

# (filename, pattern_name, target_loop_index, expected_parallel, expected_substrings)
CASES: list[tuple[str, str, int, bool, list[str]]] = [
    ("independent.c", "Independent", 1, True, ["parallel for"]),
    ("private_temp.c", "Private temp", 1, True, ["parallel for", "private(t)"]),
    ("reduction.c", "Reduction (+)", 1, True, ["parallel for", "reduction(+:sum)"]),
    (
        "reduction_multi.c",
        "Reduction (*, max)",
        1,
        True,
        ["parallel for", "reduction(*:prod)", "reduction(max:mx)"],
    ),
    (
        "atomic_hist.c",
        "Atomic / critical",
        1,
        True,
        ["parallel for", "private(bin)", "#pragma omp atomic"],
    ),
    (
        "array_reduction.c",
        "Array reduction",
        1,
        True,
        ["parallel for", "reduction(+:hist[:16])"],
    ),
    (
        "atomic_braceless.c",
        "Atomic (no braces)",
        1,
        True,
        ["parallel for", "#pragma omp atomic"],
    ),
    ("dependency.c", "Loop-carried dep", 1, False, []),
    ("indirect.c", "Indirect access", 1, False, []),
    ("break_skip.c", "Early break", 1, False, []),
    ("printf_skip.c", "printf I/O", 1, False, []),
    ("firstprivate.c", "firstprivate", 1, True, ["parallel for", "firstprivate(offset)"]),
    ("lastprivate.c", "lastprivate", 1, True, ["parallel for", "lastprivate(last_val)"]),
    ("collapse2.c", "collapse(2)", 2, True, ["parallel for", "collapse(2)"]),
    ("pure_math.c", "Pure math (<math.h>)", 1, True, ["parallel for"]),
    ("non_canonical.c", "Non-canonical loop", 1, False, []),
    ("non_trivial_sub.c", "Non-trivial subscript", 1, False, []),
    ("global_write.c", "Global write", 1, False, []),
    ("anti_dep.c", "Anti-dependency", 1, False, []),
    ("return_skip.c", "Early return", 1, False, []),
    ("pointer_alias.c", "Pointer aliasing", 0, False, []),
    ("scalar_dep.c", "Scalar loop-carried dep", 0, False, []),
    ("cond_private_dep.c", "Conditional private dep", 0, False, []),
]


def run_case(spec: tuple[str, str, int, bool, list[str]]) -> dict:
    filename, pattern, target_idx, expected_parallel, expected_substrings = spec
    path = CASES_DIR / filename
    code = path.read_text()

    new_code, _report, loops = parallelize(code, filename=filename)
    verification = verify(code, new_code)

    target_loop = loops[target_idx]
    decision = target_loop["decision"]
    static_row = target_loop["verification"]

    errors: list[str] = []

    actual_parallel = bool(decision.get("parallelize"))
    if actual_parallel != expected_parallel:
        errors.append(
            f"expected parallelize={expected_parallel}, got {actual_parallel} "
            f"(reason: {decision.get('reason')!r})"
        )

    pragma_text = decision.get("pragma") or ""
    for needle in expected_substrings:
        if needle.startswith("#pragma omp atomic") or needle.startswith("#pragma omp critical"):
            if needle not in new_code:
                errors.append(f"missing {needle!r} in generated code")
        elif needle not in pragma_text:
            errors.append(f"missing {needle!r} in pragma {pragma_text!r}")

    expected_check = "PASS" if expected_parallel else "SKIPPED"
    if static_row["check"] != expected_check:
        errors.append(
            f"target loop static check={static_row['check']!r} "
            f"(expected {expected_check!r}, details={static_row['details']!r})"
        )

    for row in verification["static"]:
        if row["check"] == "FAIL":
            errors.append(f"loop {row['loop']} static FAIL: {row['details']}")

    output_ok = bool(verification["output"]["ok"])
    if not output_ok:
        errors.append(f"output check failed: {verification['output']['text']}")

    return {
        "file": filename,
        "pattern": pattern,
        "expected": "PAR" if expected_parallel else "SKIP",
        "decision": "PAR" if actual_parallel else "SKIP",
        "pragma": pragma_text or "none",
        "static": static_row["check"],
        "output": "PASS" if output_ok else "FAIL",
        "output_text": verification["output"]["text"],
        "ok": not errors,
        "errors": errors,
        "reason": decision.get("reason", ""),
    }


def print_coverage_table(results: list[dict]) -> None:
    print(
        f"\n{'Case':<20}{'Pattern':<20}{'Exp':<6}{'Got':<6}"
        f"{'Static':<9}{'Output':<8}{'Status':<7}Pragma / Reason"
    )
    print("-" * 120)
    for r in results:
        status = "OK" if r["ok"] else "FAIL"
        detail = r["pragma"] if r["decision"] == "PAR" else f"skipped: {r['reason']}"
        print(
            f"{r['file']:<20}{r['pattern']:<20}{r['expected']:<6}{r['decision']:<6}"
            f"{r['static']:<9}{r['output']:<8}{status:<7}{detail}"
        )
        for err in r["errors"]:
            print(f"    -> {err}")


class TestClassifierCases(unittest.TestCase):
    def test_all_cases(self) -> None:
        for spec in CASES:
            with self.subTest(case=spec[0]):
                res = run_case(spec)
                self.assertTrue(
                    res["ok"],
                    f"{res['file']} failed: {'; '.join(res['errors'])}",
                )


def main() -> int:
    results = [run_case(spec) for spec in CASES]
    print_coverage_table(results)
    passed = sum(1 for r in results if r["ok"])
    total = len(results)
    print(f"\nSummary: {passed}/{total} cases passed.")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
