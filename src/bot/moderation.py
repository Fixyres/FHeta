import asyncio
import difflib
from html import escape
from typing import Any
from urllib.parse import quote

from aiogram import Bot
from aiogram.types import BufferedInputFile, InlineKeyboardButton, InlineKeyboardMarkup

from src.bot.context import Context
from src.bot.texts import emoji
from src.catalog.models import module_id
from src.catalog.service import InvalidModule


def _keyboard(item_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Принять",
                    icon_custom_emoji_id="6019175208240289774",
                    style="success",
                    callback_data=f"moderate:{item_id}:accept",
                ),
                InlineKeyboardButton(
                    text="Отклонить",
                    icon_custom_emoji_id="5807692706507399432",
                    style="danger",
                    callback_data=f"moderate:{item_id}:reject",
                ),
            ]
        ]
    )


def _source(ctx: Context, item: dict[str, Any]) -> str:
    if item["source"] is None:
        return ""
    return ctx.vault.open(item["source"], f"mod:{item['repo']}/{item['path']}:{item['sha256']}")


async def link(ctx: Context, item: dict[str, Any]) -> str:
    if item.get("url"):
        return item["url"]
    branch = await ctx.db.fetchval("select branch from repos where name = %s", item["repo"])
    return f"{ctx.settings.github_url}/{item['repo']}/blob/{branch or 'HEAD'}/{quote(item['path'])}"


async def post_pending(ctx: Context, bot: Bot) -> None:
    queue = await ctx.db.fetch(
        "select * from moderation where status = 'pending' and not posted order by created_at limit 20"
    )
    for item in queue:
        text = escape(await link(ctx, item))
        if item["kind"] == "remove":
            text = f"{emoji(6021413766669801212, '🗑')} {text}"
        current = None
        if item["kind"] != "remove":
            current = await ctx.catalog.source(module_id(item["repo"], item["path"]))
        candidate = _source(ctx, item) if current else None
        if current and candidate and candidate != current["source"]:
            name = item["path"].rsplit("/", 1)[-1]
            diff = difflib.unified_diff(
                current["source"].splitlines(keepends=True),
                candidate.splitlines(keepends=True),
                "before/" + name,
                "after/" + name,
            )
            sent = await bot.send_document(
                ctx.settings.admin_chat_id,
                BufferedInputFile("".join(diff).encode(), name + ".diff"),
                caption=text,
                reply_markup=_keyboard(item["id"]),
            )
        else:
            sent = await bot.send_message(ctx.settings.admin_chat_id, text, reply_markup=_keyboard(item["id"]))
        await ctx.db.execute(
            "update moderation set posted = true, admin_message_id = %s where id = %s", sent.message_id, item["id"]
        )
        await asyncio.sleep(ctx.settings.moderation_pause)


async def decide(ctx: Context, item_id: str, accept: bool, admin_id: int) -> tuple[dict[str, Any], bool] | None:
    if not item_id.isdigit():
        return None
    item = await ctx.db.fetchrow(
        "update moderation set status = 'deciding' where id = %s and status = 'pending' returning *", int(item_id)
    )
    if not item:
        return None
    status = "rejected"
    if accept:
        try:
            if item["kind"] == "remove":
                await ctx.catalog.remove(module_id(item["repo"], item["path"]))
            else:
                await ctx.catalog.apply_revision(
                    item["repo"], item["path"], _source(ctx, item), official=item["official"]
                )
            status = "accepted"
        except InvalidModule:
            status = "rejected"
    await ctx.db.execute(
        "update moderation set status = %s, decided_by = %s, decided_at = now(), source = null where id = %s",
        status,
        admin_id,
        item["id"],
    )
    if status == "rejected" and item["kind"] != "remove":
        await ctx.db.execute("insert into rejected (sha256) values (%s) on conflict do nothing", item["sha256"])
    if item["kind"] != "remove":
        await ctx.db.execute(
            "insert into notifications (uid, kind, review_id) select uid, %s, %s from repo_binds "
            "where lower(repo) = lower(%s) and status = 'approved'",
            f"module_{status}",
            item["id"],
            item["repo"],
        )
    return item, status == "accepted"
