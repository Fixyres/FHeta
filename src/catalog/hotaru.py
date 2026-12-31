import ast
import json
import re
import tomllib
from typing import Any

from src.catalog.models import Command, ParsedModule, Placeholder, media_url
from src.catalog.nodes import by_language, literal, text
from src.catalog.package import listed


def _table(value: object) -> dict[str, Any]:
    return {key: item for key, item in value.items() if isinstance(key, str)} if isinstance(value, dict) else {}


def _names(value: object) -> list[str]:
    return list(dict.fromkeys(name for item in value if (name := text(item)))) if isinstance(value, list) else []


def _localized(lexicon: dict[str, dict[str, Any]], *path: str) -> dict[str, str]:
    found = {}
    for lang, value in lexicon.items():
        for key in path:
            value = _table(value).get(key)
        if line := text(value):
            found[lang] = line
    return found


def _placeholders(manifest: dict[str, Any], lexicon: dict[str, dict[str, Any]]) -> list[Placeholder]:
    items = []
    for name, field in _table(manifest.get("template_fields")).items():
        if not isinstance(field, dict) or field.get("scope", "private") == "private":
            continue
        texts = _table(field.get("description")) or _localized(lexicon, "strings", text(field.get("description_key")))
        items.append(
            Placeholder(
                name=f"{manifest['id']}/{name}",
                description=text(field.get("description"))
                or text(texts.get("en") or texts.get("ru") or next(iter(texts.values()), None))
                or None,
            )
        )
    return items


def _module(manifest: dict[str, Any], source: str) -> ParsedModule | None:
    if not all(text(manifest.get(key)) for key in ("id", "version")):
        return None
    if not all(isinstance(manifest.get(key), list) for key in ("commands", "capabilities")):
        return None
    lexicon = {
        lang: _table(table)
        for lang, table in by_language(manifest.get("lexicon", manifest.get("translations"))).items()
    }
    name = text(manifest.get("name"))
    titles = _localized(lexicon, "name")
    if not name or name == manifest["id"]:
        name = titles.get("en") or next(iter(titles.values()), name) or text(manifest["id"])
    developer = re.search(r"#[ \t]*meta[ \t]*developer[ \t]*[:=][ \t]*(.+)", source, re.IGNORECASE)
    tags = re.search(r"#[ \t]*meta[ \t]*fhsdesc[ \t]*[:=][ \t]*(.+)", source, re.IGNORECASE)
    return ParsedModule(
        name=name,
        author=text(manifest.get("developer")) or (text(developer.group(1)) if developer else "") or None,
        version=text(manifest["version"]),
        description=_localized(lexicon, "description"),
        commands=[
            Command(
                name=command,
                inline=key == "inline_commands",
                kind="bot" if key == "bot_commands" else None,
                description=_localized(lexicon, key.removeprefix("bot_"), command, "description"),
            )
            for key in ("commands", "inline_commands", "bot_commands")
            for command in _names(manifest.get(key))
        ],
        placeholders=_placeholders(manifest, lexicon),
        banner=media_url(text(manifest.get("banner"))),
        tags=text(tags.group(1)) or None if tags else None,
        platform="hotaru",
    )


def parse_text(source: str, tree: ast.Module) -> ParsedModule | None:
    first = tree.body[0] if tree.body else None
    if not isinstance(first, ast.Assign | ast.AnnAssign):
        return None
    targets = first.targets if isinstance(first, ast.Assign) else [first.target]
    if len(targets) != 1 or not isinstance(targets[0], ast.Name) or targets[0].id != "HOTARU":
        return None
    manifest = literal(first.value)
    return _module(manifest, source) if isinstance(manifest, dict) else None


def _handlers(tree: ast.Module) -> list[tuple[str, str, str]]:
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.AsyncFunctionDef):
            continue
        for decorator in node.decorator_list:
            call = decorator if isinstance(decorator, ast.Call) else None
            label = ast.unparse(call.func if call else decorator).split(".")[-1]
            keys = {
                "command": "commands",
                "group": "commands",
                "inline": "inline_commands",
                "bot_command": "bot_commands",
            }
            if label not in keys:
                continue
            options = {item.arg: literal(item.value) for item in call.keywords} if call else {}
            name = options.get("name") or (literal(call.args[0]) if call and call.args else None) or node.name
            description = options.get("description") or ast.get_docstring(node)
            found.append((keys[label], text(name), text(description)))
    return found


def parse_package(source: str) -> ParsedModule | None:
    files = listed(source)
    try:
        project = tomllib.loads(files.get("hotaru.toml", ""))
        lexicon = {
            path.removeprefix("locales/").removesuffix(".json"): json.loads(body)
            for path, body in files.items()
            if path.startswith("locales/")
        }
        trees = [ast.parse(files[path]) for path in sorted(files) if path.startswith(("src/", "migrations/"))]
    except (ValueError, SyntaxError, RecursionError, MemoryError):
        return None
    package = _table(project.get("package"))
    if not all(text(package.get(key)) for key in ("id", "version", "entrypoint")):
        return None
    english = lexicon.setdefault("en", {})
    if not all(isinstance(table, dict) for table in lexicon.values()):
        return None
    english.setdefault("description", package.get("description"))
    manifest: dict[str, Any] = {
        "id": package["id"],
        "version": package["version"],
        "name": package.get("name"),
        "developer": package.get("author"),
        "banner": package.get("banner"),
        "commands": [],
        "inline_commands": [],
        "bot_commands": [],
        "capabilities": [],
        "lexicon": lexicon,
    }
    for kind, name, description in (handler for tree in trees for handler in _handlers(tree)):
        manifest[kind].append(name)
        if isinstance(english.setdefault(kind.removeprefix("bot_"), {}), dict):
            english[kind.removeprefix("bot_")].setdefault(name, {"description": description})
    return _module(manifest, source)
