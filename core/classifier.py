"""Conservative, rule-based dependence analysis for the supported C subset.

The result is directly consumable by core.decision.decide_all(). Unknown or
unproven cases are marked blocking rather than optimistically parallelized.
"""
from __future__ import annotations

import re
from pycparser import c_ast
from .access_collector import collect_accesses
from .loop_finder import walk

PURE_MATH = {"sqrt", "sin", "cos", "tan", "exp", "log", "fabs", "pow"}
REDUCTIONS = {"+", "-", "*", "min", "max", "&", "|", "^", "&&", "||"}
ATOMIC_OPS = {"+", "-", "*", "&", "|", "^"}
INTEGER_TYPES = {"char", "short", "int", "long", "signed", "unsigned", "_Bool"}
FLOAT_TYPES = {"float", "double", "long"}


def _ids(node):
    return {n.name for n in walk(node) if isinstance(n, c_ast.ID)}


def _is_id(node, name):
    return isinstance(node, c_ast.ID) and node.name == name


def _type_info(decl, typedefs, params):
    """Return (kind, is_integer, is_volatile, dimensions)."""
    if decl is None:
        return "unknown", False, False, 0
    t = decl.type
    dims = 0
    quals = set(decl.quals or [])
    seen = set()
    while True:
        quals.update(getattr(t, "quals", None) or [])
        if isinstance(t, c_ast.ArrayDecl):
            dims += 1
            t = t.type
        elif isinstance(t, c_ast.TypeDecl):
            t = t.type
        elif isinstance(t, c_ast.IdentifierType):
            names = set(t.names)
            if len(t.names) == 1 and t.names[0] in typedefs and t.names[0] not in seen:
                seen.add(t.names[0])
                t = typedefs[t.names[0]]
                continue
            integer = bool(names) and names <= INTEGER_TYPES
            floating = bool(names & {"float", "double"}) and names <= FLOAT_TYPES
            if not (integer or floating):
                return "unknown", False, bool(quals & {"volatile", "_Atomic"}), dims
            kind = "pointer" if dims and decl in params else ("array" if dims else "scalar")
            return kind, integer, bool(quals & {"volatile", "_Atomic"}), dims
        elif isinstance(t, c_ast.PtrDecl):
            return "pointer", False, bool(quals & {"volatile", "_Atomic"}), dims
        else:
            return "unknown", False, bool(quals & {"volatile", "_Atomic"}), dims


def _is_bool(decl, typedefs):
    t = decl.type
    seen = set()
    while isinstance(t, c_ast.TypeDecl):
        t = t.type
        if isinstance(t, c_ast.IdentifierType) and len(t.names) == 1:
            name = t.names[0]
            if name == "_Bool":
                return True
            if name in typedefs and name not in seen:
                seen.add(name)
                t = typedefs[name]
    return False


def _positive_integer(node):
    if not isinstance(node, c_ast.Constant):
        return False
    value = re.sub(r"[uUlL]+$", "", node.value)
    try:
        return int(value, 0) > 0
    except ValueError:
        return False


def _simple_bound(node, name):
    if isinstance(node, c_ast.Constant):
        return node.type not in {"float", "double", "string"}
    if isinstance(node, c_ast.ID):
        return node.name != name
    if isinstance(node, c_ast.UnaryOp) and node.op in {"+", "-"}:
        return _simple_bound(node.expr, name)
    if isinstance(node, c_ast.BinaryOp) and node.op in {"+", "-", "*", "/", "%"}:
        return _simple_bound(node.left, name) and _simple_bound(node.right, name)
    return False


