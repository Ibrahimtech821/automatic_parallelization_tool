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
OUTPUT_DIR = Path("output")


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


def parallel_output_path(seq_path: Path, output_dir: Path = OUTPUT_DIR) -> Path:
    """Map program1_seq.c -> output/program1_parallel.c, test.c -> output/test_parallel.c."""
    stem = seq_path.stem[:-4] if seq_path.stem.endswith("_seq") else seq_path.stem
    return output_dir / f"{stem}_parallel.c"


def _select_files(files: list[Path]) -> list[Path]:
    print("\nAvailable sequential programs:")
    for idx, f in enumerate(files, start=1):
        print(f"  {idx}) {f.name}")
    print("  0) All files")

    by_name = {f.name: f for f in files}
    while True:
        choice = input("\nSelect file number (or 0 for all): ").strip()
        if choice == "0" or choice.lower() == "all":
            return files
        if choice.isdigit():
            num = int(choice)
            if 1 <= num <= len(files):
                return [files[num - 1]]
        if choice in by_name:
            return [by_name[choice]]
        print(f"Invalid choice {choice!r}. Enter 0-{len(files)} or a filename.")


def _ask_threads(default: int = THREADS) -> int:
    while True:
        raw = input(f"How many threads for perf? [default: {default}]: ").strip()
        if not raw:
            return default
        if raw.isdigit() and int(raw) >= 1:
            return int(raw)
        print("Please enter a positive integer (e.g. 1, 2, 4, 8).")


def process_file(filename: Path, threads: int = THREADS) -> None:
    print(f"\n{'=' * 60}")
    print(f"Processing: {filename.name} (threads={threads})")
    print(f"{'=' * 60}")

    code = filename.read_text()
    new_code, report, loops = parallelize(code, filename=filename.name)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    parallel_filename = parallel_output_path(filename, OUTPUT_DIR)
    parallel_filename.write_text(new_code)
    print(f"Saved parallel code: {parallel_filename}")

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

    result = compare(code, new_code, threads=threads, runs=RUNS)
    print("\n--- Results ---")
    for note in result["notes"]:
        print(f"Note: {note}")
    if result["error"]:
        print(f"Timing failed: {result['error']}")
        return

    par = result["parallel"].get(threads, {})
    seq = result["sequential"] or {}
    print(f"Profiler tool:     {result['tool']}")
    print(f"Threads:           {threads}")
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

    if not files:
        print(f"No sequential .c files found in {PROGRAMS_DIR}")
    else:
        selected_files = _select_files(files)
        selected_threads = _ask_threads(default=THREADS)

        for file in selected_files:
            try:
                process_file(file, threads=selected_threads)
            except Exception as e:
                print(f"Failed to process {file.name}: {e}")

        print("\nDone.")
