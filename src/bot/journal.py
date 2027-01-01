import asyncio
import logging
from collections.abc import Callable
from html import escape
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions
from psycopg.types.json import Jsonb

from src.bot.binds import name
from src.bot.context import Context
from src.bot.texts import emoji, t
from src.hosts import file_url, repo_url

log = logging.getLogger(__name__)


def _link(href: str, label: str) -> str:
    return f'<a href="{escape(href, quote=True)}">{label}</a>'


def _render(
    entry: dict[str, Any], actor: dict[str, Any] | None, app: Callable[[str], str], lang: str | None
) -> tuple[str, str | None]:
    d = entry["details"] or {}

    def person(value: dict[str, Any] | None) -> str:
        if not value:
            return "FHeta"
        label = value.get("name") if any(char.isalnum() for char in value.get("name") or "") else None
        label = label or (f"@{value['username']}" if value.get("username") else str(value["id"]))
        return _link(app(f"admin_user_{int(value['id'])}"), name(label))

    who = person(actor or ({"id": entry["actor"]} if entry["actor"] else None))
    user = d.get("user") or d.get("owner")
    whom = person(user) if user else escape(entry["target"] or "-")
    repo = _link(repo_url(d["repo"]), escape(d["repo"])) if d.get("repo") else ""
    of = t("log_of", lang).format(repo=repo) if repo else ""
    module = (
        _link(app(f"module_{d['module']}"), escape(entry["target"] or d["module"]))
        if d.get("module")
        else escape(entry["target"] or "-")
    )
    if entry["action"] == "review_new" and d.get("file"):
        module = _link(d["file"], escape(entry["target"] or "-"))
    collection = (
        _link(app(f"collection_{d['collection']}"), escape(entry["target"] or d["collection"]))
        if d.get("collection")
        else escape(entry["target"] or "-")
    )
    comment = (
        _link(app(f"module_{d['module']}_{d['comment']}"), t("log_comment", lang))
        if d.get("module") and d.get("comment")
        else _link(app(f"collection_{d['collection']}_{d['comment']}"), t("log_comment", lang))
        if d.get("collection") and d.get("comment")
        else t("log_comment", lang)
    )
    fingerprint = f"<code>{escape(str(d.get('fingerprint', '-')))}</code>"
    review = f"admin_review_{d['review']}" if d.get("review") else None
    label = "log_note" if entry["action"] in ("review_signed", "bind_approved") else "log_reason"
    reason = (
        f"\n{emoji(6021773809483258483, '📤')} <b>{t(label, lang)}:</b> <code>{escape(d['reason'])}</code>"
        if d.get("reason") and entry["action"] not in ("review_accepted", "review_rejected")
        else ""
    )
    values = {
        "who": who,
        "whom": whom,
        "repo": repo,
        "of": of,
        "module": module,
        "collection": collection,
        "comment": comment,
        "fingerprint": fingerprint,
        "purge": t("log_purge", lang) if d.get("purge") else "",
        "count": d.get("count", 0),
    }
    lines = {
        "review_new": (6024106569430472546, "📦", review),
        "remove_new": (6021413766669801212, "🗑", review),
        "review_signed": (6019175208240289774, "✅", review),
        "review_voted_reject": (5807692706507399432, "❌", review),
        "review_accepted": (6019175208240289774, "✅", review),
        "review_rejected": (5807692706507399432, "❌", review),
        "remove_accepted": (6021413766669801212, "🗑", review),
        "remove_rejected": (5807692706507399432, "❌", review),
        "review_dropped": (6021413766669801212, "🗑", "admin_log"),
        "module_queued": (6024106569430472546, "📦", review),
        "module_deleted": (6021413766669801212, "🗑", "admin_log"),
        "own_module_deleted": (6021413766669801212, "🗑", "admin_log"),
        "own_repo_unlinked": (5807900819147724161, "🔄", "admin_log"),
        "collection_deleted": (6021413766669801212, "🗑", "admin_log"),
        "comment_deleted": (6021413766669801212, "🗑", "admin_log"),
        "user_banned": (6028583295447472629, "🛑", f"admin_user_{int(user['id'])}" if user else "admin_log"),
        "user_unbanned": (6019175208240289774, "✅", f"admin_user_{int(user['id'])}" if user else "admin_log"),
        "repo_added": (6024106569430472546, "📦", "admin_log"),
        "repo_disabled": (6021413766669801212, "🗑", "admin_log"),
        "repo_unlinked": (5807900819147724161, "🔄", "admin_log"),
        "bind_new": (6019568309417023812, "🔒", "admin_binds"),
        "bind_approved": (6019175208240289774, "✅", "admin_binds"),
        "bind_rejected": (5807692706507399432, "❌", "admin_binds"),
        "key_registered": (6019568309417023812, "🔑", "admin_log"),
        "key_revoked": (6019102674832595118, "⚠️", "admin_log"),
        "revisions_signed": (6019175208240289774, "✅", "admin_log"),
    }
    if entry["action"] in lines:
        icon, fallback, start = lines[entry["action"]]
        message = "log_bind_shared" if d.get("coauthor") else f"log_{entry['action']}"
        text = t(message, lang).format(**values)
    else:
        icon, fallback, start = 6019094432790354513, "ℹ️", "admin_log"
        text = f"{who} {escape(entry['action'])} {escape(entry['target'] or '')}"
    return f"<b>{emoji(icon, fallback)} {text}.</b>{reason}", start