def _canonical(loop, symbols, types):
    """Check a restricted OpenMP canonical integer-for form."""
    node = loop["node"]
    name = loop["loop_var"]
    if name is None or types.get(name, ("unknown", False))[:2] != ("scalar", True):
        return "loop index must be a known integer scalar", set()
    if isinstance(node.init, c_ast.DeclList) and len(node.init.decls) == 1:
        start = node.init.decls[0].init
    elif isinstance(node.init, c_ast.Assignment) and node.init.op == "=" and _is_id(node.init.lvalue, name):
        start = node.init.rvalue
    else:
        return "unsupported loop initializer", set()
    if not _simple_bound(start, name):
        return "non-invariant or unsupported initial bound", set()
    cond = node.cond
    if not (isinstance(cond, c_ast.BinaryOp) and cond.op in {"<", "<=", ">", ">="}
            and _is_id(cond.left, name) and _simple_bound(cond.right, name)):
        return "unsupported loop condition", set()
    step = node.next
    direction = 0
    if isinstance(step, c_ast.UnaryOp) and _is_id(step.expr, name):
        direction = 1 if step.op in {"++", "p++"} else -1 if step.op in {"--", "p--"} else 0
    elif (isinstance(step, c_ast.Assignment) and _is_id(step.lvalue, name)
          and _positive_integer(step.rvalue)):
        direction = 1 if step.op == "+=" else -1 if step.op == "-=" else 0
    if not direction or (cond.op in {"<", "<="}) != (direction > 0):
        return "unsupported or inconsistent loop increment", set()
    bounds = _ids(start) | _ids(cond.right)
    for bound in bounds:
        kind, integer, volatile, _ = types.get(bound, ("unknown", False, False, 0))
        if kind != "scalar" or not integer or volatile or bound in loop["writes"]:
            return f"loop bound {bound} is not an invariant integer scalar", bounds
    if name in loop["writes"]:
        return f"loop index {name} is modified in its body", bounds
    if _is_bool(symbols[name], loop["typedefs"]):
        return "boolean loop index is unsupported", bounds
    if types[name][2]:
        return f"loop index {name} is volatile", bounds
    if not loop["own_index"]:
        if name in loop["after_names"]:
            return f"loop index {name} is used after loop (would require lastprivate)", bounds
        if _shared_storage(symbols[name], loop):
            return f"loop index {name} has global or static storage", bounds
    return None, bounds


def _shared_storage(decl, loop):
    return decl in loop["globals"].values() or bool(set(decl.storage or []) & {"static", "extern", "_Thread_local"})


def _independent_array(events, index, dims):
    """Prove disjoint iterations by a common direct induction-index dimension.

    Reads alone need no test. Each pair containing a write, including a write
    paired with itself, must have a dimension indexed directly by the same
    induction variable in both references. No general affine/alias solver.
    """
    if any(len(e["subscripts"]) != dims for e in events):
        return False
    writes = [e for e in events if e["mode"] != "read"]
    return all(
        any(_is_id(a, index) and _is_id(b, index)
            for a, b in zip(write["subscripts"], access["subscripts"]))
        for write in writes for access in events
    )


def _atomic_lines(events, loop, integer, dims):
    if not events or any(len(e["subscripts"]) != dims for e in events):
        return None
    compound_members = {
        stmt for n in walk(loop["body"]) if isinstance(n, c_ast.Compound)
        for stmt in n.block_items or []
    }
    lines = set()
    for e in events:
        if (e["mode"] != "update" or e["op"] not in ATOMIC_OPS or
                e["update_kind"] not in {"compound", "increment"} or
                not e["standalone"] or e["statement"] not in compound_members):
            return None
        if not integer and e["op"] in {"&", "|", "^"}:
            return None
        lineno, col = e["line"], e["column"]
        if not 1 <= lineno <= len(loop["source_lines"]):
            return None
        line = loop["source_lines"][lineno - 1]
        if line[:max(0, col - 1)].strip() or lineno == loop["line"]:
            return None
        lines.add(lineno)
    return sorted(lines)


