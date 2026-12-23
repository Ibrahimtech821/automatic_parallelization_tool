import os
import math
import time
import subprocess
import statistics
import tempfile
from pathlib import Path

from core.parser import parse_code
from core.loop_finder import find_loops
from core.access_collector import collect_all
from core.classifier import classify_all
from core.decision import decide_all
from core.generator import generate

THREADS = 4
RUNS = 3
PROGRAMS_DIR = Path("benchmarks/programs")

env = dict(
    os.environ,
    OMP_NUM_THREADS=str(THREADS),
    OMP_DYNAMIC="FALSE"
)


def benchmark(executable):
    times = []
    outputs = []

    for _ in range(RUNS):
        start = time.perf_counter()

        result = subprocess.run(
            [str(executable.resolve())],
            capture_output=True,
            text=True,
            check=True,
            env=env
        )

        times.append(time.perf_counter() - start)
        outputs.append(result.stdout.strip())

    return statistics.median(times), outputs


def compare_outputs(a, b):
    tokens_a = a.split()
    tokens_b = b.split()

    if len(tokens_a) != len(tokens_b):
        return False

    for x, y in zip(tokens_a, tokens_b):
        if x == y:
            continue

        try:
            if not math.isclose(
                float(x), float(y),
                rel_tol=1e-6,
                abs_tol=1e-6
            ):
                return False
        except ValueError:
            return False

    return True


def process_file(filename):
    print(f"\n{'=' * 60}")
    print(f"Processing: {filename.name}")
    print(f"{'=' * 60}")

    parallel_filename = filename.with_name(
        f"{filename.stem}_parallel.c"
    )

    # Read and parallelize C code
    code = filename.read_text()

    ast = parse_code(code)
    loops = find_loops(ast)
    accesses = collect_all(loops)
    classified = classify_all(accesses)
    decisions = decide_all(classified)
    parallel_code = generate(code, decisions)

    parallel_filename.write_text(parallel_code)

    # Display decisions
    for d in decisions:
        print(f"Line {d['line']}: {d['pragma'] or d['reason']}")

    print(f"\nGenerated: {parallel_filename}")

    # Compile and benchmark using temporary executables
    with tempfile.TemporaryDirectory() as temp_dir:
        seq_exe = Path(temp_dir) / "sequential"
        par_exe = Path(temp_dir) / "parallel"

        subprocess.run(
            ["gcc", "-O2", str(filename),
             "-o", str(seq_exe), "-lm"],
            check=True
        )

        subprocess.run(
            ["gcc", "-O2", "-fopenmp", str(parallel_filename),
             "-o", str(par_exe), "-lm"],
            check=True
        )

        seq_time, seq_outputs = benchmark(seq_exe)
        par_time, par_outputs = benchmark(par_exe)

    speedup = seq_time / par_time

    outputs_match = all(
        compare_outputs(seq_outputs[0], output)
        for output in seq_outputs + par_outputs
    )

    print("\n--- Results ---")
    print(f"Sequential output: {seq_outputs[0]}")
    print(f"Parallel output:   {par_outputs[0]}")
    print(f"Outputs match:     {outputs_match}")
    print(f"Sequential time:   {seq_time:.4f} s")
    print(f"Parallel time:     {par_time:.4f} s")
    print(f"Time saved:        {seq_time - par_time:.4f} s")
    print(f"Speedup:           {speedup:.2f}x")
    print(f"Efficiency:        {speedup / THREADS * 100:.2f}%")


# Process every original C file
files = sorted(
    file for file in PROGRAMS_DIR.glob("*.c")
    if not file.stem.endswith("_parallel")
)

for filename in files:
    try:
        process_file(filename)
    except Exception as e:
        print(f"Failed to process {filename.name}: {e}")

print("\nAll programs processed.")