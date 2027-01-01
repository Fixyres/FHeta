import base64
import hashlib
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Platform = Literal["heroku", "ataraxia", "ethene", "hikka", "mcub", "hotaru"]


def platforms(*userbots: str | None) -> list[str]:
    accepted = {
        "heroku": ["heroku", "hikka"],
        "hikka": ["hikka"],
        "ataraxia": ["ataraxia", "heroku", "hikka"],
        "ethene": ["ethene", "ataraxia", "heroku", "hikka", "mcub", "hotaru"],
        "mcub": ["mcub", "heroku", "hikka"],
        "hotaru": ["hotaru"],
    }
    return sorted({kind for userbot in userbots or ("heroku",) for kind in accepted[userbot or "heroku"]})


def platform_name(platform: str) -> str:
    names = {"mcub": "MCUB", "ataraxia": "Ataraxia Rise", "ethene": "Ataraxia Ethene"}
    return names.get(platform) or platform.capitalize()


class Command(BaseModel):
    name: str
    inline: bool = False
    kind: Literal["guest", "bot"] | None = None
    description: dict[str, str] = Field(default_factory=dict)


class Placeholder(BaseModel):
    name: str
    description: str | None = None


class ParsedModule(BaseModel):
    name: str
    author: str | None = None
    version: str | None = None
    description: dict[str, str] = Field(default_factory=dict)
    commands: list[Command] = Field(default_factory=list)
    placeholders: list[Placeholder] = Field(default_factory=list)
    icon: str | None = None
    banner: str | None = None
    tags: str | None = None
    platform: Platform = "heroku"


class Module(ParsedModule):
    id: str
    repo: str
    path: str
    official: bool = False
    revision: str
    hint: str | None = None
    likes: int = 0
    dislikes: int = 0
    removed: bool = False
    created_at: datetime
    updated_at: datetime


def module_id(repo: str, path: str) -> str:
    digest = hashlib.sha256(f"{repo}/{path}".lower().encode()).digest()
    return base64.b32encode(digest).decode()[:12].lower()


def media_url(value: str | None) -> str | None:
    url = (value or "").strip()
    if len(url) >= 2 and url[0] == url[-1] and url[0] in "\"'":
        url = url[1:-1].strip()
    if url.startswith(("https://t.me", "http://t.me")):
        return None
    return url if url.startswith(("http://", "https://")) else None


def clean_source(source: str) -> str:
    return source.replace("\r\n", "\n").replace("\r", "\n")


def source_sha(source: str) -> str:
    return hashlib.sha256(source.encode()).hexdigest()
