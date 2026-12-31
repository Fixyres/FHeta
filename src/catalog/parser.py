import ast
import json
import re
import sys
from functools import cache
from pathlib import Path
from typing import Any

from src.catalog.ethene import parse_atx
from src.catalog.hotaru import parse_package, parse_text
from src.catalog.mcub import parse_native
from src.catalog.models import Command, ParsedModule, Placeholder, Platform, media_url
from src.catalog.nodes import chain as _chain
from src.catalog.package import is_listing
from src.config import get_settings


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1].strip()
    return value


def _media(source: str, name: str) -> str | None:
    found = re.search(rf"#\s*meta\s*{name}\s*[:=]\s*(.+)", source, re.IGNORECASE)
    return media_url(found.group(1)) if found else None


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


def _is_ethene(tree: ast.Module) -> bool:
    optional = _optional(tree)
    names: set[str] = set()
    for node in ast.walk(tree):
        if id(node) in optional:
            continue
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return any(f"{name}.".startswith("ataraxia.api.") for name in names)


def _optional(tree: ast.Module) -> set[int]:
    return {
        id(node)
        for block in ast.walk(tree)
        if isinstance(block, ast.Try)
        and any(
            handler.type is None
            or {
                part.id if isinstance(part, ast.Name) else part.attr
                for part in ast.walk(handler.type)
                if isinstance(part, ast.Name | ast.Attribute)
            }
            & {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}
            for handler in block.handlers
        )
        for stmt in block.body
        for node in ast.walk(stmt)
    }


@cache
def _hikka() -> dict[str, Any]:
    return json.loads(Path(__file__).with_name("hikka.json").read_text())


def _tl_path(parts: list[str]) -> str:
    return ".".join(parts[1:] if parts[:1] == ["tl"] else parts)


def _tl_missing(parts: list[str]) -> bool:
    names = _hikka()["hikkatl"].get(_tl_path(parts[:-1]))
    whole = _hikka()["hikkatl"].get(_tl_path(parts))
    return bool(names and ("*" in names or parts[-1] in names) or whole == ["*"])


