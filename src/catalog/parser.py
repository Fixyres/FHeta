import ast
import re

from src.catalog.models import Command, ParsedModule, Placeholder
from src.config import get_settings


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1].strip()
    return value


def _media_url(match: re.Match | None) -> str | None:
    if not match:
        return None
    url = _unquote(match.group(1))
    if url.startswith(("https://t.me", "http://t.me")):
        return None
    return url if url.startswith(("http://", "https://")) else None


def _version(source: str) -> str | None:
    match = re.search(r"__version__\s*=\s*\(([^)]+)\)", source)
    if not match:
        return None
    parts = [_unquote(p) for p in match.group(1).split(",")]
    parts = [p for p in parts if p and p.lower() not in ("true", "false", "none")]
    return ".".join(parts) or None


def _call_name(node: ast.Call) -> str:
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    if isinstance(node.func, ast.Name):
        return node.func.id
    return ""


def _target_name(node: ast.expr) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "self":
        return f"self.{node.attr}"
    return None


def _const(node: ast.expr | None) -> object:
    return node.value if isinstance(node, ast.Constant) else None


def _is_ataraxia(source: str, tree: ast.Module) -> bool:
    if re.search(r"^\s*#\s*scope\s*:\s*ataraxia(?:_only)?\s*$", source, re.IGNORECASE | re.MULTILINE):
        return True
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(a.name.split(".")[0] in ("ataraxia", "ataraxiatl") for a in node.names):
            return True
        if (
            isinstance(node, ast.ImportFrom)
            and node.level == 0
            and node.module
            and node.module.split(".")[0] in ("ataraxia", "ataraxiatl")
        ):
            return True
    return False


class _Placeholders:
    def __init__(self) -> None:
        self.items: dict[str, Placeholder] = {}

    def add(self, name: object, description: object) -> None:
        if name is None or str(name) in self.items:
            return
        text = str(description) if description is not None else None
        self.items[str(name)] = Placeholder(name=str(name), description=text or None)

    def collect(self, tree: ast.Module) -> list[Placeholder]:
        tuples: dict[str, list[tuple[object, object]]] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and "register_placeholder" in _call_name(node):
                self._from_call(node)
            elif isinstance(node, ast.Assign) and isinstance(node.value, ast.List):
                rows = [
                    (_const(e.elts[0]), _const(e.elts[2]) if len(e.elts) >= 3 else None)
                    for e in node.value.elts
                    if isinstance(e, ast.Tuple) and len(e.elts) >= 2 and isinstance(e.elts[0], ast.Constant)
                ]
                for target in node.targets:
                    name = _target_name(target)
                    if name and rows:
                        tuples[name] = rows
            elif (
                isinstance(node, ast.For)
                and (name := _target_name(node.iter)) in tuples
                and any(
                    isinstance(sub, ast.Call) and "register_placeholder" in _call_name(sub) for sub in ast.walk(node)
                )
            ):
                for ph_name, ph_desc in tuples[name]:
                    self.add(ph_name, ph_desc)
        return list(self.items.values())

    def _from_call(self, node: ast.Call) -> None:
        name = _const(node.args[0]) if node.args else None
        description = _const(node.args[2]) if len(node.args) >= 3 else None
        for kw in node.keywords:
            if kw.arg in ("placeholder", "name") and isinstance(kw.value, ast.Constant):
                name = kw.value.value
            elif kw.arg == "description" and isinstance(kw.value, ast.Constant):
                description = kw.value.value
        self.add(name, description)


def _strings(tree: ast.Module) -> tuple[str | None, dict[str, dict[str, str]]]:
    title = None
    tables: dict[str, dict[str, str]] = {}
    for cls in (n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)):
        for stmt in cls.body:
            if not isinstance(stmt, ast.Assign) or not isinstance(stmt.value, ast.Dict):
                continue
            for target in stmt.targets:
                if not isinstance(target, ast.Name):
                    continue
                var = target.id
                if var != "strings" and not var.startswith("strings_"):
                    continue
                table = {
                    str(k.value): str(v.value)
                    for k, v in zip(stmt.value.keys, stmt.value.values, strict=False)
                    if isinstance(k, ast.Constant) and isinstance(v, ast.Constant) and v.value is not None
                }
                if var == "strings" and table.get("name"):
                    title = table["name"]
                if table:
                    tables["default" if var == "strings" else var.split("_", 1)[1]] = table
    return title, tables


