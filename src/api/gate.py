import asyncio
import re
import time
from collections import OrderedDict
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlsplit

from fastapi import HTTPException
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from src.api.deps import block_banned
from src.config import Settings

MODULE = r"/v1/modules/[a-z2-7]{12}"
COLLECTION = r"/v1/collections/[a-z2-7]{10}"
# the same answer for everyone
SHARED = re.compile(
    rf"{MODULE}(/revisions|/source|/source/highlighted|/diff|/diff/raw|/signatures)?"
    rf"|{COLLECTION}/avatar\.(jpg|png)|/v1/photos/[0-9a-f]{{16}}\.jpg"
    r"|/v1/ratings|/v1/signatures/keys|/app/|/app/index\.html|/app/early\.js|/app/highlight\.css"
)
# the same answer for everyone who sent no Authorization
ANONYMOUS = re.compile(rf"{MODULE}/(comments|rating)|/v1/collections|{COLLECTION}(/comments|/history)?|/v1/search")
PARAMS = frozenset(
    ("revision", "from_revision", "to_revision", "download", "userbot", "limit", "offset", "v")
    + ("query", "official_only", "preview")
)
CONDITIONAL = (b"if-none-match", b"if-modified-since", b"if-range", b"range")

Key = tuple[str, tuple[tuple[str, str], ...]]


@dataclass(frozen=True, slots=True)
class Answer:
    until: float
    status: int
    headers: list[tuple[bytes, bytes]]
    body: bytes

    @property
    def weight(self) -> int:
        return len(self.body) + 1024

    async def send(self, send: Send) -> None:
        await send({"type": "http.response.start", "status": self.status, "headers": self.headers})
        await send({"type": "http.response.body", "body": self.body})


class Gate:
    """Runs before any route: refuses floods and foreign sites, and answers repeated public reads from memory."""

    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        self.app = app
        self.settings = settings
        own = urlsplit(settings.public_url)
        self.origin = f"{own.scheme}://{own.netloc}".encode()
        self.extra = [
            (b"x-content-type-options", b"nosniff"),
            (b"referrer-policy", b"no-referrer"),
            (b"content-security-policy", settings.content_security_policy.encode()),
        ]
        self.names = {name for name, _ in self.extra}
        self.answers: OrderedDict[Key, Answer] = OrderedDict()
        self.size = 0
        self.flights: dict[Key, asyncio.Future[Answer | None]] = {}

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope["headers"])
        if self._foreign(scope, headers):
            await JSONResponse({"detail": "forbidden"}, status_code=403)(scope, receive, send)
            return
        svc = scope["app"].state.services
        if not svc.limiter.allow(scope["client"][0] if scope.get("client") else "unknown"):
            refusal = JSONResponse({"detail": "too many requests"}, status_code=429, headers={"Retry-After": "60"})
            await refusal(scope, receive, send)
            return

        async def secured(message: Message) -> None:
            if message["type"] == "http.response.start":
                kept = [pair for pair in message.get("headers", ()) if pair[0].lower() not in self.names]
                message["headers"] = kept + self.extra
            await send(message)

        key = self._key(scope, headers)
        if key is None:
            await self.app(scope, receive, secured)
            return
        answer = self._find(key)
        if answer is None:
            flight = self.flights.get(key)
            if flight is None:
                await self._lead(key, scope, receive, secured)
                return
            answer = await asyncio.shield(flight)
        if answer is None or not await self._welcome(svc, headers):
            await self.app(scope, receive, secured)
            return
        await answer.send(send)

    def _foreign(self, scope: Scope, headers: dict[bytes, bytes]) -> bool:
        if not scope["path"].startswith("/v1/"):
            return False
        sender = headers.get(b"origin")
        if sender is not None and sender != self.origin and scope["method"] not in ("GET", "HEAD", "OPTIONS"):
            return True
        return headers.get(b"sec-fetch-site") == b"cross-site" and not (
            scope["path"] == "/v1/admin/download.diff"
            and scope["method"] in ("GET", "HEAD")
            and sender in (None, b"https://web.telegram.org")
        )

    @staticmethod
    def _key(scope: Scope, headers: dict[bytes, bytes]) -> Key | None:
        path, query = scope["path"], scope["query_string"]
        if scope["method"] != "GET" or len(query) > 2048 or any(name in headers for name in CONDITIONAL):
            return None
        if not SHARED.fullmatch(path) and (headers.get(b"authorization") or not ANONYMOUS.fullmatch(path)):
            return None
        # old clients get a different search answer, see _outdated
        if path == "/v1/search" and b"aiohttp" in headers.get(b"user-agent", b""):
            return None
        pairs = parse_qsl(query.decode("latin-1"), keep_blank_values=True)
        return path, tuple(pair for pair in pairs if pair[0] in PARAMS)

    def _find(self, key: Key) -> Answer | None:
        answer = self.answers.get(key)
        return answer if answer is not None and answer.until > time.monotonic() else None

    @staticmethod
    async def _welcome(svc, headers: dict[bytes, bytes]) -> bool:
        authorization = headers.get(b"authorization")
        if not authorization:
            return True
        try:
            await block_banned(svc, authorization.decode("latin-1"))
        except HTTPException:
            return False
        return True

    async def _lead(self, key: Key, scope: Scope, receive: Receive, send: Send) -> None:
        flight = self.flights[key] = asyncio.get_running_loop().create_future()
        start: Message | None = None
        parts: list[bytes] | None = []
        size = 0

        async def watched(message: Message) -> None:
            nonlocal start, parts, size
            if message["type"] == "http.response.start":
                await send(message)
                start = message
                return
            if message["type"] != "http.response.body" or start is None:
                parts = None
            elif parts is not None:
                body = message.get("body", b"")
                size += len(body)
                if size > self.settings.answer_max_bytes:
                    parts = None
                else:
                    parts.append(body)
                    # followers get the answer before it is written to this client, who may read slowly
                    if not message.get("more_body") and start["status"] in (200, 404):
                        flight.set_result(self._keep(key, start, b"".join(parts)))
            await send(message)

        try:
            await self.app(scope, receive, watched)
        finally:
            del self.flights[key]
            if not flight.done():
                flight.set_result(None)

    def _keep(self, key: Key, start: Message, body: bytes) -> Answer:
        answer = Answer(time.monotonic() + self.settings.answer_ttl, start["status"], start["headers"], body)
        old = self.answers.pop(key, None)
        if old is not None:
            self.size -= old.weight
        self.answers[key] = answer
        self.size += answer.weight
        while self.size > self.settings.answer_cache_bytes:
            self.size -= self.answers.popitem(last=False)[1].weight
        return answer
