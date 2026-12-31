import ast
import re
from typing import Any


def text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def literal(node: ast.expr | None) -> Any:
    try:
        return ast.literal_eval(node) if node is not None else None
    except (ValueError, TypeError, SyntaxError, RecursionError, MemoryError):
        return None


def chain(node: ast.expr) -> list[str]:
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    return [node.id, *reversed(parts)] if isinstance(node, ast.Name) else []


def by_language(value: object) -> dict[str, Any]:
    codes = {"uk": "ua", "ja": "jp", "kk": "kz"}
    if not isinstance(value, dict):
        return {}
    found = {key.strip().lower(): item for key, item in value.items() if isinstance(key, str)}
    return {
        codes.get(code, code): found[code]
        for code in sorted(found, key=lambda code: code in codes)
        if re.fullmatch(r"[a-z]{2}", code)
    }
