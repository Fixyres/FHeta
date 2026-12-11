import hashlib
from collections.abc import Mapping
from typing import Any


class _Lines:
    def __init__(self) -> None:
        self.lines: list[str] = []
        self._seen: set[str] = set()

    def add(self, label: str, value: Any, limit: int | None = None) -> None:
        if not value:
            return
        text = str(value).strip()
        if limit:
            text = text[:limit]
        text = " ".join(text.split())
        if len(text) > 2 and text.lower() not in self._seen:
            self._seen.add(text.lower())
            self.lines.append(f"{label}: {text}")

    def render(self, limit: int) -> str:
        text = "\n".join(self.lines)
        if len(text) > limit:
            text = text[:limit]
            cut = text.rfind(" ")
            if cut > 0:
                text = text[:cut]
        return text


def _pick(texts: Any, order: tuple[str, ...]) -> str | None:
    if not texts:
        return None
    if isinstance(texts, str):
        return texts
    for lang in order:
        if texts.get(lang):
            return texts[lang]
    return next((t for t in texts.values() if t), None)


def _build(module: Mapping[str, Any], max_ph: int, limit: int) -> str:
    out = _Lines()
    out.add("Name", module.get("name"))
    out.add("Author", module.get("author"))
    out.add("Tags", module.get("tags"))
    out.add("Description", _pick(module.get("description"), ("en", "default", "ru")), 500)
    for cmd in (module.get("commands") or [])[:10]:
        out.add(
            f"Command name: {cmd['name']}, command description",
            _pick(cmd.get("description"), ("en", "default", "ru")),
            200,
        )
    for ph in (module.get("placeholders") or [])[:max_ph]:
        name = ph.get("name", "")
        if ph.get("description"):
            out.add(f"Placeholder {{{name}}}, placeholder description", ph["description"], 200)
        else:
            out.add("Placeholder", f"{{{name}}}")
    text = out.render(limit)
    hint = module.get("hint")
    return f"{text}\nSearch hints: {hint}" if hint else text


def embedding_text(module: Mapping[str, Any]) -> str:
    return _build(module, 15, 10000)


def rerank_text(module: Mapping[str, Any]) -> str:
    return _build(module, 20, 4096)


def text_hash(text: str) -> str:
    return hashlib.blake2b(text.encode(), digest_size=16).hexdigest()
