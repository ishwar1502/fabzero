"""Lightweight KiCad 7/8 S-expression parser (pure Python stdlib)."""

from __future__ import annotations

import re
from typing import Any, List, Optional

_TOKEN_RE = re.compile(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+')


def parse_sexp(text: str) -> Any:
    """Parse a KiCad S-expression document into nested Python lists/strings."""
    tokens = _TOKEN_RE.findall(text)
    if not tokens:
        return []
    pos = 0
    n = len(tokens)

    def read_expr() -> Any:
        nonlocal pos
        if pos >= n:
            raise ValueError("Unexpected end of S-expression")
        tok = tokens[pos]
        pos += 1
        if tok == "(":
            lst = []
            while pos < n and tokens[pos] != ")":
                lst.append(read_expr())
            if pos >= n:
                raise ValueError("Unclosed '(' in S-expression")
            pos += 1  # consume ')'
            return lst
        if tok == ")":
            raise ValueError("Unexpected ')' in S-expression")
        if tok.startswith('"') and tok.endswith('"'):
            return tok[1:-1].replace('\\"', '"').replace("\\\\", "\\")
        return tok

    return read_expr()


def find_all(node: list, key: str) -> List[list]:
    return [item for item in node if isinstance(item, list) and item and item[0] == key]


def find_one(node: list, key: str) -> Optional[list]:
    for item in node:
        if isinstance(item, list) and item and item[0] == key:
            return item
    return None


def get_prop(node: list, name: str, default: str = "") -> str:
    for item in find_all(node, "property"):
        if len(item) >= 3 and item[1] == name:
            return str(item[2])
    return default
