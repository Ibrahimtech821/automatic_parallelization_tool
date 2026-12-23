"""Verify generated OpenMP code loop by loop and check whole-program output."""
from __future__ import annotations

import re

from .access_collector import collect_all
from .classifier import classify_all
from .decision import decide_all
from .loop_finder import find_loops
from .parser import parse_code
from .profiler import OUTPUT_THREADS, TOLERANCE, check_output


def _blank_omp_pragmas(code: str) -> str:
    """Remove OMP pragmas while preserving line numbers for re-analysis."""
    lines = code.splitlines()
    cleaned = [
        "" if line.lstrip().startswith("#pragma omp") else line
        for line in lines
    ]
    return "\n".join(cleaned) + ("\n" if code.endswith("\n") else "")


def parse_pragma(pragma: str) -> dict:
    """Parse OpenMP clauses from an actual #pragma omp line."""
    collapse_match = re.search(r"\bcollapse\(\s*(\d+)\s*\)", pragma)
    result = {
        "parallel_for": bool(re.search(r"\bparallel\s+for\b", pragma)),
        "privates": set(),
        "firstprivates": set(),
        "lastprivates": set(),
        "collapse": int(collapse_match.group(1)) if collapse_match else None,
        "reductions": {},
    }
    for match in re.finditer(r"\bprivate\(([^)]*)\)", pragma):
        for name in match.group(1).split(","):
            if name.strip():
                result["privates"].add(name.strip())
    for match in re.finditer(r"\bfirstprivate\(([^)]*)\)", pragma):
        for name in match.group(1).split(","):
            if name.strip():
                result["firstprivates"].add(name.strip())
    for match in re.finditer(r"\blastprivate\(([^)]*)\)", pragma):
        for name in match.group(1).split(","):
            if name.strip():
                result["lastprivates"].add(name.strip())
    reduction = re.compile(
        r"\breduction\(\s*(min|max|&&|\|\||[+\-*&|^])\s*:\s*([^)]*)\)"
    )
    for match in reduction.finditer(pragma):
        for name in match.group(2).split(","):
            if name.strip():
                result["reductions"][name.strip()] = match.group(1)
    return result


def _actual_pragmas(lines: list[str], for_line: int) -> tuple[str | None, list[str]]:
    """Read OMP pragmas written directly above a for statement (1-based line)."""
    pragmas = []
    idx = for_line - 2
    while idx >= 0 and lines[idx].strip().startswith("#pragma omp"):
        pragmas.append(lines[idx].strip())
        idx -= 1
    pragmas.reverse()
    parallel = next(
        (p for p in pragmas if re.search(r"\bparallel\s+for\b", p)), None
    )
    atomics = [
        p for p in pragmas if re.search(r"\b(atomic|critical)\b", p)
    ]
    return parallel, atomics


def _is_atomic_pragma(line: str) -> bool:
    return bool(re.search(r"#pragma\s+omp\s+(atomic|critical)\b", line.strip()))


def verify_loop(loop: dict, decision: dict, generated_lines: list[str]) -> dict:
    """Compare one classified loop's requirements with the written pragma."""
    line = loop["line"]
    actual, _ = _actual_pragmas(generated_lines, line)
    parsed = parse_pragma(actual or "")
    display = actual.replace("#pragma omp ", "") if actual else "none"

    def row(check: str, details: str) -> dict:
        return {
            "loop": loop.get("id"),
            "line": line,
            "pragma": display,
            "check": check,
            "details": details,
        }

    if not decision.get("parallelize") or loop.get("blocking_reasons"):
        if parsed["parallel_for"]:
            reason = decision.get("reason") or "; ".join(loop.get("blocking_reasons", []))
            return row("FAIL", f"loop must not be parallelized: {reason}")
        reason = decision.get("reason") or "kept sequential"
        return row("SKIPPED", reason)

    if not parsed["parallel_for"]:
        return row("FAIL", "missing #pragma omp parallel for")

    index = loop.get("loop_var")
    excluded_privates = {index, *loop.get("collapsed_loop_vars", [])}
    required_privates = sorted(
        name for name, cls in loop.get("classes", {}).items()
        if cls == "private" and name not in excluded_privates
    )
    for name in required_privates:
        if name not in parsed["privates"]:
            return row("FAIL", f"{name}: needs private(...)")

    required_firstprivates = sorted(
        name for name, cls in loop.get("classes", {}).items()
        if cls == "firstprivate"
    )
    for name in required_firstprivates:
        if name not in parsed["firstprivates"]:
            return row("FAIL", f"{name}: needs firstprivate(...)")

    required_lastprivates = sorted(
        name for name, cls in loop.get("classes", {}).items()
        if cls == "lastprivate"
    )
    for name in required_lastprivates:
        if name not in parsed["lastprivates"]:
            return row("FAIL", f"{name}: needs lastprivate(...)")

    expected_collapse = decision.get("collapse")
    if expected_collapse is not None and parsed["collapse"] != expected_collapse:
        return row("FAIL", f"needs collapse({expected_collapse})")

    reduction_ops = decision.get("reduction_ops", {})
    reduction_targets = decision.get("reduction_targets", {})
    for name, op in sorted(reduction_ops.items()):
        target = reduction_targets.get(name, name)
        if parsed["reductions"].get(target) != op:
            return row("FAIL", f"{name}: needs reduction({op}:{target})")

    for atomic_line, _ in decision.get("atomic_pragmas", []):
        if not (2 <= atomic_line <= len(generated_lines)) or not _is_atomic_pragma(
            generated_lines[atomic_line - 2]
        ):
            return row("FAIL", f"needs atomic/critical pragma at line {atomic_line - 1}")

    return row("PASS", "pragma matches the analysis")


def verify_static(generated_code: str) -> list[dict]:
    """Re-run the classifier on generated code and check every written pragma."""
    try:
        sanitized = _blank_omp_pragmas(generated_code)
        ast = parse_code(sanitized)
        loops = find_loops(ast)
        classified = classify_all(collect_all(loops))
        decisions = decide_all(classified)
        generated_lines = generated_code.splitlines()
        return [
            verify_loop(loop, decision, generated_lines)
            for loop, decision in zip(classified, decisions)
        ]
    except Exception as exc:
        return [{
            "loop": 1, "line": 0, "pragma": "none",
            "check": "FAIL", "details": f"could not analyze generated code: {exc}",
        }]


def verify(
    original_code: str,
    generated_code: str,
    threads=OUTPUT_THREADS,
    runs_per_count: int = 3,
    tolerance: float = TOLERANCE,
) -> dict:
    """Run the static per-loop check and the whole-program output check."""
    static = verify_static(generated_code)
    output = check_output(
        original_code, generated_code,
        threads=threads, runs_per_count=runs_per_count, tolerance=tolerance,
    )
    return {
        "static": static,
        "output": output,
        "ok": all(row["check"] != "FAIL" for row in static) and output["ok"],
    }
