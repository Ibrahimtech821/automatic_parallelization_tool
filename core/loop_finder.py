"""Find for loops and preserve their source locations and lexical context."""
from __future__ import annotations

import re
from pycparser import c_ast
from .parser import source_info


def walk(node):
    """Yield nodes in preorder, including the given node."""
    if node is not None:
        yield node
        for _, child in node.children():
            yield from walk(child)


def _position(node):
    coord = getattr(node, "coord", None)
    return (coord.line, coord.column or 0) if coord else (0, 0)


def _loop_variable(node):
    init = node.init
    if isinstance(init, c_ast.DeclList) and len(init.decls) == 1:
        return init.decls[0].name
    if isinstance(init, c_ast.Assignment) and isinstance(init.lvalue, c_ast.ID):
        return init.lvalue.name
    return None


def find_loops(ast: c_ast.FileAST, code: str | None = None) -> list[dict]:
    """Return loops in outer-first order. IDs and source lines are 1-based."""
    info = source_info(ast)
    code = code if code is not None else info.get("source")
    source_lines = code.splitlines() if code is not None else []
    globals_ = {
        item.name: item for item in ast.ext
        if isinstance(item, c_ast.Decl) and item.name
    }
    functions = set(globals_) | {
        item.decl.name for item in ast.ext if isinstance(item, c_ast.FuncDef)
    }
    typedefs = {item.name: item.type for item in ast.ext if isinstance(item, c_ast.Typedef)}
    loops = []

    def visit(node, symbols, function, parent_id=None, parent=None, repeated=()):
        if node is None:
            return
        if isinstance(node, c_ast.Compound):
            local = dict(symbols)
            for item in node.block_items or []:
                visit(item, local, function, parent_id, node, repeated)
                if isinstance(item, c_ast.Decl) and item.name:
                    local[item.name] = item
            return
        if isinstance(node, c_ast.For):
            loop_id = len(loops) + 1
            line, col = _position(node)
            body_nodes = list(walk(node.stmt))
            descendants = set(walk(node))
            last = max((_position(n) for n in descendants), default=(line, col))
            after_names = {
                n.name for n in walk(function.body)
                if isinstance(n, c_ast.ID) and n not in descendants and _position(n) > last
            }
            # A value may be observed during a later execution of an enclosing
            # loop, even by an earlier source statement. Treat those uses as live.
            for enclosing in repeated:
                after_names.update(
                    n.name for n in walk(enclosing)
                    if isinstance(n, c_ast.ID) and n not in descendants
                )
            # An address saved before the loop can be used later without naming
            # the original scalar. Conservatively treat address-taken scalars as live.
            after_names.update(
                n.expr.name for n in walk(function.body)
                if isinstance(n, c_ast.UnaryOp) and n.op == "&" and isinstance(n.expr, c_ast.ID)
            )
            declarations = [n for n in body_nodes if isinstance(n, c_ast.Decl) and n.name]
            own_index = isinstance(node.init, c_ast.DeclList)
            inner_symbols = dict(symbols)
            if own_index:
                for decl in node.init.decls:
                    inner_symbols[decl.name] = decl
            # The line-based generator cannot insert a pragma midway through a line.
            line_ok = (
                1 <= line <= len(source_lines)
                and re.match(r"^\s*for\s*\(", source_lines[line - 1]) is not None
                and len(source_lines[line - 1]) - len(source_lines[line - 1].lstrip()) + 1 == col
            )
            loops.append({
                "id": loop_id, "line": line, "column": col,
                "loop_var": _loop_variable(node), "parent_id": parent_id,
                "node": node, "init": node.init, "condition": node.cond,
                "increment": node.next, "body": node.stmt,
                "symbols": inner_symbols, "globals": globals_,
                "functions": functions, "typedefs": typedefs,
                "local_declarations": declarations,
                "after_names": after_names, "own_index": own_index,
                "source_lines": source_lines, "source_available": code is not None,
                "placement_ok": line_ok and isinstance(parent, c_ast.Compound),
                "headers": info.get("headers", set()),
                "unstructured_function": any(isinstance(n, (c_ast.Goto, c_ast.Label))
                                             for n in walk(function.body)),
                "math_observable": bool(code and re.search(r"\b(?:errno|fe\w+|math_errhandling)\b", code)),
            })
            visit(node.stmt, inner_symbols, function, loop_id, node, (*repeated, node))
            return
        if isinstance(node, (c_ast.While, c_ast.DoWhile)):
            repeated = (*repeated, node)
        for _, child in node.children():
            visit(child, symbols, function, parent_id, node, repeated)

    for item in ast.ext:
        if isinstance(item, c_ast.FuncDef):
            symbols = dict(globals_)
            args = item.decl.type.args
            params = []
            if args:
                params = [p for p in args.params if isinstance(p, c_ast.Decl)]
                symbols.update({p.name: p for p in params if p.name})
            start = len(loops)
            visit(item.body, symbols, item)
            for loop in loops[start:]:
                loop["params"] = set(params)
    return loops
