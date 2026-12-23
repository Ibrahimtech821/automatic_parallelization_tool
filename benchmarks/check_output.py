"""Compare sequential vs generated parallel C program outputs across thread counts."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.profiler import OUTPUT_THREADS, check_output  # noqa: E402

PROGRAMS_DIR = PROJECT_ROOT / "benchmarks" / "programs"
OUTPUT_DIR = PROJECT_ROOT / "output"


def _find_parallel_path(seq_path: Path, output_dir: Path = OUTPUT_DIR) -> Path:
    """Look up output/<stem_without_seq>_parallel.c, falling back to output/<stem>_parallel.c."""
    if seq_path.stem.endswith("_seq"):
        preferred = output_dir / f"{seq_path.stem[:-4]}_parallel.c"
        fallback = output_dir / f"{seq_path.stem}_parallel.c"
        if preferred.exists():
            return preferred
        if fallback.exists():
            return fallback
        return preferred
    return output_dir / f"{seq_path.stem}_parallel.c"


def _select_files(seq_files: list[Path]) -> list[Path]:
    print("\nAvailable files to check:")
    for idx, seq_path in enumerate(seq_files, start=1):
        par_path = _find_parallel_path(seq_path)
        par_rel = par_path.relative_to(PROJECT_ROOT) if par_path.is_relative_to(PROJECT_ROOT) else par_path
        print(f"  {idx}) {seq_path.name} -> {par_rel}")
    print("  0) All files")

    by_name = {p.name: p for p in seq_files}
    while True:
        choice = input("\nSelect file number (or 0 for all): ").strip()
        if choice == "0" or choice.lower() == "all":
            return seq_files
        if choice.isdigit():
            num = int(choice)
            if 1 <= num <= len(seq_files):
                return [seq_files[num - 1]]
        if choice in by_name:
            return [by_name[choice]]
        print(f"Invalid choice {choice!r}. Enter 0-{len(seq_files)} or a filename.")


def _ask_threads(default: tuple[int, ...] = OUTPUT_THREADS) -> tuple[int, ...]:
    default_str = " ".join(str(t) for t in default)
    while True:
        raw = input(
            f"How many threads to test? (e.g. 4 or 2 4 8) [default: {default_str}]: "
        ).strip()
        if not raw:
            return default
        parts = [p for p in re.split(r"[\s,]+", raw) if p]
        if parts and all(p.isdigit() and int(p) >= 1 for p in parts):
            return tuple(int(p) for p in parts)
        print("Please enter one or more positive integers (e.g. 4 or 2 4 8).")


def _check_pair(seq_path: Path, par_path: Path, threads: tuple[int, ...], runs: int) -> bool:
    if not seq_path.exists():
        print(f"[FAIL] {seq_path.name}: sequential file not found ({seq_path})")
        return False
    if not par_path.exists():
        print(f"[FAIL] {seq_path.name}: parallel file not found ({par_path})")
        return False

    result = check_output(
        seq_path.read_text(),
        par_path.read_text(),
        threads=threads,
        runs_per_count=runs,
    )
    tag = "PASS" if result["ok"] else "FAIL"
    print(f"[{tag}] {seq_path.name} vs {par_path.name}: {result['text']}")
    if not result["ok"]:
        for row in result["results"]:
            if row["status"] != "PASS":
                print(f"       {row['threads']} threads: {row['details']}")
    return result["ok"]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check sequential vs parallel program outputs across thread counts."
    )
    parser.add_argument("seq", nargs="?", type=Path, help="Sequential C source file")
    parser.add_argument("par", nargs="?", type=Path, help="Parallel C source file")
    parser.add_argument(
        "--threads",
        nargs="+",
        type=int,
        default=None,
        help="Thread counts to test (default: prompt interactively, or 2 4 8)",
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=3,
        help="Runs per thread count (default: 3)",
    )
    args = parser.parse_args()

    if (args.seq is None) != (args.par is None):
        parser.error("Provide both <seq.c> and <par.c>, or neither to choose interactively.")

    if args.seq is not None and args.par is not None:
        threads = tuple(args.threads) if args.threads is not None else OUTPUT_THREADS
        ok = _check_pair(args.seq, args.par, threads, args.runs)
        return 0 if ok else 1

    seq_files = sorted(
        p for p in PROGRAMS_DIR.glob("*.c")
        if not p.stem.endswith("_parallel")
    )
    if not seq_files:
        print(f"No sequential .c files found in {PROGRAMS_DIR}")
        return 0

    selected_files = _select_files(seq_files)
    threads = tuple(args.threads) if args.threads is not None else _ask_threads(OUTPUT_THREADS)

    print()
    all_ok = True
    for seq_path in selected_files:
        par_path = _find_parallel_path(seq_path)
        if not _check_pair(seq_path, par_path, threads, args.runs):
            all_ok = False
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