def classify_loop(loop: dict) -> dict:
    """Classify one loop, producing all keys required by decision.py."""
    if "accesses" not in loop:
        loop = collect_accesses(loop)
    reasons = list(loop["unsupported"])
    classes, ops, atomic_lines, explanations = {}, {}, [], {}
    symbols = dict(loop["symbols"])
    local_names = set()
    for decl in loop["local_declarations"]:
        name = decl.name
        if name in symbols or name in local_names:
            reasons.append(f"shadowed/redeclared variable {name} is not supported")
        local_names.add(name)
        symbols[name] = decl
        if _shared_storage(decl, loop):
            reasons.append(f"local {name} has non-automatic storage")
    types = {name: _type_info(decl, loop["typedefs"], loop["params"]) for name, decl in symbols.items()}

    if loop.get("unstructured_function"):
        reasons.append("goto/label in the enclosing function prevents reliable liveness analysis")
    if not loop["placement_ok"]:
        reasons.append("the line-based generator cannot safely insert a pragma at this loop")
    canonical_error, bounds = _canonical(loop, symbols, types)
    if canonical_error:
        reasons.append(canonical_error)
    for name in bounds:
        classes[name] = "readonly"
    for name in loop["calls"]:
        if (name not in PURE_MATH or "math.h" not in loop["headers"]
                or name in loop["functions"] or name in symbols or loop["math_observable"]):
            reasons.append(f"unproven side effects of function {name}()")

    def mark(name, cls, explanation):
        classes[name] = cls
        explanations[name] = explanation
        if cls == "blocking":
            reasons.append(f"{name}: {explanation}")

    index = loop["loop_var"]
    if index:
        mark(index, "blocking" if index in loop["writes"] else "private",
             "modified in the loop body" if index in loop["writes"] else "induction variable")
    for name, events in loop["accesses"].items():
        if name == index:
            continue
        decl = symbols.get(name)
        kind, integer, volatile, dims = types.get(name, ("unknown", False, False, 0))
        writes = [e for e in events if e["mode"] != "read"]
        if kind in {"pointer", "unknown"} or volatile:
            mark(name, "blocking", "pointer alias, volatile access or unsupported/unknown type")
            continue
        if kind == "array" and any(len(e["subscripts"]) != dims for e in events):
            mark(name, "blocking", "array address or partially indexed array")
            continue
        if kind == "scalar" and any(e["subscripts"] for e in events):
            mark(name, "blocking", "subscript on a non-array")
            continue
        if name in local_names and not _shared_storage(decl, loop):
            # A declaration in the body already has per-iteration automatic storage.
            mark(name, "independent", "automatically local to the loop body")
            continue
        if not writes:
            mark(name, "readonly", "never written in the loop")
            continue
        if _shared_storage(decl, loop) or "register" in (decl.storage or []):
            mark(name, "blocking", "write to global/static/extern/register storage")
            continue
        if kind == "array":
            if index and _independent_array(events, index, dims):
                mark(name, "independent", "all conflicting accesses are separated by the induction index")
            else:
                lines = _atomic_lines(events, loop, integer, dims)
                if lines:
                    mark(name, "atomic", "every access is a standalone atomic update")
                    atomic_lines.extend(lines)
                else:
                    mark(name, "blocking", "cannot prove array accesses are independent across iterations")
            continue

        # Scalar privatization: a definite, unconditional overwrite before
        # the first use; no value from the original loop is needed afterward.
        first = events[0]
        if first["mode"] == "write" and not first["conditional"] and first["standalone"]:
            if name not in loop["after_names"]:
                mark(name, "private", "written before use in each iteration and not used after the loop")
            else:
                mark(name, "blocking", "value used after loop; lastprivate is not supported by decision.py")
            continue
        # All uses must be recognized updates of one operator, with no other
        # reads of the accumulator (e.g. a[i] = sum would not be equivalent).
        operators = {e["op"] for e in events}
        if (len(operators) == 1 and next(iter(operators)) in REDUCTIONS and
                all(e["mode"] == "update" and e["standalone"] for e in events)):
            op = next(iter(operators))
            if op in {"&", "|", "^"} and not integer:
                mark(name, "blocking", "bitwise reduction requires an integer")
            elif op in {"&&", "||"} and any(
                isinstance(e["statement"], c_ast.Assignment)
                and any(n.name != name and n.name != index and (
                    symbols.get(n.name) is None or symbols[n.name].init is None
                ) for n in walk(e["statement"].rvalue) if isinstance(n, c_ast.ID))
                for e in events
            ):
                mark(name, "blocking", "short-circuit reduction may read an uninitialized scalar")
            elif _is_bool(decl, loop["typedefs"]) and op not in {"&&", "||"}:
                mark(name, "blocking", "unsupported arithmetic reduction on _Bool")
            else:
                mark(name, "reduction", f"accumulates only via operator {op}")
                ops[name] = op
        else:
            mark(name, "blocking", "possible scalar loop-carried dependence or non-definite initialization")

    # Induction-dependent nested bounds suggest uneven work. This is only a
    # recommendation: decision.py currently emits neither scheduling nor collapse.
    schedule_hint = None
    for nested in walk(loop["body"]):
        if isinstance(nested, c_ast.For) and index in _ids(nested.cond):
            schedule_hint = "dynamic"
            break

    return {
        **loop, "classes": classes, "reduction_ops": ops,
        "atomic_lines": sorted(set(atomic_lines)), "atomic_kind": "atomic",
        "blocking_reasons": list(dict.fromkeys(reasons)),
        "explanations": explanations, "schedule_hint": schedule_hint,
    }


def classify_all(loops: list[dict]) -> list[dict]:
    return [classify_loop(loop) for loop in loops]


classify_loops = classify_all
