import difflib
from functools import lru_cache
from html import escape

from pygments.lexers import JsonLexer, PythonLexer, TOMLLexer, YamlLexer
from pygments.token import STANDARD_TYPES, _TokenType

from src.catalog.package import is_listing, sections


def _lines(source: str) -> list[str]:
    text = source.replace("\r\n", "\n").replace("\r", "\n")
    return text[:-1].split("\n") if text.endswith("\n") else text.split("\n")


def _css(ttype: _TokenType) -> str:
    while ttype not in STANDARD_TYPES:
        ttype = ttype.parent
    return STANDARD_TYPES[ttype]


def _calls(tokens: list[tuple[str, str]], index: int) -> bool:
    for _, value in tokens[index + 1 : index + 4]:
        if value.strip():
            return value.startswith("(")
    return False


def _tokens(text: str) -> list[tuple[str, str]]:
    if not is_listing(text):
        return _python(text)
    tokens: list[tuple[str, str]] = []
    for head, path, body in sections(text):
        tokens.append(("c1", f"{head}\n"))
        if not body:
            continue
        if path.endswith(".py") or path.startswith(("src/", "migrations/")):
            tokens += _python(body)
        else:
            lexers = {"json": JsonLexer, "lock": JsonLexer, "toml": TOMLLexer, "yml": YamlLexer, "yaml": YamlLexer}
            lexer = lexers.get(path.rsplit(".", 1)[-1])
            found = lexer(stripnl=False, ensurenl=False).get_tokens(body) if lexer else []
            tokens += [(_css(ttype), value) for ttype, value in found] or [("", body)]
    return tokens


def _python(text: str) -> list[tuple[str, str]]:
    tokens = [
        (_css(ttype), value)
        for ttype, value in PythonLexer(stripnl=False, stripall=False, ensurenl=False).get_tokens(text)
    ]
    marked: list[tuple[str, str]] = []
    origin = importing = False
    depth = 0
    for index, (css, value) in enumerate(tokens):
        if css == "kn" and value == "from":
            origin, importing = True, False
        elif css == "kn" and value == "import":
            importing, depth = origin, 0
        elif importing and value == "(":
            depth += 1
        elif importing and value == ")":
            depth -= 1
        elif "\n" in value and depth <= 0:
            origin = importing = False
        if css == "nn" or (css == "o" and value == "."):
            css = "n"
        elif css == "n" and importing:
            css = "ni"
        elif css in ("n", "nb", "bp") and _calls(tokens, index):
            css = "nf"
        marked.append((css, value))
    return marked


@lru_cache(maxsize=8)
def highlighted(source: str) -> tuple[str, ...]:
    text = "\n".join(_lines(source))
    rows: list[list[str]] = [[]]
    for css, value in _tokens(text):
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


def raw_diff(old: str, new: str, old_name: str, new_name: str) -> str:
    return "".join(
        difflib.unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True), old_name, new_name)
    )


@lru_cache(maxsize=1)
def token_css() -> str:
    groups = {
        "keyword": ("k", "kd", "kn", "kr", "kt", "ow", "o", "sa"),
        "constant": (
            "kc", "kp", "m", "mb", "mf", "mh", "mi", "mo", "il", "no",
            "se", "sh", "sr", "dl", "py", "nv", "nt", "vc", "vg", "vi", "vm",
        ),
        "string": ("s", "s1", "s2", "sb", "sc", "sd", "si", "sx", "ss", "l", "ld"),
        "comment": ("c", "c1", "ch", "cm", "cp", "cpf", "cs"),
        "function": ("nf", "fm", "nd"),
        "entity": ("nc", "ne", "ni", "nl"),
        "text": ("n", "na", "nb", "bp", "nn", "nx", "p", "pm", "x", "esc", "g", "w", "err"),
    }
    themes = {
        "light": {
            "keyword": "#cf222e", "constant": "#0550ae", "string": "#0a3069", "comment": "#59636e",
            "function": "#6639ba", "entity": "#953800", "text": "#1f2328",
        },
        "dark": {
            "keyword": "#ff7b72", "constant": "#79c0ff", "string": "#a5d6ff", "comment": "#9198a1",
            "function": "#d2a8ff", "entity": "#ffa657", "text": "#f0f6fc",
        },
    }
    return "".join(
        f'[data-theme="{theme}"] .code :is({", ".join("." + name for name in names)})'
        f" {{ color: {colors[group]}; font-style: normal; font-weight: normal }}\n"
        for theme, colors in themes.items()
        for group, names in groups.items()
    )
