"""External profiling and measurement: gprof, perf stat and output checks."""
from __future__ import annotations

import math
import os
import re
import shutil
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

DEFAULT_THREADS = (1, 2, 4, 8)
OUTPUT_THREADS = (2, 4, 8)
RUNS = 5
TOLERANCE = 1e-6


def _threads(value) -> tuple[int, ...]:
    if isinstance(value, int):
        return (value,)
    return tuple(int(t) for t in value)


def _env(threads: int) -> dict:
    return dict(os.environ, OMP_NUM_THREADS=str(threads), OMP_DYNAMIC="FALSE")


def _compare_outputs(seq_out: str, par_out: str, tolerance: float) -> tuple[bool, str]:
    tokens_a = seq_out.split()
    tokens_b = par_out.split()
    if len(tokens_a) != len(tokens_b):
        return False, f"token count {len(tokens_a)} vs {len(tokens_b)}"

    for idx, (x, y) in enumerate(zip(tokens_a, tokens_b)):
        if x == y:
            continue
        try:
            if not math.isclose(
                float(x), float(y), rel_tol=tolerance, abs_tol=tolerance
            ):
                return False, f"token {idx}: {x} vs {y}"
        except ValueError:
            return False, f"token {idx}: {x} vs {y}"

    return True, "output matches"


def _compile(source: Path, exe: Path, *, fopenmp: bool = False, pg: bool = False) -> None:
    cmd = ["gcc", "-O2"]
    if fopenmp:
        cmd.append("-fopenmp")
    if pg:
        cmd.append("-pg")
    cmd += [str(source), "-o", str(exe), "-lm"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"gcc failed: {result.stderr.strip()}")


def _run(exe: Path, threads: int = 1, runs: int = 1, cwd=None) -> dict:
    env = _env(threads)
    times, outputs = [], []
    for _ in range(runs):
        start = time.perf_counter()
        result = subprocess.run(
            [str(exe)], capture_output=True, text=True, check=True, env=env, cwd=cwd
        )
        times.append(time.perf_counter() - start)
        outputs.append(result.stdout.strip())
    return {"times": times, "outputs": outputs}


def _perf_time(exe: Path, threads: int, runs: int) -> tuple[float, str]:
    cmd = ["perf", "stat", "-r", str(runs), str(exe)]
    result = subprocess.run(
        cmd, capture_output=True, text=True, env=_env(threads), check=False
    )
    if result.returncode != 0:
        raise RuntimeError(f"perf stat failed: {result.stderr.strip()}")

    report = result.stderr + "\n" + result.stdout
    for line in reversed(report.splitlines()):
        if "seconds time elapsed" in line:
            match = re.search(r"([\d.,]+)", line)
            if match:
                return float(match.group(1).replace(",", "")), report.strip()
    raise RuntimeError("perf stat did not report elapsed time")


def check_output(
    seq_code: str,
    par_code: str,
    threads=OUTPUT_THREADS,
    runs_per_count: int = 3,
    tolerance: float = TOLERANCE,
) -> dict:
    """Compile and compare sequential vs parallel output over thread counts."""
    thread_list = _threads(threads)
    results = []

    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            seq_c, par_c = tmp_dir / "seq.c", tmp_dir / "par.c"
            seq_exe, par_exe = tmp_dir / "seq", tmp_dir / "par"
            seq_c.write_text(seq_code)
            par_c.write_text(par_code)
            _compile(seq_c, seq_exe)
            _compile(par_c, par_exe, fopenmp=True)
            seq_out = _run(seq_exe, threads=1, runs=1)["outputs"][0]

            for count in thread_list:
                try:
                    par = _run(par_exe, threads=count, runs=runs_per_count)
                    failures = [
                        _compare_outputs(seq_out, out, tolerance)
                        for out in par["outputs"]
                    ]
                    first_bad = next((d for ok, d in failures if not ok), None)
                    status = "PASS" if first_bad is None else "FAIL"
                    detail = "output matches" if first_bad is None else first_bad
                except Exception as exc:
                    status, detail = "FAIL", str(exc)

                results.append({
                    "threads": count,
                    "status": status,
                    "runs": runs_per_count,
                    "details": detail,
                })
    except Exception as exc:
        results = [
            {"threads": count, "status": "FAIL", "runs": runs_per_count,
             "details": str(exc)}
            for count in thread_list
        ]

    text = ", ".join(f"{r['threads']} threads {r['status']}" for r in results)
    return {
        "ok": bool(results) and all(r["status"] == "PASS" for r in results),
        "results": results,
        "text": text,
    }


