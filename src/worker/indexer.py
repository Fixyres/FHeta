import json
import logging
from typing import Any

import httpx
import numpy as np

from src.catalog.text import embedding_text, text_hash
from src.config import Settings
from src.db import Database
from src.search.voyage import Voyage

log = logging.getLogger(__name__)


def _short(value: Any, limit: int) -> str:
    if isinstance(value, dict):
        value = " / ".join(f"{k}: {v}" for k, v in value.items() if v)
    return " ".join(str(value or "").split())[:limit]


def hint_input(module: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": module["id"],
        "name": module.get("name", ""),
        "description": _short(module.get("description"), 400),
        "tags": _short(module.get("tags"), 100),
        "commands": [f"{c['name']}: {_short(c.get('description'), 120)}" for c in (module.get("commands") or [])[:12]],
    }


def parse_hints(content: str, ids: set[str], limit: int) -> dict[str, str]:
    start, end = content.find("{"), content.rfind("}")
    if start < 0 or end <= start:
        return {}
    try:
        data = json.loads(content[start : end + 1])
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: " ".join(v.split())[:limit] for k, v in data.items() if k in ids and isinstance(v, str) and v.strip()}


class Hinter:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.url = settings.hints_base_url.rstrip("/") + "/chat/completions"
        self.http = httpx.AsyncClient(
            timeout=settings.hints_timeout,
            headers={"Authorization": f"Bearer {settings.hints_key.get_secret_value()}"},
        )

    async def close(self) -> None:
        await self.http.aclose()

    async def generate(self, modules: list[dict[str, Any]]) -> dict[str, str]:
        batch = [hint_input(m) for m in modules]
        prompt = """You write hidden search hints for a catalog of Telegram userbot modules (Hikka/Heroku).
A user types a short query and search compares it with the module text. The hint is appended to the module text
so the module is found by the words people actually search with. The user never sees it.

For each module write a line of up to 350 characters in this format:
What: <one short sentence in English>. Что делает: <the same briefly in Russian>. Search: <6-12 comma separated phrases>

In "Search" put short phrases a person would use to look for such a module: English and Russian synonyms, slang,
transliteration, service names. Rely only on the module data, do not invent features. No authors, links or ads.
If the purpose is unclear, write "What: unclear" and words from the name.

Reply with a JSON object {id: hint} only, covering every id from the input."""
        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps(batch, ensure_ascii=False)},
        ]
        ids = {b["id"] for b in batch}
        for model in self.settings.hints_models:
            try:
                response = await self.http.post(
                    self.url, json={"model": model, "max_tokens": self.settings.hints_max_tokens, "messages": messages}
                )
                content = response.json()["choices"][0]["message"]["content"]
            except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
                log.warning("hints via %s failed: %r", model, exc)
                continue
            hints = parse_hints(content or "", ids, self.settings.hint_max_length)
            if hints:
                return hints
        return {}


class Indexer:
    def __init__(self, db: Database, voyage: Voyage, hinter: Hinter, settings: Settings) -> None:
        self.db = db
        self.voyage = voyage
        self.hinter = hinter
        self.settings = settings

    async def fill_hints(self) -> int:
        missing = await self.db.fetch(
            "select * from modules where not removed and hint is null and lower(repo) <> lower(%s) limit %s",
            self.settings.self_repo,
            self.settings.hints_per_run,
        )
        filled = 0
        size = self.settings.hints_batch
        for i in range(0, len(missing), size):
            hints = await self.hinter.generate(missing[i : i + size])
            for mid, hint in hints.items():
                await self.db.execute("update modules set hint = %s where id = %s", hint, mid)
            filled += len(hints)
        return filled

    async def fill_embeddings(self) -> int:
        stored = {
            e["module_id"]: e["text_hash"] for e in await self.db.fetch("select module_id, text_hash from embeddings")
        }
        todo: list[tuple[str, str, str]] = []
        for module in await self.db.fetch(
            "select * from modules where not removed and lower(repo) <> lower(%s)", self.settings.self_repo
        ):
            text = embedding_text(module)
            digest = text_hash(text)
            if stored.get(module["id"]) != digest:
                todo.append((module["id"], text, digest))
        if not todo:
            return 0
        vectors = await self.voyage.embed_documents([text for _, text, _ in todo])
        if vectors is None:
            return 0
        async with self.db.tx() as conn:
            for (mid, _, digest), vector in zip(todo, vectors, strict=True):
                await conn.execute(
                    "insert into embeddings (module_id, text_hash, model, vector) values (%s, %s, %s, %s) "
                    "on conflict (module_id) do update set text_hash = excluded.text_hash, model = excluded.model, "
                    "vector = excluded.vector",
                    (mid, digest, self.voyage.embed_model, np.asarray(vector, dtype=np.float32).tobytes()),
                )
            await self.db.bump_catalog(conn)
        return len(todo)

    async def run_once(self) -> None:
        hints = await self.fill_hints()
        vectors = await self.fill_embeddings()
        if hints or vectors:
            log.info("indexed: %s hints, %s vectors", hints, vectors)