async def drain_journal(ctx: Context, bot: Bot) -> None:
    await _announce_new(ctx)
    rows = await ctx.db.fetch(
        "update admin_log set notified = true where id in (select id from admin_log where not notified "
        "order by id limit 20 for update skip locked) returning *"
    )
    for entry in sorted(rows, key=lambda row: row["id"]):
        actor = await _who(ctx, entry["actor"])
        for admin in ctx.settings.admin_ids:
            lang = (await ctx.users.get(admin) or {}).get("lang")
            text, start = _render(entry, actor, ctx.app_link, lang)
            markup = (
                InlineKeyboardMarkup(
                    inline_keyboard=[
                        [
                            InlineKeyboardButton(
                                text=t("open_app", lang),
                                icon_custom_emoji_id="6024106569430472546",
                                url=ctx.app_link(start),
                            )
                        ]
                    ]
                )
                if start
                else None
            )
            for _ in range(3):
                try:
                    await bot.send_message(
                        admin, text, reply_markup=markup, link_preview_options=LinkPreviewOptions(is_disabled=True)
                    )
                    break
                except TelegramRetryAfter as exc:
                    await asyncio.sleep(exc.retry_after)
                except TelegramAPIError:
                    log.info("journal %s to %s dropped", entry["id"], admin)
                    break
            await asyncio.sleep(ctx.settings.notify_pause)


async def _who(ctx: Context, tg_id: int | None) -> dict[str, Any] | None:
    if tg_id is None:
        return None
    user = await ctx.users.get(tg_id)
    return {"id": tg_id, "name": user["name"] if user else None, "username": user["username"] if user else None}


async def _announce_new(ctx: Context) -> None:
    for item in await ctx.db.fetch(
        "update moderation set posted = true where id in (select id from moderation where status = 'pending' "
        "and not posted order by created_at limit 20 for update skip locked) returning *"
    ):
        details = {"review": item["id"], "repo": item["repo"], "kind": item["kind"]}
        if item["kind"] != "remove":
            url = item.get("url") or ""
            known = url.startswith(f"{repo_url(item['repo'])}/")
            details["file"] = url if known else file_url(item["repo"], "HEAD", item["path"])
        await ctx.db.execute(
            "insert into admin_log (action, target, details) values (%s, %s, %s)",
            "remove_new" if item["kind"] == "remove" else "review_new",
            item["name"] or item["path"],
            Jsonb(details),
        )
    for row in await ctx.bindings.unnotified():
        review = await ctx.bindings.review(row["id"])
        await ctx.bindings.notified(row["id"], [])
        await ctx.db.execute(
            "insert into admin_log (action, target, details) values (%s, %s, %s)",
            "bind_new",
            review["repo"],
            Jsonb(
                {
                    "bind": row["id"],
                    "repo": review["repo"],
                    "user": {k: review["user"][k] for k in ("id", "name", "username")} if review["user"] else None,
                }
            ),
        )
