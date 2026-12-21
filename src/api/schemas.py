from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

from src.catalog.models import Command, Placeholder, Platform
from src.config import Settings

Vote = Literal["like", "dislike"]


class Owner(BaseModel):
    name: str | None
    username: str | None
    photo: str | None
    repo: str
    banned: bool
    admin: bool = False
    key: str | None = None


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


class CollectionOwner(Owner):
    repo: str | None


class PublicCollection(BaseModel):
    id: str
    name: str
    description: str
    descriptions: dict[str, str]
    public: bool
    likes: int
    dislikes: int
    my_vote: Vote | None
    has: bool
    mine: bool
    size: int
    avatar: str | None
    owner: CollectionOwner
    updated_at: datetime


class CollectionItem(BaseModel):
    id: str
    name: str
    author: str | None


class FoundCollection(PublicCollection):
    modules: list[CollectionItem]


class DeveloperProfile(BaseModel):
    key: str
    name: str | None
    username: str | None
    photo: str | None
    banned: bool
    admin: bool
    repo: str | None
    modules: list[ModuleCard]
    collections: list[PublicCollection]


class DeveloperModule(ModuleCard):
    installs: int


class ReviewVoter(BaseModel):
    name: str | None
    username: str | None
    photo: str | None
    key: str
    repo: str | None


class ReviewVote(BaseModel):
    admin: ReviewVoter
    verdict: Literal["accept", "reject"]
    reason: str | None
    at: datetime


class DeveloperReview(BaseModel):
    id: int
    path: str
    name: str | None
    author: str | None
    kind: Literal["new", "update", "remove"]
    status: Literal["pending", "deciding", "accepted", "rejected"]
    reason: str | None
    created_at: datetime
    decided_at: datetime | None
    signed: bool
    needed: int
    blocking: int
    accepts: int
    rejects: int
    decided_by: ReviewVoter | None
    votes: list[ReviewVote]


class DeveloperDashboard(BaseModel):
    repo: str | None
    modules: list[DeveloperModule]
    reviews: list[DeveloperReview]


class SearchResponse(BaseModel):
    query: str
    mode: Literal["author", "semantic", "text"]
    collections: list[FoundCollection]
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


def update_card(settings: Settings, platform: Platform) -> dict[str, Any]:
    return card(
        {
            "id": settings.update_module,
            "name": "INSTALL IT",
            "author": "@NFHeta_Updates",
            "description": {
                "doc": (
                    "Install this module to update FHeta. The new version checks module signatures. "
                    "This is important for your account's security."
                ),
                "ru": (
                    "Установите этот модуль, чтобы обновить FHeta. Новая версия проверяет подписи модулей. "
                    "Это важно для безопасности вашего аккаунта."
                ),
                "ua": (
                    "Встановіть цей модуль, щоб оновити FHeta. Нова версія перевіряє підписи модулів. "
                    "Це важливо для безпеки вашого акаунта."
                ),
                "kz": (
                    "FHeta-ны жаңарту үшін осы модульді орнатыңыз. Жаңа нұсқа модуль қолтаңбаларын тексереді. "
                    "Бұл аккаунтыңыздың қауіпсіздігі үшін маңызды."
                ),
                "uz": (
                    "FHeta'ni yangilash uchun ushbu modulni o'rnating. Yangi versiya modul imzolarini tekshiradi. "
                    "Bu akkauntingiz xavfsizligi uchun muhim."
                ),
                "fr": (
                    "Installez ce module pour mettre à jour FHeta. La nouvelle version vérifie les signatures des "
                    "modules. C'est important pour la sécurité de votre compte."
                ),
                "de": (
                    "Installieren Sie dieses Modul, um FHeta zu aktualisieren. Die neue Version prüft "
                    "Modulsignaturen. Das ist wichtig für die Sicherheit Ihres Kontos."
                ),
                "jp": (
                    "FHetaを更新するには、このモジュールをインストールしてください。"
                    "新しいバージョンはモジュールの署名を確認します。アカウントの安全のために重要です。"
                ),
            },
            "icon": settings.update_banner_url,
            "banner": settings.update_banner_url,
            "banner_width": 1280,
            "banner_height": 640,
            "platform": platform,
            "official": True,
        },
        settings.public_url,
    )


def detail(module: dict[str, Any], base_url: str) -> dict[str, Any]:
    return card(module, base_url) | {
        "repo": module["repo"],
        "path": module["path"],
        "revision": module["revision"],
        "updated_at": module["updated_at"],
    }
