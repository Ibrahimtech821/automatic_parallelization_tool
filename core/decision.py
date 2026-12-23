"""Decision stage: take classifier results into OpenMP pragma decisions."""

from __future__ import annotations

SAFE_CLASSES = {
    "readonly",
    "independent",
    "private",
    "firstprivate",
    "lastprivate",
    "reduction",
    "atomic",
}
REDUCTION_OP_ORDER = ("+", "-", "*", "min", "max", "&", "|", "^", "&&", "||")
VALID_REDUCTION_OPS = set(REDUCTION_OP_ORDER)
VALID_ATOMIC_KINDS = {"atomic", "critical"}


def _skip_result(
    loop_id: int | None,
    line: int,
    classes: dict[str, str],
    reduction_ops: dict[str, str],
    reason: str,
) -> dict:
    return {
        "id": loop_id,
        "line": line,
        "parallelize": False,
        "pragma": None,
        "classes": dict(classes),
        "reduction_ops": dict(reduction_ops),
        "reduction_targets": {},
        "atomic_vars": set(),
        "atomic_pragmas": [],
        "collapse": None,
        "collapsed_loop_vars": [],
        "reason": reason,
    }


def _find_parallelized_ancestor(
    parent_id: int | None,
    parallelized_ids: set[int],
    parent_map: dict[int, int | None],
) -> int | None:
    seen: set[int] = set()
    cur = parent_id
    while cur is not None and cur not in seen:
        if cur in parallelized_ids:
            return cur
        seen.add(cur)
        cur = parent_map.get(cur)
    return None


def _parse_atomic_pragmas(
    atomic_lines: list,
    default_kind: str,
) -> tuple[list[tuple[int, str]], str | None]:
    if default_kind not in VALID_ATOMIC_KINDS:
        return [], f"unsupported atomic kind '{default_kind}'"

    parsed: list[tuple[int, str]] = []
    for entry in atomic_lines:
        if isinstance(entry, dict):
            line_no = entry.get("line")
            kind = entry.get("kind", default_kind)
            if not isinstance(line_no, int) or line_no < 1:
                return [], f"invalid atomic line entry: {entry!r}"
            if kind not in VALID_ATOMIC_KINDS:
                return [], f"unsupported atomic kind '{kind}'"
            parsed.append((line_no, f"#pragma omp {kind}"))
        elif isinstance(entry, int) and entry >= 1:
            parsed.append((entry, f"#pragma omp {default_kind}"))
        else:
            return [], f"invalid atomic line entry: {entry!r}"
    return parsed, None

