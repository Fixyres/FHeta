import re
from html import escape
from typing import Any

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions

from src.bot.context import Context
from src.bot.texts import emoji
from src.catalog.models import platform_name


def _pick(texts: dict[str, str] | str | None) -> str:
    if not texts:
        return ""
    if isinstance(texts, str):
        return texts
    return texts.get("en") or texts.get("default") or next(iter(texts.values()), "")


def _visible(text: str) -> int:
    return len(re.sub(r"<[^>]+>", "", text))


def _section(text: str, title: str, lines: list[str], more: str) -> str:
    kept: list[str] = []
    for index, line in enumerate(lines):
        if (
            _visible(text + f"\n\n<b>{title}</b>\n<blockquote expandable>" + "\n".join([*kept, line]) + "</blockquote>")
            > 3700
        ):
            kept.append(f"<i>...and {len(lines) - index} more {more}.</i>")
            break
        kept.append(line)
    if not kept:
        return text
    return text + f"\n\n<b>{title}</b>\n<blockquote expandable>" + "\n".join(kept) + "</blockquote>"


def post_text(ctx: Context, module: dict[str, Any], kind: str, previous_version: str | None = None) -> str:
    links = {
        "heroku": ctx.settings.heroku_url,
        "ataraxia": ctx.settings.ataraxia_url,
        "ethene": ctx.settings.ataraxia_url,
        "hikka": ctx.settings.hikka_url,
        "mcub": ctx.settings.mcub_url,
        "hotaru": ctx.settings.hotaru_url,
    }
    platform = f'<a href="{links[module["platform"]]}">{platform_name(module["platform"])}</a>'
    name = escape(module.get("name") or "???")
    author = escape(module.get("author") or "???")
    version = escape(module.get("version") or "")
    if kind == "removed":
        return (
            f"<b>{emoji(6021413766669801212, '🗑')} {platform} module</b> <code>{name}</code> "
            f"<b>by</b> <code>{author}</code> <b>deleted!</b>"
        )
    if kind == "added":
        text = f"<b>{emoji(6021425109678429764, '🆕')} Added {platform} module</b> <code>{name}</code> "
        text += f"(<code>v{version}</code>) " if version else ""
        text += f"<b>by</b> <code>{author}</code><b>!</b>"
    else:
        old = escape(previous_version or "")
        text = f"<b>{emoji(5805302205019856781, '🆙')} {platform} module</b> <code>{name}</code> "
        if old and version and old != version:
            text += f"(<code>v{old} -> v{version}</code>) "
        elif version:
            text += f"(<code>v{version}</code>) "
        text += f"<b>by</b> <code>{author}</code> <b>updated!</b>"
    if description := escape(_pick(module.get("description")).strip()):
        text += f"\n\n<b>{emoji(6024110353296660793, '📝')} Description:</b>"
        text += f"\n<blockquote expandable>{description}</blockquote>"
    userbot = "ataraxia" if module["platform"] == "ethene" else module["platform"]
    inline = "@your_heroku_userbot" if userbot == "heroku" else f"@your_{userbot}_bot"
    commands: dict[str | None, list[str]] = {None: [], "guest": [], "bot": []}
    for command in module.get("commands") or []:
        cmd = escape(command.get("name") or "")
        desc = escape(_pick(command.get("description")).split("\n")[0])
        kind = command.get("kind")
        line = f"{inline} {cmd}" if command.get("inline") else f"/{cmd}" if kind == "bot" else f".{cmd}"
        commands[kind].append(f"<code>{line}</code> {desc}")
    for kind, title in ((None, "Commands"), ("guest", "Guest commands"), ("bot", "Bot commands")):
        text = _section(text, f"{emoji(6021582331251268218, '⚙️')} {title}:", commands[kind], "commands")
    placeholders = []
    for placeholder in module.get("placeholders") or []:
        line = f"<code>{{{escape(placeholder.get('name') or '')}}}</code>"
        if desc := escape(_pick(placeholder.get("description"))):
            line += f" {desc}"
        placeholders.append(line)
    return _section(text, f"{emoji(6026092845775985022, '🗒')} Placeholders:", placeholders, "placeholders")


def collection_text(post: dict[str, Any], description: str, modules: list[dict[str, Any]]) -> str:
    name, owner = escape(post["name"]), escape(post["owner"])
    if post["pending"] == "removed":
        return (
            f"<b>{emoji(6021413766669801212, '🗑')} Collection</b> <code>{name}</code> "
            f"<b>by</b> <code>{owner}</code> <b>deleted!</b>"
        )
    if post["pending"] == "added":
        text = f"<b>{emoji(6021425109678429764, '🆕')} Added collection</b> <code>{name}</code> "
        text += f"<b>by</b> <code>{owner}</code><b>!</b>"
    else:
        text = f"<b>{emoji(5805302205019856781, '🆙')} Collection</b> <code>{name}</code> "
        text += f"<b>by</b> <code>{owner}</code> <b>updated!</b>"
    if description := escape(description.strip()):
        text += f"\n\n<b>{emoji(6024110353296660793, '📝')} Description:</b>"
        text += f"\n<blockquote expandable>{description}</blockquote>"
    lines = [
        f"<code>{escape(m['name'] or '???')}</code> <b>by</b> <code>{escape(m['author'] or '???')}</code>"
        for m in modules
    ]
    return _section(text, f"{emoji(6026092845775985022, '🗒')} Modules:", lines, "modules")


def collection_keyboard(ctx: Context, cid: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Install via FHeta", callback_data=f"cinstall:{cid}")],
            [InlineKeyboardButton(text="Open in app", url=ctx.app_link(f"collection_{cid}"))],
        ]
    )


def preview(banner: str | None) -> LinkPreviewOptions:
    if not banner:
        return LinkPreviewOptions(is_disabled=True)
    return LinkPreviewOptions(url=banner, prefer_large_media=True, show_above_text=True)


def module_keyboard(
    ctx: Context, module: dict[str, Any], *, install: bool, votes: bool, links: bool = False, diff: bool = False
) -> InlineKeyboardMarkup | None:
    mid = module["id"]
    rows: list[list[InlineKeyboardButton]] = []
    if install:
        rows.append([InlineKeyboardButton(text="Install via FHeta", callback_data=f"install:{mid}")])
    if links:
        rows.append(
            [InlineKeyboardButton(text="Open in app", url=ctx.app_link(f"{'diff' if diff else 'module'}_{mid}"))]
        )
    if votes:
        rows.append(
            [
                InlineKeyboardButton(text=f"↑ {module.get('likes', 0)}", callback_data=f"vote:{mid}:like"),
                InlineKeyboardButton(text=f"↓ {module.get('dislikes', 0)}", callback_data=f"vote:{mid}:dislike"),
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows) if rows else None


def attached_keyboard(
    ctx: Context, module: dict[str, Any] | None, attachment: dict[str, Any]
) -> InlineKeyboardMarkup | None:
    own = (
        module_keyboard(
            ctx,
            module,
            install=attachment["install"],
            votes=attachment["votes"],
            links=attachment["links"],
            diff=attachment["diff"],
        )
        if module
        else None
    )
    rows = [
        *(own.inline_keyboard if own else []),
        *([InlineKeyboardButton(**b) for b in row] for row in attachment["extra"]),
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows) if rows else None
