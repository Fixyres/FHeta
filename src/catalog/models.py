import base64
import hashlib
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Platform = Literal["heroku", "ataraxia", "hikka"]


def platforms(userbot: str | None) -> list[str]:
    return {"hikka": ["hikka"], "ataraxia": ["heroku", "ataraxia", "hikka"]}.get(
        userbot or "heroku", ["heroku", "hikka"]
    )


class Command(BaseModel):
    name: str
    inline: bool = False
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


def clean_source(source: str) -> str:
    return source.replace("\r\n", "\n").replace("\r", "\n")


def source_sha(source: str) -> str:
    return hashlib.sha256(source.encode()).hexdigest()
