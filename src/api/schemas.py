from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

from src.catalog.models import Command, Placeholder, Platform

Vote = Literal["like", "dislike"]


class Owner(BaseModel):
    name: str | None
    username: str | None
    photo: str | None
    repo: str
    banned: bool
    admin: bool = False


class Coauthor(BaseModel):
    username: str
    kind: Literal["user", "channel"]
    name: str | None
    photo: str | None
    repo: str | None


class ModuleCard(BaseModel):
    id: str
    name: str
    author: str | None
    owner: Owner | None
    coauthors: list[Coauthor]
    version: str | None
    description: dict[str, str]
    commands: list[Command]
    placeholders: list[Placeholder]
    icon: str | None
    banner: str | None
    banner_size: tuple[int, int] | None
    platform: Platform
    official: bool
    likes: int
    dislikes: int
    install_url: str


class ModuleDetail(ModuleCard):
    repo: str
    path: str
    revision: str
    updated_at: datetime


class SearchResponse(BaseModel):
    query: str
    mode: Literal["author", "semantic", "text"]
    collections: list[dict[str, Any]]
    results: list[ModuleCard]


class Revision(BaseModel):
    revision: str
    created_at: datetime
    has_diff: bool


class HighlightedSource(BaseModel):
    revision: str
    created_at: datetime
    lines: list[str]


class DiffLine(BaseModel):
    kind: Literal["context", "added", "removed"]
    old: int | None
    new: int | None
    html: str


class DiffHunk(BaseModel):
    header: str
    lines: list[DiffLine]


class Diff(BaseModel):
    from_revision: str
    to_revision: str
    hunks: list[DiffHunk]


class Rating(BaseModel):
    likes: int
    dislikes: int
    my_vote: Vote | None


class RatingRequest(BaseModel):
    vote: Vote


def rating(counts: dict[str, int], mine: int) -> dict[str, Any]:
    return {
        "likes": counts["likes"],
        "dislikes": counts["dislikes"],
        "my_vote": {1: "like", -1: "dislike"}.get(mine),
    }


def card(
    module: dict[str, Any], base_url: str, likes: int | None = None, dislikes: int | None = None
) -> dict[str, Any]:
    return {
        "id": module["id"],
        "name": module["name"],
        "author": module.get("author"),
        "owner": module.get("owner"),
        "coauthors": module.get("coauthors") or [],
        "version": module.get("version"),
        "description": module.get("description") or {},
        "commands": module.get("commands") or [],
        "placeholders": module.get("placeholders") or [],
        "icon": module.get("icon"),
        "banner": module.get("banner") if module.get("banner_width") else None,
        "banner_size": (module["banner_width"], module["banner_height"]) if module.get("banner_width") else None,
        "platform": module["platform"],
        "official": bool(module.get("official")),
        "likes": module.get("likes", 0) if likes is None else likes,
        "dislikes": module.get("dislikes", 0) if dislikes is None else dislikes,
        "install_url": f"{base_url}/v1/modules/{module['id']}/source",
    }


def detail(module: dict[str, Any], base_url: str) -> dict[str, Any]:
    return card(module, base_url) | {
        "repo": module["repo"],
        "path": module["path"],
        "revision": module["revision"],
        "updated_at": module["updated_at"],
    }
