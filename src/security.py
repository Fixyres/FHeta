import base64
import hashlib
import hmac
import json
import secrets
from typing import Any
from urllib.parse import parse_qsl

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class Keyring:
    def __init__(self, pepper: str) -> None:
        self._pepper = pepper.encode()

    def _mac(self, purpose: str, value: str) -> bytes:
        return hmac.new(self._pepper, f"{purpose}:{value}".encode(), hashlib.sha256).digest()

    def token(self, token: str) -> bytes:
        return self._mac("token", token)

    def user(self, tg_id: int | str) -> bytes:
        return self._mac("user", str(int(tg_id)))


class Vault:
    def __init__(self, key_b64: str) -> None:
        self._aead = AESGCM(base64.urlsafe_b64decode(key_b64))

    def seal(self, value: Any, context: str) -> bytes:
        nonce = secrets.token_bytes(12)
        plain = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()
        return nonce + self._aead.encrypt(nonce, plain, context.encode())

    def open(self, blob: bytes, context: str) -> Any:
        return json.loads(self._aead.decrypt(blob[:12], blob[12:], context.encode()))


def verify_init_data(init_data: str, bot_token: str, max_age: int, now: float) -> dict[str, Any] | None:
    pairs = dict(parse_qsl(init_data, keep_blank_values=True, strict_parsing=False))
    received = pairs.pop("hash", None)
    if not received or "user" not in pairs:
        return None
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received):
        return None
    try:
        issued = int(pairs.get("auth_date", "0"))
        user = json.loads(pairs["user"])
    except ValueError:
        return None
    if now - issued > max_age or not isinstance(user, dict) or "id" not in user:
        return None
    return user
