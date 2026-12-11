import difflib
from functools import lru_cache
from html import escape

from pygments.formatters import HtmlFormatter
from pygments.lexers import PythonLexer
from pygments.token import STANDARD_TYPES, _TokenType


def _lines(source: str) -> list[str]:
    text = source.replace("\r\n", "\n").replace("\r", "\n")
    return text[:-1].split("\n") if text.endswith("\n") else text.split("\n")


def _css(ttype: _TokenType) -> str:
    while ttype not in STANDARD_TYPES:
        ttype = ttype.parent
    return STANDARD_TYPES[ttype]


@lru_cache(maxsize=256)
def highlighted(source: str) -> tuple[str, ...]:
    text = "\n".join(_lines(source))
    rows: list[list[str]] = [[]]
    for ttype, value in PythonLexer(stripnl=False, stripall=False, ensurenl=False).get_tokens(text):
        css = _css(ttype)
        for n, part in enumerate(value.split("\n")):
            if n:
                rows.append([])
            if part:
                rows[-1].append(f'<span class="{css}">{escape(part)}</span>' if css else escape(part))
    out = ["".join(r) for r in rows]
    expected = len(_lines(source))
    return tuple(out[:expected] + [""] * (expected - len(out)))


def diff_view(old: str, new: str) -> list[dict]:
    old_lines, new_lines = _lines(old), _lines(new)
    old_html, new_html = highlighted(old), highlighted(new)
    hunks = []
    matcher = difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=False)
    for group in matcher.get_grouped_opcodes(3):
        lines: list[dict] = []
        for tag, i1, i2, j1, j2 in group:
            if tag == "equal":
                lines += [
                    {"kind": "context", "old": i1 + k + 1, "new": j1 + k + 1, "html": old_html[i1 + k]}
                    for k in range(i2 - i1)
                ]
                continue
            if tag in ("replace", "delete"):
                lines += [{"kind": "removed", "old": i + 1, "new": None, "html": old_html[i]} for i in range(i1, i2)]
            if tag in ("replace", "insert"):
                lines += [{"kind": "added", "old": None, "new": j + 1, "html": new_html[j]} for j in range(j1, j2)]
        first, last = group[0], group[-1]
        header = f"@@ -{first[1] + 1},{last[2] - first[1]} +{first[3] + 1},{last[4] - first[3]} @@"
        hunks.append({"header": header, "lines": lines})
    return hunks


@lru_cache(maxsize=1)
def token_css() -> str:
    light = HtmlFormatter(style="friendly").get_token_style_defs('[data-theme="light"] .code')
    dark = HtmlFormatter(style="github-dark").get_token_style_defs('[data-theme="dark"] .code')
    return "\n".join(light + dark) + "\n"
