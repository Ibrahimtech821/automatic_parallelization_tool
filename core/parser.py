"""Parse the supported sequential-C subset without changing source line numbers."""
from __future__ import annotations

import re
from weakref import WeakKeyDictionary

from pycparser import c_ast, c_parser


class ParseError(ValueError):
    """The input cannot be analyzed safely."""


# The generator inserts directives into the *original* source by line number.
# Keep comments/directives as whitespace and expand only simple literal macros.
_tokens = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|//[^\n]*|/\*[\s\S]*?\*/|\b[A-Za-z_]\w*\b')
_numeric = re.compile(r'[+-]?(?:0[xX][0-9a-fA-F]+(?:[uUlL]*)|(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?[uUlLfF]*)')
_headers = {
    "stdio.h", "stdlib.h", "math.h", "string.h", "time.h", "stddef.h",
    "stdint.h", "stdbool.h", "limits.h", "float.h", "assert.h", "errno.h",
    "fenv.h", "omp.h",
}
_metadata = WeakKeyDictionary()


def _blank(text: str) -> str:
    return "".join("\n" if c == "\n" else " " for c in text)


def _prepare(code: str) -> tuple[str, list[str], set[str]]:
    if re.search(r"\\\r?\n", code):
        raise ParseError("Backslash-continued lines are not supported")
    clean = _tokens.sub(lambda m: _blank(m[0]) if m[0].startswith(("//", "/*")) else m[0], code)
    includes, headers, macros = [], set(), {}
    lines = []
    for line in clean.splitlines(keepends=True):
        if not line.lstrip().startswith("#"):
            lines.append(_tokens.sub(lambda m: macros.get(m[0], m[0]), line))
            continue
        directive = line.strip()
        inc = re.fullmatch(r"#\s*include\s*<([^>]+)>", directive)
        define = re.fullmatch(r"#\s*define\s+([A-Za-z_]\w*)\s+(.+)", directive)
        if inc and inc[1] in _headers:
            includes.append(directive)
            headers.add(inc[1])
        elif define and _numeric.fullmatch(define[2].strip()) and define[1] not in macros:
            # Parenthesized literals have the same semantics even in products.
            macros[define[1]] = "(" + define[2].strip() + ")"
        else:
            raise ParseError(f"Unsupported preprocessor directive: {directive}")
        lines.append(_blank(line))
    # Only parsing aliases; the original program is still compiled with its headers.
    if "stdbool.h" in headers:
        clean = "".join(lines)
        clean = _tokens.sub(lambda m: {"bool": "_Bool", "true": "1", "false": "0"}.get(m[0], m[0]), clean)
    else:
        clean = "".join(lines)
    return clean, includes, headers


def preprocess_code(code: str) -> str:
    """Return the parser input, retaining the original number of lines."""
    return _prepare(code)[0]


def parse_code(code: str, filename: str = "input.c") -> c_ast.FileAST:
    """Return pycparser's AST. Unsupported syntax raises ParseError."""
    cleaned, includes, headers = _prepare(code)
    # Common standard typedefs for parsing declarations. A #line directive
    # means these extra lines do not affect original source coordinates.
    aliases = []
    if headers & {"stdio.h", "stdlib.h", "string.h", "stddef.h", "stdint.h", "time.h"}:
        aliases.append("typedef unsigned long size_t;")
    if "stddef.h" in headers:
        aliases.append("typedef long ptrdiff_t;")
    if "stdint.h" in headers:
        for bits, base in [(8, "char"), (16, "short"), (32, "int"), (64, "long long")]:
            aliases.extend([f"typedef signed {base} int{bits}_t;", f"typedef unsigned {base} uint{bits}_t;"])
    if aliases:
        filename = filename.replace('"', "")
        cleaned = "\n".join(aliases) + f'\n#line 1 "{filename}"\n' + cleaned
    try:
        ast = c_parser.CParser().parse(cleaned, filename=filename)
    except Exception as exc:
        raise ParseError(f"Could not parse C source: {exc}") from exc
    _metadata[ast] = {"source": code, "includes": includes, "headers": headers}
    return ast


def source_info(ast: c_ast.FileAST) -> dict:
    """Source metadata for loop finding and legal directive placement."""
    return _metadata.get(ast, {})


parse = parse_code
