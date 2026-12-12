import asyncio
import logging
from html import escape
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import LinkPreviewOptions

from src.bot.context import Context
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
    link = ctx.app_link(f"{target}_{row['comment_id']}")
    return t("comment_reply", lang).replace("{link}", escape(link)).replace("{user}", _profile(ctx, actor))


async def _review(ctx: Context, row: dict[str, Any], lang: str | None) -> str | None:
    review = await ctx.db.fetchrow("select repo, path, name from moderation where id = %s", row["review_id"])
    if not review:
        return None
    mid = module_id(review["repo"], review["path"])
    link = ctx.app_link(f"module_{mid}" if await ctx.catalog.get(mid) else "tab_cabinet")
    name = escape(review["name"] or review["path"].rsplit("/", 1)[-1])
    return t(row["kind"], lang).replace("{name}", f'<a href="{escape(link)}">{name}</a>')


async def drain_notifications(ctx: Context, bot: Bot) -> None:
    queue = await ctx.db.fetch(
        "select * from notifications where attempts < %s order by created_at limit 50", ctx.settings.post_attempts
    )
    for row in queue:
        user = await ctx.users.by_uid(row["uid"])
        render = _reply if row["kind"] == "comment_reply" else _review
        text = await render(ctx, row, user["lang"]) if user else None
        try:
            if text:
                await bot.send_message(
                    user["tg_id"],
                    f"<b>{emoji(5258503720928288433, 'ℹ️')} {text}</b>",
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