def _decorators(func: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    names = []
    for dec in func.decorator_list:
        target = dec.func if isinstance(dec, ast.Call) else dec
        if isinstance(target, ast.Attribute):
            names.append(target.attr)
        elif isinstance(target, ast.Name):
            names.append(target.id)
    return names


def _commands(cls: ast.ClassDef, tables: dict[str, dict[str, str]]) -> list[Command]:
    commands: list[Command] = []
    for func in cls.body:
        if not isinstance(func, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        decorators = _decorators(func)
        is_command = "command" in decorators or func.name.endswith("cmd")
        is_inline = "inline_handler" in decorators or func.name.endswith("_inline_handler")
        if not (is_command or is_inline):
            continue
        name = func.name[:-3] if func.name.endswith("cmd") else func.name
        if is_inline and func.name.endswith("_inline_handler"):
            name = func.name[: -len("_inline_handler")]
        docs: dict[str, str] = {}
        for dec in func.decorator_list:
            if isinstance(dec, ast.Call):
                for kw in dec.keywords:
                    if kw.arg and kw.arg.endswith("_doc") and isinstance(kw.value, ast.Constant):
                        docs[kw.arg[:-4]] = str(kw.value.value)
        if docstring := ast.get_docstring(func):
            docs["default"] = docstring.strip()
        for lang, table in tables.items():
            cmd_key, inline_key = f"_cmd_doc_{name}", f"_ihandle_doc_{name}"
            if is_command and cmd_key in table:
                docs[lang] = table[cmd_key]
            if is_inline and inline_key in table:
                docs[lang] = table[inline_key]
            if is_inline and cmd_key in table:
                docs[lang] = table[cmd_key]
        if is_command and is_inline:
            commands.append(Command(name=func.name, inline=False, description=docs))
            commands.append(Command(name=name, inline=True, description=docs))
        else:
            commands.append(Command(name=name, inline=is_inline, description=docs))
    return commands


def _is_module_class(cls: ast.ClassDef) -> bool:
    return any(isinstance(base, ast.Attribute) and base.attr == "Module" for base in cls.bases)


def parse_module(source: str) -> ParsedModule | None:
    if len(source.encode()) > get_settings().module_max_bytes:
        return None
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return None

    title, tables = _strings(tree)
    descriptions: dict[str, str] = {}
    commands: list[Command] = []
    for cls in (n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and _is_module_class(n)):
        if not title:
            title = cls.name[:-3] if cls.name.endswith(("Mod", "mod")) else cls.name
        if docstring := ast.get_docstring(cls):
            descriptions["default"] = docstring
        for lang, table in tables.items():
            if "_cls_doc" in table:
                descriptions[lang] = table["_cls_doc"]
        commands.extend(_commands(cls, tables))
    if not title:
        return None

    author = next(
        (
            m.group(1).strip()
            for line in source.splitlines()
            if (m := re.search(r"#\s*meta\s*developer\s*[:=]\s*(.+)", line, re.IGNORECASE))
        ),
        None,
    )
    tags = re.search(r"#\s*meta\s*fhsdesc\s*[:=]\s*(.+)", source, re.IGNORECASE)
    return ParsedModule(
        name=str(title),
        author=author,
        version=_version(source),
        description=descriptions,
        commands=commands,
        placeholders=_Placeholders().collect(tree),
        icon=_media_url(re.search(r"#\s*meta\s*pic\s*[:=]\s*(.+)", source, re.IGNORECASE)),
        banner=_media_url(re.search(r"#\s*meta\s*banner\s*[:=]\s*(.+)", source, re.IGNORECASE)),
        tags=tags.group(1).strip() if tags else None,
        platform="ataraxia" if _is_ataraxia(source, tree) else "heroku",
    )
