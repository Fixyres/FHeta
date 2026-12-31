import ast
import re
from pathlib import PurePosixPath
from typing import Any

from src.catalog.models import Command, ParsedModule, Placeholder, media_url
from src.catalog.nodes import by_language, chain, literal, text


def _header(source: str, names: str) -> str | None:
    found = re.search(
        rf"^[ \t]*#[ \t]*(?:meta[ \t]*:?[ \t]*)?(?:{names})[ \t]*:[ \t]*(\S.*)$", source, re.IGNORECASE | re.MULTILINE
    )
    return found.group(1).strip() if found else None


def _bot_side() -> dict[str, str]:
    return {"guest_command": "guest", "bot_command": "bot"}


def _native(tree: ast.Module) -> tuple[set[str], dict[str, str]]:
    aliases: set[str] = set()
    names: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for item in node.names:
                if item.name == "core.lib.loader.module_base":
                    aliases.add(item.asname or item.name)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            for item in node.names:
                if node.module == "core.lib.loader" and item.name == "module_base":
                    aliases.add(item.asname or item.name)
                elif node.module in ("core.lib.loader.module_base", "core.lib.loader"):
                    names[item.asname or item.name] = item.name
                    if item.name == "*":
                        names.update({name: name for name in ("ModuleBase", "command", "inline", *_bot_side())})
    return aliases, names


def _kind(node: ast.expr, aliases: set[str], names: dict[str, str]) -> str | None:
    parts = chain(node)
    if len(parts) == 1:
        return names.get(parts[0])
    return parts[-1] if ".".join(parts[:-1]) in aliases else None


def _localized(value: object) -> dict[str, str]:
    return {lang: line for lang, item in by_language(value).items() if (line := text(item))}


def _attribute(cls: ast.ClassDef | None, *names: str) -> Any:
    for name in names:
        for item in cls.body if cls else []:
            targets = item.targets if isinstance(item, ast.Assign) else []
            if isinstance(item, ast.AnnAssign):
                targets = [item.target]
            if any(isinstance(target, ast.Name) and target.id == name for target in targets):
                value = literal(item.value)
                if value:
                    return value
    return None


def _docs(call: ast.Call, handler: ast.AST | None) -> dict[str, str]:
    docs: dict[str, Any] = {}
    for item in call.keywords:
        if item.arg == "doc":
            docs.update(_localized(literal(item.value)))
        elif item.arg and item.arg.startswith("doc_"):
            docs.update(_localized({item.arg[4:]: literal(item.value)}))
    if docs or not isinstance(handler, ast.FunctionDef | ast.AsyncFunctionDef):
        return docs
    line = (ast.get_docstring(handler) or "").strip().split("\n")[0].strip()
    return {"default": line} if line else {}


def _commands(tree: ast.Module, aliases: set[str], names: dict[str, str]) -> list[Command]:
    functions = {node.name: node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)}
    calls: list[tuple[ast.Call, ast.AST | None]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            calls.extend((item, node) for item in node.decorator_list if isinstance(item, ast.Call))
        elif isinstance(node, ast.Call) and len(node.args) > 1:
            target = chain(node.args[1])
            calls.append((node, functions.get(target[-1]) if target else None))
    found: dict[tuple[str, str], tuple[int, Command]] = {}
    for call, handler in calls:
        parts = chain(call.func)
        kind = _kind(call.func, aliases, names)
        if parts[-1:] in (["register_command"], ["register_inline_handler"]):
            kind = parts[-1].removeprefix("register_").removesuffix("_handler")
        elif parts[-2:-1] == ["register"] and parts[-1] in ("command", *_bot_side()):
            kind = parts[-1]
        if kind not in ("command", "inline", *_bot_side()):
            continue
        pattern = call.args[0] if call.args else next((k.value for k in call.keywords if k.arg == "pattern"), None)
        name = text(literal(pattern))
        if name and kind in ("command", "guest_command"):
            name = re.sub(r"^\^?\\?\.?", "", name).removesuffix("$")
        elif kind == "bot_command":
            name = name.lstrip("/").split(" ")[0]
        if name:
            command = Command(
                name=name,
                inline=kind in ("inline", "guest_command"),
                kind=_bot_side().get(kind),
                description=_docs(call, handler),
            )
            found.setdefault((name, kind), (call.lineno, command))
    return [command for _, command in sorted(found.values(), key=lambda item: item[0])]


def _placeholders(tree: ast.Module) -> list[Placeholder]:
    found: dict[str, tuple[int, Placeholder]] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        parts = chain(node.func)
        place = {"placeholders": 0, "register_placeholder": 1}.get(parts[-1] if parts else "")
        if place is None:
            continue
        options = {item.arg: item.value for item in node.keywords}
        name = text(literal(node.args[place] if len(node.args) > place else options.get("key")))
        if name:
            description = text(literal(options.get("description")))
            found.setdefault(name, (node.lineno, Placeholder(name=name, description=description or None)))
    return [item for _, item in sorted(found.values(), key=lambda item: item[0])]


def parse_native(source: str, tree: ast.Module, path: str) -> ParsedModule | None:
    aliases, names = _native(tree)
    cls = next(
        (
            node
            for node in tree.body
            if isinstance(node, ast.ClassDef)
            and any(_kind(base, aliases, names) == "ModuleBase" for base in node.bases)
        ),
        None,
    )
    register = next(
        (
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
            and node.name == "register"
            and node.args.args
            and node.args.args[0].arg in ("kernel", "client")
        ),
        None,
    )
    if cls is None and register is None:
        return None
    headers = {
        "name": _header(source, "name"),
        "author": _header(source, "author|developer"),
        "version": _header(source, "version"),
        "description": _header(source, "description"),
    }
    commands = _commands(tree, aliases, names)
    if cls is None and not commands and not any(headers.values()):
        return None
    name = text(_attribute(cls, "name")) or headers["name"] or PurePosixPath(path).stem or (cls.name if cls else "")
    if not name:
        return None
    author = text(_attribute(cls, "author")) or headers["author"] or ""
    nested = re.search(r"(?:^|[;,])\s*author\s*:\s*(.+)$", author, re.IGNORECASE)
    author = re.sub(r"^\s*port\s*:\s*", "", nested.group(1) if nested else author, flags=re.IGNORECASE).strip()
    description = _attribute(cls, "description")
    texts = _localized(description)
    if not texts and (plain := text(description) or text(ast.get_docstring(cls) if cls else None)):
        texts = {"default": plain}
    if not texts and headers["description"]:
        texts = _localized(
            dict(
                re.findall(
                    r"(?:^|\s*[|/]\s*)(ru|en|uk)\s*:\s*(.*?)(?=\s*[|/]\s*(?:ru|en|uk)\s*:|$)",
                    headers["description"],
                    re.IGNORECASE,
                )
            )
        ) or {"default": headers["description"]}
    return ParsedModule(
        name=name,
        author=None if author.lower() == "unknown" else author or None,
        version=text(_attribute(cls, "version")) or headers["version"],
        description=texts,
        commands=commands,
        placeholders=_placeholders(tree),
        icon=media_url(_header(source, "pic")),
        banner=media_url(text(_attribute(cls, "banner_url", "banner", "image", "photo")))
        or media_url(_header(source, "banner(?:_url)?")),
        tags=_header(source, "fhsdesc"),
        platform="mcub",
    )