def _platform(source: str, tree: ast.Module, placeholders: bool) -> Platform:
    if _is_ataraxia(source, tree):
        return "ataraxia"
    if placeholders or re.search(r"^\s*#\s*scope\s*:\s*heroku", source, re.IGNORECASE | re.MULTILINE):
        return "heroku"
    minimum = re.search(r"^\s*#\s*scope\s*:\s*hikka_min\s+(\d+)\.(\d+)\.(\d+)", source, re.IGNORECASE | re.MULTILINE)
    if minimum and tuple(map(int, minimum.groups())) > (1, 6, 3):
        return "heroku"
    optional = _optional(tree)
    surface = _hikka()
    aliases: dict[str, list[str]] = {}
    own = (
        {
            node.attr
            for node in ast.walk(tree)
            if isinstance(node, ast.Attribute)
            and isinstance(node.ctx, ast.Store)
            and isinstance(node.value, ast.Name)
            and node.value.id == "self"
        }
        | {
            item.name
            for cls in ast.walk(tree)
            if isinstance(cls, ast.ClassDef)
            for item in cls.body
            if isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)
        }
        | {
            target.id
            for cls in ast.walk(tree)
            if isinstance(cls, ast.ClassDef)
            for item in cls.body
            if isinstance(item, ast.Assign | ast.AnnAssign)
            for target in (item.targets if isinstance(item, ast.Assign) else [item.target])
            if isinstance(target, ast.Name)
        }
    )
    for node in ast.walk(tree):
        if id(node) in optional:
            continue
        if isinstance(node, ast.Import):
            for alias in node.names:
                root, *rest = alias.name.split(".")
                if root in ("heroku", "herokutl"):
                    return "heroku"
                if root in ("telethon", "hikkatl"):
                    aliases[alias.asname or root] = rest if alias.asname else []
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            root, *rest = node.module.split(".")
            if root in ("heroku", "herokutl"):
                return "heroku"
            if root in ("telethon", "hikkatl"):
                for alias in node.names:
                    parts = [*rest, alias.name]
                    if alias.name[:1].isupper():
                        if _tl_path(rest).startswith(("functions", "types")) and _tl_missing(parts):
                            return "heroku"
                    else:
                        if _tl_path(parts).startswith(("functions", "types")) and _tl_missing(parts):
                            return "heroku"
                        aliases[alias.asname or alias.name] = parts
        elif (
            isinstance(node, ast.ImportFrom)
            and node.level
            and node.module in ("utils", "loader")
            and any(alias.name in surface[node.module] for alias in node.names)
        ):
            return "heroku"
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            chain = _chain(node.func)
            keywords = {keyword.arg for keyword in node.keywords if keyword.arg}
            if not keywords or len(chain) < 2:
                continue
            kind = (
                chain[0]
                if len(chain) == 2 and chain[0] in ("utils", "loader")
                else "inline"
                if chain[:2] == ["self", "inline"] and len(chain) == 3
                else "client"
                if len(chain) >= 3 and chain[-2] in ("client", "_client")
                else "message"
                if len(chain) == 2 and chain[0] in ("message", "msg", "m", "event", "e", "reply", "r", "call", "Button")
                else "module"
                if len(chain) == 2 and chain[0] == "self" and chain[1] not in own
                else None
            )
            if kind and keywords & set(surface["kwargs"][kind].get(chain[-1], [])):
                return "heroku"
        elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load):
            chain = _chain(node)
            if len(chain) < 2:
                continue
            head, *tail = chain
            if (
                len(chain) == 2
                and head in ("message", "msg", "m", "event", "e", "reply", "r", "call")
                and tail[0] in surface["message"]
            ):
                return "heroku"
            if head in ("utils", "loader") and len(chain) == 2 and tail[0] in surface[head]:
                return "heroku"
            if head == "self" and len(chain) == 2 and tail[0] not in own and tail[0] in surface["module"]:
                return "heroku"
            if chain[:2] == ["self", "inline"] and len(chain) == 3 and tail[1] in surface["inline"]:
                return "heroku"
            if len(chain) >= 3 and chain[-2] in ("client", "_client") and chain[-1] in surface["client"]:
                return "heroku"
            if head in aliases and tail[-1][:1].isupper():
                parts = [*aliases[head], *tail]
                if _tl_path(parts[:-1]).startswith(("functions", "types")) and _tl_missing(parts):
                    return "heroku"
    return "hikka"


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
        is_guest = "guest_command" in decorators
        if not (is_command or is_inline or is_guest):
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
            if is_guest and f"_ghandle_doc_{name}" in table:
                docs[lang] = table[f"_ghandle_doc_{name}"]
        if is_guest:
            commands.append(Command(name=name, inline=True, kind="guest", description=docs))
        elif is_command and is_inline:
            commands.append(Command(name=func.name, inline=False, description=docs))
            commands.append(Command(name=name, inline=True, description=docs))
        else:
            commands.append(Command(name=name, inline=is_inline, description=docs))
    return commands


def _is_module_class(cls: ast.ClassDef) -> bool:
    return any(isinstance(base, ast.Attribute) and base.attr == "Module" for base in cls.bases)


def local_imports(source: str, path: str, paths: set[str]) -> set[str]:
    if is_listing(source):
        return set()
    folder = path[: path.rfind("/") + 1]
    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return {
        name
        for name in names - sys.stdlib_module_names
        if any(p == f"{folder}{name}.py" or p.startswith(f"{folder}{name}/") for p in paths)
    }


def parse_module(source: str, path: str = "") -> ParsedModule | None:
    if len(source.encode()) > get_settings().module_max_bytes:
        return None
    if is_listing(source):
        return parse_atx(source) if source.startswith("# ===== module.toml, ") else parse_package(source)
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return None

    if path.endswith(".atx") or _is_ethene(tree):
        return None
    classes = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and _is_module_class(n)]
    if path.endswith(".hmod"):
        return parse_text(source, tree)
    if not classes and (native := parse_text(source, tree) or parse_native(source, tree, path)):
        return native
    title, tables = _strings(tree)
    descriptions: dict[str, str] = {}
    commands: list[Command] = []
    for cls in classes:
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
    placeholders = _Placeholders().collect(tree)
    return ParsedModule(
        name=str(title),
        author=author,
        version=_version(source),
        description=descriptions,
        commands=commands,
        placeholders=placeholders,
        icon=_media(source, "pic"),
        banner=_media(source, "banner"),
        tags=tags.group(1).strip() if tags else None,
        platform=_platform(source, tree, bool(placeholders)),
    )
