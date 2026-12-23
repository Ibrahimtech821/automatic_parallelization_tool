"""Collect ordered scalar/array accesses without making parallelization decisions."""
from __future__ import annotations

from pycparser import c_ast, c_generator
from .loop_finder import walk

_render = c_generator.CGenerator().visit
_COMPOUND = {"+=": "+", "-=": "-", "*=": "*", "&=": "&", "|=": "|", "^=": "^"}
_ASSIGN_REDUCTION = {"+", "-", "*", "&", "|", "^", "&&", "||"}
_INCREMENTS = {"++", "--", "p++", "p--"}


def array_parts(node):
    indices = []
    while isinstance(node, c_ast.ArrayRef):
        indices.append(node.subscript)
        node = node.name
    return (node.name if isinstance(node, c_ast.ID) else None, tuple(reversed(indices)))


def _same_id(node, name):
    return isinstance(node, c_ast.ID) and node.name == name


def _single_statement(node):
    if isinstance(node, c_ast.Compound):
        items = node.block_items or []
        return items[0] if len(items) == 1 else None
    return node


class AccessCollector:
    def __init__(self):
        self.events = []
        self.calls = []
        self.unsupported = []
        self.depth = 0
        self.standalone = False

    def event(self, node, mode, op=None, update_kind=None, statement=None):
        if isinstance(node, c_ast.ID):
            name, subscripts = node.name, ()
        elif isinstance(node, c_ast.ArrayRef):
            name, subscripts = array_parts(node)
            for sub in subscripts:
                self.expression(sub)
        else:
            name, subscripts = None, ()
        if not name:
            self.unsupported.append("unsupported lvalue or indirect memory access")
            return
        coord = getattr(statement or node, "coord", None)
        self.events.append({
            "name": name, "mode": mode, "subscripts": subscripts,
            "indices": tuple(_render(s) for s in subscripts),
            "op": op, "update_kind": update_kind,
            "line": coord.line if coord else 0,
            "column": coord.column if coord else 0,
            "conditional": self.depth > 0,
            "standalone": self.standalone,
            "node": node, "statement": statement,
        })

    def expression(self, node):
        # Nested assignments/updates are not standalone atomic/reduction statements.
        old = self.standalone
        self.standalone = False
        self.visit(node)
        self.standalone = old

    def statement(self, node, depth=0):
        old = self.standalone
        self.standalone = True
        self.depth += depth
        self.visit(node)
        self.depth -= depth
        self.standalone = old

    def visit(self, node):
        if node is None:
            return
        if isinstance(node, c_ast.ID):
            self.event(node, "read")
        elif isinstance(node, c_ast.ArrayRef):
            self.event(node, "read")
        elif isinstance(node, c_ast.Assignment):
            self.assignment(node)
        elif isinstance(node, c_ast.UnaryOp):
            if node.op in _INCREMENTS:
                self.event(node.expr, "update", "+" if "+" in node.op else "-", "increment", node)
            elif node.op in {"&", "*", "sizeof", "_Alignof"}:
                self.unsupported.append(f"unsupported unary operator {node.op}")
                self.expression(node.expr)
            else:
                self.expression(node.expr)
        elif isinstance(node, c_ast.FuncCall):
            if isinstance(node.name, c_ast.ID):
                self.calls.append(node.name.name)
            else:
                self.unsupported.append("indirect function call")
                self.expression(node.name)
            self.expression(node.args)
        elif isinstance(node, c_ast.StructRef):
            self.unsupported.append("struct/union or pointer-member access")
        elif isinstance(node, c_ast.Decl):
            # Dimensions can read scalar values, but type identifiers are not reads.
            t = node.type
            while isinstance(t, c_ast.ArrayDecl):
                self.expression(t.dim)
                t = t.type
            if node.init is not None:
                self.expression(node.init)
                if not isinstance(node.type, c_ast.ArrayDecl):
                    self.event(c_ast.ID(node.name, coord=node.coord), "write", statement=node)
        elif isinstance(node, c_ast.If):
            if not self.min_max(node):
                self.expression(node.cond)
                self.statement(node.iftrue, 1)
                self.statement(node.iffalse, 1)
        elif isinstance(node, c_ast.For):
            self.statement(node.init, 0)
            self.expression(node.cond)
            self.statement(node.stmt, 1)
            self.statement(node.next, 1)
        elif isinstance(node, c_ast.Compound):
            for item in node.block_items or []:
                self.statement(item)
        elif isinstance(node, (c_ast.While, c_ast.DoWhile, c_ast.Break, c_ast.Return,
                               c_ast.Goto, c_ast.Label, c_ast.Switch, c_ast.Pragma,
                               c_ast.Case, c_ast.Default)):
            self.unsupported.append(f"unsupported control flow: {type(node).__name__}")
            for _, child in node.children():
                self.expression(child)
        elif isinstance(node, c_ast.Cast):
            if isinstance(node.to_type.type, c_ast.PtrDecl):
                self.unsupported.append("pointer cast")
            self.expression(node.expr)
        elif isinstance(node, (c_ast.BinaryOp, c_ast.TernaryOp, c_ast.ExprList, c_ast.InitList,
                               c_ast.DeclList)):
            for _, child in node.children():
                self.expression(child)
        elif isinstance(node, (c_ast.Constant, c_ast.EmptyStatement, c_ast.Continue)):
            pass
        else:
            self.unsupported.append(f"unhandled AST node: {type(node).__name__}")

    def assignment(self, node):
        lhs, rhs = node.lvalue, node.rvalue
        if node.op != "=":
            self.expression(rhs)
            self.event(lhs, "update", _COMPOUND.get(node.op), "compound", node)
            return
        if isinstance(lhs, c_ast.ID) and isinstance(rhs, c_ast.BinaryOp) and rhs.op in _ASSIGN_REDUCTION:
            other = None
            if _same_id(rhs.left, lhs.name):
                other = rhs.right
            elif rhs.op != "-" and _same_id(rhs.right, lhs.name):
                other = rhs.left
            if other is not None:
                # Short-circuit logical reductions may evaluate new expressions;
                # accept only trivially evaluable operands.
                if rhs.op in {"&&", "||"} and not isinstance(other, (c_ast.ID, c_ast.Constant)):
                    self.unsupported.append("nontrivial short-circuit reduction")
                self.expression(other)
                self.event(lhs, "update", rhs.op, "assignment", node)
                return
        self.expression(rhs)
        self.event(lhs, "write", statement=node)

    def min_max(self, node):
        stmt = _single_statement(node.iftrue)
        cond = node.cond
        if not (node.iffalse is None and isinstance(stmt, c_ast.Assignment)
                and stmt.op == "=" and isinstance(stmt.lvalue, c_ast.ID)
                and isinstance(cond, c_ast.BinaryOp) and cond.op in {"<", ">", "<=", ">="}):
            return False
        name = stmt.lvalue.name
        if _same_id(cond.left, name) and _render(cond.right) == _render(stmt.rvalue):
            op = "max" if cond.op.startswith("<") else "min"
        elif _same_id(cond.right, name) and _render(cond.left) == _render(stmt.rvalue):
            op = "max" if cond.op.startswith(">") else "min"
        else:
            return False
        if any(isinstance(n, (c_ast.FuncCall, c_ast.Assignment)) or
               isinstance(n, c_ast.UnaryOp) and n.op in _INCREMENTS for n in walk(stmt.rvalue)):
            return False
        self.expression(stmt.rvalue)
        self.event(stmt.lvalue, "update", op, "minmax", stmt)
        return True


def collect_accesses(loop: dict) -> dict:
    """Return a loop dict enriched with accesses, calls and unsupported features."""
    collector = AccessCollector()
    collector.statement(loop["body"])
    grouped = {}
    for event in collector.events:
        grouped.setdefault(event["name"], []).append(event)
    return {
        **loop, "events": collector.events, "accesses": grouped,
        "reads": {e["name"] for e in collector.events if e["mode"] in {"read", "update"}},
        "writes": {e["name"] for e in collector.events if e["mode"] in {"write", "update"}},
        "calls": sorted(set(collector.calls)),
        "unsupported": list(dict.fromkeys(collector.unsupported)),
    }


def collect_all(loops: list[dict]) -> list[dict]:
    return [collect_accesses(loop) for loop in loops]
