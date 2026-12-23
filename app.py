"""Streamlit web UI for the OpenMP Auto-Parallelizer.

Tab order:
  1. Profile (gprof)      - find the hot functions/loops first
  2. Parallelize          - generate OpenMP code, report, static & output verification
  3. Compare (perf stat)  - benchmark sequential vs parallel speedup and efficiency
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from core.profiler import compare, run_gprof
from main import OUTPUT_DIR, PROGRAMS_DIR, parallel_output_path, parallelize

st.set_page_config(
    page_title="Auto-Parallelizer (OpenMP)",
    page_icon="⚡",
    layout="wide",
)

st.title("Auto-Parallelizer (OpenMP)")
st.caption("Profile first, parallelize safe loops with OpenMP, verify correctness, and measure speedup.")

# --- Shared sequential C input (saved in st.session_state["seq"]) ---
available_programs = sorted(
    p for p in PROGRAMS_DIR.glob("*.c")
    if not p.stem.endswith("_parallel")
)
options = ["(Paste custom C code)"] + [p.name for p in available_programs]

col_pick, col_name = st.columns([2, 1])
with col_pick:
    selected_option = st.selectbox("Load a program from benchmarks/programs/ (optional)", options)

loaded_code = ""
default_filename = "input.c"
if selected_option != "(Paste custom C code)":
    selected_path = PROGRAMS_DIR / selected_option
    loaded_code = selected_path.read_text()
    default_filename = selected_path.name

# Sync editor text whenever the user picks a different file from the dropdown.
if st.session_state.get("_last_loaded") != selected_option:
    st.session_state["_last_loaded"] = selected_option
    st.session_state["seq"] = loaded_code
    st.session_state["filename"] = default_filename
    st.session_state.pop("par", None)
    st.session_state.pop("report", None)
    st.session_state.pop("loops", None)

with col_name:
    filename = st.text_input(
        "Filename (used for saving to output/)",
        key="filename",
    )

seq_code = st.text_area(
    "Sequential C code (complete program with main)",
    height=260,
    key="seq",
)

# --- Three tabs: Profile (Tab 1) -> Parallelize (Tab 2) -> Compare (Tab 3) ---
tab1, tab2, tab3 = st.tabs([
    "1. Profile (gprof)",
    "2. Parallelize",
    "3. Compare (perf stat)",
])

with tab1:
    st.subheader("Profile Sequential Code (gprof)")
    st.write(
        "Run `gprof` first to see which functions take most of the runtime before parallelizing. "
        "Tip: put the heavy loop in its own function (like `kernel()`) so `gprof` does not just report `main = 100%`."
    )
    if st.button("Run gprof on sequential code", type="primary"):
        if not seq_code.strip():
            st.warning("Paste C code or select a file above first.")
        else:
            with st.spinner("Compiling with -pg and running gprof..."):
                prof = run_gprof(seq_code)
            if prof["ok"]:
                st.session_state["gprof_output"] = prof["flat_profile"]
            else:
                st.error(f"gprof failed: {prof['error']}")

    if st.session_state.get("gprof_output"):
        st.code(st.session_state["gprof_output"], language="text")

with tab2:
    st.subheader("Parallelize & Verify")
    st.write(
        "Analyzes every `for` loop, inserts OpenMP pragmas for proven-safe loops, runs the static per-loop "
        "verifier, and checks output equality across 2, 4, and 8 threads."
    )
    if st.button("Parallelize", type="primary"):
        if not seq_code.strip():
            st.warning("Paste C code or select a file above first.")
        else:
            try:
                with st.spinner("Analyzing, generating OpenMP code, and verifying..."):
                    par_code, report, loops = parallelize(
                        seq_code,
                        filename=filename.strip() or "input.c",
                    )
                st.session_state["par"] = par_code
                st.session_state["report"] = report
                st.session_state["loops"] = loops
                st.session_state["par_seq_snapshot"] = seq_code
            except Exception as exc:
                st.error(f"Parallelization failed: {exc}")

    if "par" in st.session_state:
        par_code = st.session_state["par"]
        report = st.session_state.get("report", "")
        loops = st.session_state.get("loops", [])

        st.markdown("#### Generated Parallel Code")
        st.code(par_code, language="c")

        out_path = parallel_output_path(Path(filename.strip() or "input.c"), OUTPUT_DIR)
        col_save, col_dl = st.columns([1, 1])
        with col_save:
            if st.button(f"Save to {out_path}"):
                OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
                out_path.write_text(par_code)
                st.success(f"Saved parallel code to `{out_path}`")
        with col_dl:
            st.download_button(
                label=f"Download {out_path.name}",
                data=par_code,
                file_name=out_path.name,
                mime="text/x-c",
            )

        st.markdown("#### Decision Report")
        st.text(report)

        rows = [
            loop["verification"]
            for loop in loops
            if loop.get("verification") is not None
        ]
        if rows:
            st.markdown("#### Static Verification Table")
            st.dataframe(rows, width="stretch", hide_index=True)

with tab3:
    st.subheader("Compare Sequential vs Parallel (perf stat)")
    if "par" not in st.session_state:
        st.info("Run **Tab 2 (Parallelize)** first to generate the parallel code.")
    else:
        col_t, col_r = st.columns([2, 1])
        with col_t:
            threads = st.select_slider("Threads", options=[1, 2, 4, 8], value=4)
        with col_r:
            runs = st.number_input("Runs per version", min_value=1, max_value=20, value=5, step=1)

        if st.button("Compare sequential vs parallel", type="primary"):
            seq_for_cmp = st.session_state.get("par_seq_snapshot", seq_code)
            par_for_cmp = st.session_state["par"]
            with st.spinner(f"Timing sequential vs parallel ({threads} thread(s), {int(runs)} runs)..."):
                result = compare(seq_for_cmp, par_for_cmp, threads=threads, runs=int(runs))
            st.session_state["compare_result"] = result
            st.session_state["compare_threads"] = threads

        if "compare_result" in st.session_state:
            result = st.session_state["compare_result"]
            cmp_threads = st.session_state.get("compare_threads", threads)
            for note in result.get("notes", []):
                st.caption(f"Note: {note}")
            if result.get("error"):
                st.error(f"Timing failed: {result['error']}")
            else:
                seq_time = result["sequential"]["time"]
                par_entry = result["parallel"][cmp_threads]
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Sequential (T_seq)", f"{seq_time:.4f} s")
                m2.metric(f"Parallel ({cmp_threads}T)", f"{par_entry['time']:.4f} s")
                m3.metric("Speedup", f"{par_entry['speedup']:.2f}x")
                m4.metric("Efficiency", f"{par_entry['efficiency'] * 100:.1f}%")
                st.caption(f"Measured with: `{result['tool']}`")
                if result["output_match"]:
                    st.success("Outputs match")
                else:
                    st.error(f"Outputs differ: {par_entry.get('details', '')}")
