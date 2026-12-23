"""Build the human-readable report explaining every loop decision."""
from __future__ import annotations


def build_report(decisions: list[dict]) -> str:
    """Return one report line per loop: decision, reason and pragma used."""
    lines = []
    for idx, decision in enumerate(decisions, start=1):
        loop_id = decision.get("id")
        if loop_id is None:
            loop_id = idx

        if decision.get("parallelize"):
            pragma = decision.get("pragma") or ""
            entry = f"Loop {loop_id}: parallelize with {pragma}"
            atomics = decision.get("atomic_pragmas") or []
            if atomics:
                details = ", ".join(
                    f"line {line}: {text}" for line, text in atomics
                )
                entry += f" ({details})"
        else:
            reason = decision.get("reason") or "unknown reason"
            entry = f"Loop {loop_id} skipped: {reason}"

        lines.append(entry)

    return "\n".join(lines)
