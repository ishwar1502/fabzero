"""Lightweight iterative KiCad 7/8 S-expression parser (pure Python stdlib)."""

from __future__ import annotations

import re
from typing import Any, List, Optional

_TOKEN_RE = re.compile(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+')


def parse_sexp(text: str) -> Any:
    """Parse a KiCad S-expression document into nested Python lists/strings."""
    # Iterative parser avoids Python recursion limits on huge routed PCBs.
    tokens = _TOKEN_RE.findall(text)
    if not tokens:
        return []

    stack: List[list] = []
    root: Any = None
    has_root = False

    for tok in tokens:
        if tok == "(":
            stack.append([])
        elif tok == ")":
            if not stack:
                raise ValueError("Unexpected ')' in S-expression")
            node = stack.pop()
            if stack:
                stack[-1].append(node)
            else:
                if has_root:
                    raise ValueError("Multiple top-level expressions in S-expression")
                root = node
                has_root = True
        else:
            if tok.startswith('"') and tok.endswith('"') and len(tok) >= 2:
                val: Any = (
                    tok[1:-1]
                    .replace('\\"', '"')
                    .replace("\\n", "\n")
                    .replace("\\t", "\t")
                    .replace("\\\\", "\\")
                )
            else:
                val = tok
            if stack:
                stack[-1].append(val)
            else:
                if has_root:
                    raise ValueError("Multiple top-level expressions in S-expression")
                root = val
                has_root = True

    if stack:
        raise ValueError("Unclosed '(' in S-expression")
    return root if has_root else []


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
