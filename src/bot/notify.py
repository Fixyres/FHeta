import asyncio
import logging
from html import escape
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import LinkPreviewOptions

from src.bot.context import Context
from src.bot.moderation import link
from src.bot.texts import emoji, t
from src.catalog.models import module_id

log = logging.getLogger(__name__)


def _profile(ctx: Context, person: dict[str, Any]) -> str:
    username = person["username"]
    url = f"{ctx.settings.telegram_url}/{username}" if username else f"tg://user?id={person['tg_id']}"
    name = person["name"] or (f"@{username}" if username else "user")
    return f'<a href="{escape(url)}">{escape(name)}</a>'


async def _reply(ctx: Context, row: dict[str, Any], lang: str | None) -> str | None:
    comment = await ctx.db.fetchrow(
        "select module_id, collection_id from comments where id = %s and not deleted", row["comment_id"]
    )
    actor = await ctx.users.by_uid(row["actor"]) if row["actor"] else None
    if not comment or not actor:
        return None
    target = f"module_{comment['module_id']}" if comment["module_id"] else f"collection_{comment['collection_id']}"
    href = ctx.app_link(f"{target}_{row['comment_id']}")
    return t("comment_reply", lang).replace("{link}", escape(href)).replace("{user}", _profile(ctx, actor))


async def _named(ctx: Context, row: dict[str, Any], item: dict[str, Any], lang: str | None) -> str:
    mid = module_id(item["repo"], item["path"])
    known = item.get("url") or await ctx.db.fetchval(
        "select exists (select 1 from repos where name = %s and branch is not null)", item["repo"]
    )
    href = (
        await link(ctx, item)
        if known
        else ctx.app_link(f"module_{mid}" if await ctx.catalog.get(mid) else "tab_cabinet")
    )
    name = escape(item["name"] or item["path"].rsplit("/", 1)[-1])
    return t(row["kind"], lang).replace("{name}", f'<a href="{escape(href)}">{name}</a>')


async def _review(ctx: Context, row: dict[str, Any], lang: str | None) -> str | None:
    review = await ctx.db.fetchrow("select repo, path, name, url from moderation where id = %s", row["review_id"])
    return await _named(ctx, row, review, lang) if review else None


async def _deleted(ctx: Context, row: dict[str, Any], lang: str | None) -> str | None:
    module = await ctx.catalog.get(row["module_id"], include_removed=True)
    return await _named(ctx, row, module, lang) if module else None


async def _erased(ctx: Context, row: dict[str, Any], lang: str | None) -> str | None:
    details = row["details"]
    name = escape(details["name"] or "-")
    key = row["kind"]
    if target := details.get("target"):
        name = f'<a href="{escape(ctx.app_link(target))}">{name}</a>'
        key = f"{target.partition('_')[0]}_{key}"
    return t(key, lang).replace("{name}", name)


async def drain_notifications(ctx: Context, bot: Bot) -> None:
    queue = await ctx.db.fetch(
        "select * from notifications where attempts < %s order by created_at limit 50", ctx.settings.post_attempts
    )
    for row in queue:
        user = await ctx.users.by_uid(row["uid"])
        render = {
            "comment_reply": _reply,
            "module_deleted": _deleted,
            "comment_deleted": _erased,
            "collection_deleted": _erased,
        }.get(row["kind"], _review)
        text = await render(ctx, row, user["lang"]) if user else None
        gone = row["kind"].endswith("_deleted")
        mark = emoji(6021413766669801212, "🗑") if gone else emoji(6019094432790354513, "ℹ️")
        body = row["details"].get("body")
        quote = f"\n<blockquote expandable><code>{escape(body)}</code></blockquote>" if body else ""
        try:
            if text:
                await bot.send_message(
                    user["tg_id"],
                    f"<b>{mark} {text}</b>{quote}",
                    link_preview_options=LinkPreviewOptions(is_disabled=True),
                )
        except TelegramRetryAfter:
            raise
        except (TelegramForbiddenError, TelegramBadRequest):
            log.info("notification %s dropped", row["id"])
        except TelegramAPIError:
            log.exception("notification %s failed", row["id"])
            await ctx.db.execute("update notifications set attempts = attempts + 1 where id = %s", row["id"])
            continue
        await ctx.db.execute("delete from notifications where id = %s", row["id"])
        if text:
            await asyncio.sleep(ctx.settings.notify_pause)