#it act as main function that decide_all calll it so it ->
#use most of helper function like _parse_atomic_pargmas (except _loop depth it already used in decide_all acting as sorting the loops)
def decide_loop(
    loop: dict,
    parallelized_ids: set[int] | None = None,
    parent_map: dict[int, int | None] | None = None,
) -> dict:
    """Decide whether a single classified loop is safe to parallelize.

    Expected ``loop`` keys:
      - ``id`` (int): loop identifier
      - ``line`` (int): 1-based line number of the ``for`` statement in original C code
      - ``loop_var`` (str | None): loop index variable name
      - ``parent_id`` (int | None): id of enclosing loop if nested
      - ``classes`` (dict[str, str]): variable name -> class
      - ``reduction_ops`` (dict[str, str]): reduction variable -> OpenMP operator
      - ``atomic_lines`` (list[int | dict]): 1-based lines needing atomic/critical pragma
      - ``atomic_kind`` (str, optional): ``"atomic"`` (default) or ``"critical"``
      - ``blocking_reasons`` (list[str]): reasons the loop cannot be parallelized
    """
    loop_id = loop.get("id")
    line = loop["line"]
    loop_var = loop.get("loop_var")
    parent_id = loop.get("parent_id")
    classes: dict[str, str] = loop.get("classes", {})
    reduction_ops: dict[str, str] = loop.get("reduction_ops", {})
    reduction_targets: dict[str, str] = loop.get("reduction_targets", {})
    atomic_lines: list = loop.get("atomic_lines", [])
    atomic_kind: str = loop.get("atomic_kind", "atomic")
    blocking_reasons: list[str] = loop.get("blocking_reasons", [])
    collapse: int | None = loop.get("collapse")
    collapsed_loop_vars: list[str] = list(loop.get("collapsed_loop_vars", []))
    excluded_private = {loop_var, *collapsed_loop_vars}

    # 1. Skip if an enclosing outer loop was already parallelized.
    if parallelized_ids:
        anc = _find_parallelized_ancestor(
            parent_id,
            parallelized_ids,
            parent_map or {},
        )
        if anc is not None:
            return _skip_result(
                loop_id,
                line,
                classes,
                reduction_ops,
                f"outer loop {anc} already parallelized",
            )

    # 2. Skip if classifier reported explicit blocking reasons.
    if blocking_reasons:
        return _skip_result(
            loop_id,
            line,
            classes,
            reduction_ops,
            "; ".join(str(r) for r in blocking_reasons),
        )

    # 3. Validate every variable classification (unknown = skip).
    private_vars: list[str] = []
    firstprivate_vars: list[str] = []
    lastprivate_vars: list[str] = []
    reduction_vars: list[str] = []
    atomic_vars: list[str] = []
    problems: list[str] = []

    if collapse is not None and (not isinstance(collapse, int) or isinstance(collapse, bool) or collapse < 2):
        problems.append(f"invalid collapse value '{collapse}'")

    for var, cls in classes.items():
        if cls == "blocking":
            problems.append(f"{var}: blocking dependency/access")
        elif cls not in SAFE_CLASSES:
            problems.append(f"{var}: unknown classification '{cls}'")
        elif cls == "private":
            if var not in excluded_private:
                private_vars.append(var)
        elif cls == "firstprivate":
            firstprivate_vars.append(var)
        elif cls == "lastprivate":
            lastprivate_vars.append(var)
        elif cls == "reduction":
            reduction_vars.append(var)
        elif cls == "atomic":
            atomic_vars.append(var)

    # 4. Validate reduction operators.
    for var in sorted(reduction_vars):
        op = reduction_ops.get(var)
        if op not in VALID_REDUCTION_OPS:
            problems.append(f"{var}: missing or unsupported reduction operator")

    # 5. Validate atomic lines and kind when atomic variables are present.
    atomic_pragmas: list[tuple[int, str]] = []
    if atomic_vars:
        if not atomic_lines:
            problems.append("atomic variable has no atomic_lines specified")
        else:
            atomic_pragmas, err = _parse_atomic_pragmas(atomic_lines, atomic_kind)
            if err is not None:
                problems.append(err)
    elif atomic_lines:
        # Honor explicit atomic_lines only if valid; otherwise skip safely.
        atomic_pragmas, err = _parse_atomic_pragmas(atomic_lines, atomic_kind)
        if err is not None:
            problems.append(err)

    if problems:
        return _skip_result(
            loop_id,
            line,
            classes,
            reduction_ops,
            "; ".join(problems),
        )

    # 6. Build the OpenMP pragma string in deterministic order.
    parts = ["#pragma omp parallel for"]

    if collapse is not None:
        parts.append(f"collapse({collapse})")

    if private_vars:
        parts.append(f"private({', '.join(sorted(private_vars))})")

    if firstprivate_vars:
        parts.append(f"firstprivate({', '.join(sorted(firstprivate_vars))})")

    if lastprivate_vars:
        parts.append(f"lastprivate({', '.join(sorted(lastprivate_vars))})")

    if reduction_vars:
        by_op: dict[str, list[str]] = {}
        for var in sorted(reduction_vars):
            op = reduction_ops[var]
            target = reduction_targets.get(var, var)
            by_op.setdefault(op, []).append(target)
        for op in REDUCTION_OP_ORDER:
            if op in by_op:
                parts.append(f"reduction({op}:{', '.join(by_op[op])})")

    return {
        "id": loop_id,
        "line": line,
        "parallelize": True,
        "pragma": " ".join(parts),
        "classes": dict(classes),
        "reduction_ops": dict(reduction_ops),
        "reduction_targets": dict(reduction_targets),
        "atomic_vars": set(atomic_vars),
        "atomic_pragmas": atomic_pragmas,
        "collapse": collapse,
        "collapsed_loop_vars": collapsed_loop_vars,
        "reason": "",
    }


def _loop_depth(loop_id: int | None, parent_map: dict[int, int | None]) -> int:
    depth = 0
    seen: set[int] = set()
    cur = parent_map.get(loop_id) if loop_id is not None else None
    while cur is not None and cur not in seen:
        depth += 1
        seen.add(cur)
        cur = parent_map.get(cur)
    return depth

#it is the main entry for decision part after classififer send list of dict 
def decide_all(classified_loops: list[dict]) -> list[dict]:
    """Decide all loops, evaluating outer loops before nested children.

    Returns decision dicts in the same order as ``classified_loops``.
    """
    parent_map: dict[int, int | None] = {
        loop["id"]: loop.get("parent_id")
        for loop in classified_loops
        if loop.get("id") is not None
    }

    order = sorted(
        range(len(classified_loops)),
        key=lambda idx: (_loop_depth(classified_loops[idx].get("id"), parent_map), idx),
    )

    decisions: list[dict | None] = [None] * len(classified_loops)
    parallelized_ids: set[int] = set()

    for idx in order:
        loop = classified_loops[idx]
        decision = decide_loop(loop, parallelized_ids=parallelized_ids, parent_map=parent_map)
        decisions[idx] = decision
        if decision["parallelize"] and decision["id"] is not None:
            parallelized_ids.add(decision["id"])

    return [d for d in decisions if d is not None]
