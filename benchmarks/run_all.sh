#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_ROOT"

mkdir -p output

CHOICE="${1:-}"
if [ -z "$CHOICE" ]; then
  echo ""
  echo "Available benchmark programs:"
  mapfile -t PROGS < <(find benchmarks/programs -maxdepth 1 -name '*.c' ! -name '*_parallel.c' -printf '%f\n' | sort)
  if [ "${#PROGS[@]}" -eq 0 ]; then
    echo "No sequential .c files found in benchmarks/programs"
    exit 0
  fi
  i=1
  for f in "${PROGS[@]}"; do
    echo "  ${i}) ${f}"
    i=$((i + 1))
  done
  echo "  0) All files"
  echo ""
  read -r -p "Select file number (or 0 for all): " CHOICE
fi

python3 - "$CHOICE" <<'EOF'
import csv
import subprocess
import sys
from pathlib import Path

project_root = Path.cwd()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from core.profiler import compare, run_gprof
from main import parallel_output_path, parallelize

PROGRAMS_DIR = project_root / "benchmarks" / "programs"
OUTPUT_DIR = project_root / "output"
RESULTS_CSV = project_root / "benchmarks" / "results.csv"
THREADS = (1, 2, 4, 8)
RUNS = 5

programs = sorted(
    p for p in PROGRAMS_DIR.glob("*.c")
    if not p.stem.endswith("_parallel")
)

if not programs:
    print(f"No sequential .c files found in {PROGRAMS_DIR}")
    sys.exit(0)


def select_programs(files: list[Path], cli_arg: str | None) -> list[Path]:
    by_name = {f.name: f for f in files}
    if cli_arg is not None:
        if cli_arg == "0" or cli_arg.lower() == "all":
            return files
        if cli_arg.isdigit() and 1 <= int(cli_arg) <= len(files):
            return [files[int(cli_arg) - 1]]
        if cli_arg in by_name:
            return [by_name[cli_arg]]
        cli_path = Path(cli_arg)
        if cli_path.name in by_name:
            return [by_name[cli_path.name]]
        print(f"File not found in {PROGRAMS_DIR}: {cli_arg}")
        sys.exit(1)

    print("\nAvailable benchmark programs:")
    for idx, f in enumerate(files, start=1):
        print(f"  {idx}) {f.name}")
    print("  0) All files")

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


cli_arg = sys.argv[1] if len(sys.argv) > 1 else None
selected = select_programs(programs, cli_arg)

rows = []
pairs_to_check = []
for prog in selected:
    print(f"\n{'=' * 60}")
    print(f"Benchmark: {prog.name}")
    print(f"{'=' * 60}")

    seq_code = prog.read_text()
    par_path = parallel_output_path(prog, OUTPUT_DIR)
    if prog.stem.endswith("_seq") and not par_path.exists():
        fallback = OUTPUT_DIR / f"{prog.stem}_parallel.c"
        if fallback.exists():
            par_path = fallback

    if par_path.exists():
        par_code = par_path.read_text()
        print(f"Using existing parallel file: {par_path.relative_to(project_root)}")
    else:
        par_code, report, _loops = parallelize(seq_code, filename=prog.name)
        par_path.write_text(par_code)
        print(f"Saved: {par_path.relative_to(project_root)}")
        print("\n--- Decisions ---")
        print(report)

    pairs_to_check.append((prog, par_path))

    print("\n--- gprof (sequential) ---")
    prof = run_gprof(seq_code)
    if prof["ok"]:
        lines = prof["flat_profile"].splitlines()
        print("\n".join(lines[:15]))
    else:
        print(f"gprof skipped: {prof['error']}")

    print(f"\n--- Timing (threads={THREADS}, runs={RUNS}) ---")
    result = compare(seq_code, par_code, threads=THREADS, runs=RUNS)
    for note in result["notes"]:
        print(f"Note: {note}")
    if result["error"]:
        print(f"Timing failed: {result['error']}")
        continue

    t_seq = result["sequential"]["time"]
    tool = result["tool"]
    print(f"Tool: {tool} | t_seq={t_seq:.6f}s")
    for t in THREADS:
        entry = result["parallel"][t]
        print(
            f"  {t} thread(s): t_par={entry['time']:.6f}s  "
            f"speedup={entry['speedup']:.2f}x  "
            f"efficiency={entry['efficiency'] * 100:.1f}%  "
            f"match={entry['output_match']}"
        )
        rows.append({
            "program": prog.name,
            "threads": t,
            "t_seq_s": f"{t_seq:.6f}",
            "t_par_s": f"{entry['time']:.6f}",
            "speedup": f"{entry['speedup']:.4f}",
            "efficiency": f"{entry['efficiency']:.4f}",
            "output_match": entry["output_match"],
            "tool": tool,
        })

fieldnames = [
    "program",
    "threads",
    "t_seq_s",
    "t_par_s",
    "speedup",
    "efficiency",
    "output_match",
    "tool",
]
with RESULTS_CSV.open("w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

print(f"\nWrote {len(rows)} rows to {RESULTS_CSV.relative_to(project_root)}")

print("\n--- Output verification (2, 4, 8 threads) ---")
all_ok = True
for seq_path, par_path in pairs_to_check:
    r = subprocess.run(
        [sys.executable, "benchmarks/check_output.py", str(seq_path), str(par_path), "--threads", "2", "4", "8"],
        check=False,
    )
    if r.returncode != 0:
        all_ok = False
if not all_ok:
    sys.exit(1)
EOF
