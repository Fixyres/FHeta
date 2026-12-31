import ast
import re
import tomllib
from typing import Any

import yaml

from src.catalog.models import Command, ParsedModule, Placeholder, media_url
from src.catalog.nodes import by_language, chain, literal, text
from src.catalog.package import listed


def _table(value: ast.expr | None) -> dict[str, Any]:
    if not isinstance(value, ast.Dict):
        return {}
    return {
        key: _table(item) if isinstance(item, ast.Dict) else literal(item)
        for name, item in zip(value.keys, value.values, strict=True)
        if isinstance(key := literal(name), str)
    }


def _strings(trees: list[ast.Module], files: dict[str, str]) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for path in sorted(files):
        if not re.fullmatch(r"locales/[^/]+\.ya?ml", path):
            continue
        try:
            data = yaml.safe_load(files[path])
        except (yaml.YAMLError, ValueError, RecursionError):
            continue
        if isinstance(data, dict):
            whole = data and all(isinstance(item, dict) for item in data.values())
            for lang, table in data.items() if whole else [(path[8:].rsplit(".", 1)[0], data)]:
                found.setdefault(str(lang), {}).update(table)
    for tree in trees:
        for cls in ast.walk(tree):
            for item in cls.body if isinstance(cls, ast.ClassDef) else []:
                targets = item.targets if isinstance(item, ast.Assign) else [getattr(item, "target", None)]
                if any(isinstance(target, ast.Name) and target.id == "strings" for target in targets):
                    for lang, table in _table(getattr(item, "value", None)).items():
                        found[lang] = (table if isinstance(table, dict) else {}) | found.get(lang, {})
    return by_language(found)


def parse_atx(source: str) -> ParsedModule | None:
    files = listed(source)
    try:
        meta = tomllib.loads(files.get("module.toml", ""))
        trees = [ast.parse(files[path]) for path in sorted(files) if path.endswith(".py")]
    except (ValueError, SyntaxError, RecursionError, MemoryError):
        return None
    if meta.get("api") != 1 or not re.fullmatch(r"[a-z][a-z0-9_]{1,31}", text(meta.get("id"))) or not trees:
        return None
    strings = _strings(trees, files)

    def described(key: str, default: str = "") -> dict[str, str]:
        return ({"default": default} if default else {}) | {
            lang: line for lang, table in strings.items() if (line := text(table.get(key)))
        }

    commands: dict[tuple[str, str], Command] = {}
    placeholders: dict[str, Placeholder] = {}
    for tree in trees:
        for node in ast.walk(tree):
            if not isinstance(node, ast.AsyncFunctionDef):
                continue
            doc = (ast.get_docstring(node) or "").strip()
            for call in node.decorator_list:
                kind = chain(call.func)[-1:] if isinstance(call, ast.Call) else []
                if kind not in (["command"], ["inline_query"], ["guest_command"], ["placeholder"]):
                    continue
                given = call.args[0] if call.args else next((k.value for k in call.keywords if k.arg == "name"), None)
                name = text(literal(given)) or node.name
                if kind == ["placeholder"]:
                    placeholders.setdefault(name, Placeholder(name=name, description=doc or None))
                    continue
                key = {"command": "_cmd_doc_", "inline_query": "_ihandle_doc_"}.get(kind[0], "_ghandle_doc_")
                command = Command(
                    name=name.lower(),
                    inline=kind != ["command"],
                    kind="guest" if kind == ["guest_command"] else None,
                    description=described(f"{key}{name.lower()}", doc),
                )
                commands.setdefault((kind[0], command.name), command)
    tags = re.search(r"#[ \t]*meta[ \t]*fhsdesc[ \t]*[:=][ \t]*(.+)", source, re.IGNORECASE)
    developer = re.search(r"#[ \t]*meta[ \t]*developer[ \t]*[:=][ \t]*(.+)", source, re.IGNORECASE)
    return ParsedModule(
        name=text(meta.get("name")) or described("name").get("en") or meta["id"],
        author=text(meta.get("author")) or (text(developer.group(1)) if developer else "") or None,
        version=text(meta.get("version")) or None,
        description=described("_cls_doc", text(meta.get("description"))),
        commands=list(commands.values()),
        placeholders=list(placeholders.values()),
        icon=media_url(text(meta.get("icon"))),
        banner=media_url(text(meta.get("banner"))),
        tags=text(tags.group(1)) or None if tags else None,
        platform="ethene",
    )