def compare(
    seq_code: str,
    par_code: str,
    threads=DEFAULT_THREADS,
    runs: int = RUNS,
    tolerance: float = TOLERANCE,
) -> dict:
    """Time sequential vs parallel (perf stat, else Python timer)."""
    thread_list = _threads(threads)
    notes = []
    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            seq_c, par_c = tmp_dir / "seq.c", tmp_dir / "par.c"
            seq_exe, par_exe = tmp_dir / "seq", tmp_dir / "par"
            seq_c.write_text(seq_code)
            par_c.write_text(par_code)
            _compile(seq_c, seq_exe)
            _compile(par_c, par_exe, fopenmp=True)

            tool = "perf" if shutil.which("perf") else "python_timer"
            if tool == "python_timer":
                notes.append("perf stat is not available; used Python timer")
            if tool == "perf":
                try:
                    seq_time, seq_raw = _perf_time(seq_exe, 1, runs)
                    seq_out = _run(seq_exe, threads=1, runs=1)["outputs"][0]
                    parallel = {}
                    for count in thread_list:
                        par_time, par_raw = _perf_time(par_exe, count, runs)
                        par_out = _run(par_exe, threads=count, runs=1)["outputs"][0]
                        match, detail = _compare_outputs(seq_out, par_out, tolerance)
                        speedup = seq_time / par_time if par_time > 0 else 0.0
                        parallel[count] = {
                            "time": par_time,
                            "speedup": speedup,
                            "efficiency": speedup / count,
                            "output_match": match,
                            "details": detail,
                            "raw": par_raw,
                        }
                    return {
                        "tool": "perf",
                        "sequential": {
                            "time": seq_time, "runs": runs, "raw": seq_raw,
                        },
                        "parallel": parallel,
                        "output_match": all(v["output_match"] for v in parallel.values()),
                        "notes": notes,
                        "error": None,
                    }
                except Exception as exc:
                    notes.append(f"perf stat unavailable ({exc}); used Python timer")

            seq_run = _run(seq_exe, threads=1, runs=runs)
            seq_time = statistics.mean(seq_run["times"])
            seq_out = seq_run["outputs"][0]
            parallel = {}
            for count in thread_list:
                par_run = _run(par_exe, threads=count, runs=runs)
                par_time = statistics.mean(par_run["times"])
                checks = [
                    _compare_outputs(seq_out, out, tolerance)
                    for out in par_run["outputs"]
                ]
                first_bad = next((d for ok, d in checks if not ok), None)
                match = first_bad is None
                speedup = seq_time / par_time if par_time > 0 else 0.0
                parallel[count] = {
                    "time": par_time,
                    "speedup": speedup,
                    "efficiency": speedup / count,
                    "output_match": match,
                    "details": "output matches" if match else first_bad,
                }

            return {
                "tool": "python_timer",
                "sequential": {"time": seq_time, "runs": runs, "output": seq_out},
                "parallel": parallel,
                "output_match": all(v["output_match"] for v in parallel.values()),
                "notes": notes,
                "error": None,
            }
    except Exception as exc:
        return {
            "tool": "none",
            "sequential": None,
            "parallel": {},
            "output_match": False,
            "notes": notes,
            "error": str(exc),
        }


def run_gprof(code: str) -> dict:
    """Profile the sequential code with gprof and return its flat profile."""
    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src, exe = tmp_dir / "seq.c", tmp_dir / "seq"
            src.write_text(code)
            _compile(src, exe, pg=True)
            _run(exe, threads=1, runs=1, cwd=tmp_dir)

            if shutil.which("gprof") is None:
                return {"ok": False, "flat_profile": "", "error": "gprof is not available"}
            if not (tmp_dir / "gmon.out").exists():
                return {"ok": False, "flat_profile": "", "error": "gmon.out was not produced"}

            result = subprocess.run(
                ["gprof", str(exe), "gmon.out"],
                capture_output=True,
                text=True,
                cwd=tmp_dir,
            )
            output = result.stdout + result.stderr
            if result.returncode != 0:
                return {"ok": False, "flat_profile": "", "error": output.strip()}

            flat = output.split("Call graph", 1)[0].strip()
            return {"ok": True, "flat_profile": flat, "error": None}
    except Exception as exc:
        return {"ok": False, "flat_profile": "", "error": str(exc)}
