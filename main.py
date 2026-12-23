"""Auto-parallelizer entry point: pipeline, report, verification and timing."""
from __future__ import annotations

from pathlib import Path

from core.parser import parse_code, source_info
from core.loop_finder import find_loops
from core.access_collector import collect_all
from core.classifier import classify_all
from core.decision import decide_all
from core.generator import generate
from core.report import build_report
from core.verifier import verify
from core.profiler import compare

THREADS = 4
RUNS = 5
PROGRAMS_DIR = Path("benchmarks/programs")


def parallelize(code: str, filename: str = "input.c") -> tuple[str, str, list[dict]]:
    """Run the whole pipeline, report decisions and verify the generated code.

    Returns ``(new_code, report, loops)``. ``report`` contains the decision
    report followed by the whole-program output-check summary; ``loops`` has
    one dictionary per loop with its ``decision`` and ``verification`` row.
    """
    ast = parse_code(code, filename=filename)
    loops = find_loops(ast)
    accesses = collect_all(loops)
    classified = classify_all(accesses)
    decisions = decide_all(classified)
    new_code = generate(code, decisions, includes=source_info(ast).get("includes"))

    report = build_report(decisions)
    verification = verify(code, new_code)
    for loop, decision, row in zip(loops, decisions, verification["static"]):
        loop["decision"] = decision
        loop["verification"] = row

    output_text = verification["output"]["text"]
    if report and output_text:
        report = f"{report}\n{output_text}"
    elif output_text:
        report = output_text

    return new_code, report, loops


def process_file(filename: Path) -> None:
    print(f"\n{'=' * 60}")
    print(f"Processing: {filename.name}")
    print(f"{'=' * 60}")

    code = filename.read_text()
    new_code, report, loops = parallelize(code, filename=filename.name)

    parallel_filename = filename.with_name(f"{filename.stem}_parallel.c")
    parallel_filename.write_text(new_code)

    print("\n--- Decisions ---")
    print(report)

    print("\n--- Verification ---")
    print(f"{'Loop':<5}{'Line':<6}{'Pragma':<50}{'Check':<9}Details")
    for loop in loops:
        row = loop.get("verification")
        if row is None:
            continue
        print(
            f"{row['loop']:<5}{row['line']:<6}{row['pragma']:<50}"
            f"{row['check']:<9}{row['details']}"
        )

    result = compare(code, new_code, threads=THREADS, runs=RUNS)
    print("\n--- Results ---")
    for note in result["notes"]:
        print(f"Note: {note}")
    if result["error"]:
        print(f"Timing failed: {result['error']}")
        return

    par = result["parallel"].get(THREADS, {})
    seq = result["sequential"] or {}
    print(f"Profiler tool:     {result['tool']}")
    print(f"Outputs match:     {result['output_match']}")
    print(f"Sequential time:   {seq.get('time', 0.0):.4f} s")
    print(f"Parallel time:     {par.get('time', 0.0):.4f} s")
    print(f"Speedup:           {par.get('speedup', 0.0):.2f}x")
    print(f"Efficiency:        {par.get('efficiency', 0.0) * 100:.2f}%")


if __name__ == "__main__":
    files = sorted(
        file for file in PROGRAMS_DIR.glob("*.c")
        if not file.stem.endswith("_parallel")
    )

    for file in files:
        try:
            process_file(file)
        except Exception as e:
            print(f"Failed to process {file.name}: {e}")

    print("\nAll programs processed.")
