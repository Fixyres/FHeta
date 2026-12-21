import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramRetryAfter

from src.bot.binds import settle
from src.bot.context import Context
from src.bot.journal import drain_journal
from src.bot.notify import drain_notifications
from src.bot.render import (
    attached_keyboard,
    collection_keyboard,
    collection_text,
    module_keyboard,
    post_text,
    preview,
)
from src.catalog.parser import parse_module
from src.social import avatar_url

log = logging.getLogger(__name__)


async def _every(seconds: float, name: str, job: Callable[[], Awaitable[None]]) -> None:
    while True:
        try:
            await job()
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after)
        except Exception:
            log.exception("%s failed", name)
        await asyncio.sleep(seconds)


async def _announce(ctx: Context, bot: Bot, event: dict[str, Any]) -> None:
    module = await ctx.catalog.get(event["module_id"], include_removed=True)
    if not module or module["repo"].lower() == ctx.settings.self_repo.lower():
        return
    removed = event["kind"] == "removed"
    diff = event["kind"] == "updated" and not module["removed"] and bool(event["previous"])
    if not diff:
        for attachment in await ctx.db.fetch(
            "select * from attachments where module_id = %s and not links", module["id"]
        ):
            with contextlib.suppress(TelegramBadRequest):
                await bot.edit_message_reply_markup(
                    chat_id=attachment["chat_id"],
                    message_id=attachment["message_id"],
                    reply_markup=attached_keyboard(ctx, None if removed else module, attachment),
                )
            await asyncio.sleep(ctx.settings.edit_pause)
    previous_version = None
    if diff:
        previous = await ctx.catalog.source(module["id"], event["previous"])
        diff = previous is not None
        parsed = parse_module(previous["source"]) if previous else None
        previous_version = parsed.version if parsed else None
    sent = await bot.send_message(
        ctx.settings.updates_channel,
        post_text(ctx, module, event["kind"], previous_version),
        link_preview_options={"is_disabled": True} if removed else preview(module["banner_width"] and module["banner"]),
        reply_markup=None if removed else module_keyboard(ctx, module, install=True, votes=True, links=True, diff=diff),
    )
    if not removed:
        await ctx.db.execute(
            "insert into attachments (chat_id, message_id, module_id, install, votes, links, diff) "
            "values (%s, %s, %s, true, true, true, %s) on conflict (chat_id, message_id) do update set "
            "module_id = excluded.module_id, install = true, votes = true, links = true, "
            "diff = excluded.diff, at = now()",
            sent.chat.id,
            sent.message_id,
            module["id"],
            diff,
        )
    await asyncio.sleep(ctx.settings.post_pause)


async def drain_events(ctx: Context, bot: Bot) -> None:
    queue = await ctx.db.fetch(
        "select e.* from events e left join modules m on m.id = e.module_id where not e.done and e.attempts < %s "
        "and (m.banner is null or m.banner_checked_at is not null) order by e.created_at limit 50",
        ctx.settings.post_attempts,
    )
    for event in queue:
        try:
            await _announce(ctx, bot, event)
        except TelegramRetryAfter:
            raise
        except TelegramAPIError:
            log.exception("event %s failed", event["id"])
            await ctx.db.execute("update events set attempts = attempts + 1 where id = %s", event["id"])
            continue
        await ctx.db.execute("update events set done = true, done_at = now() where id = %s", event["id"])


async def _post_collection(ctx: Context, bot: Bot, post: dict[str, Any]) -> bool:
    cid = post["collection_id"]
    if post["pending"] == "removed":
        await bot.send_message(
            ctx.settings.updates_channel, collection_text(post, "", []), link_preview_options={"is_disabled": True}
        )
        return True
    found = await ctx.db.fetchrow(
        "select description, avatar_mime, avatar_etag from collection_view where id = %s and public", cid
    )
    modules = await ctx.db.fetch(
        "select m.name, m.author from collection_items i join modules m on m.id = i.module_id "
        "where i.collection_id = %s and not m.removed order by i.position",
        cid,
    )
    if not found or not modules:
        return False
    await bot.send_message(
        ctx.settings.updates_channel,
        collection_text(post, found["description"], modules),
        link_preview_options=preview(
            avatar_url(ctx.settings.public_url, cid, found["avatar_mime"], found["avatar_etag"])
        ),
        reply_markup=collection_keyboard(ctx, cid),
    )
    return True


async def drain_collections(ctx: Context, bot: Bot) -> None:
    queue = await ctx.db.fetch(
        "select * from collection_posts where pending is not null and attempts < %s order by queued_at limit 20",
        ctx.settings.post_attempts,
    )
    for post in queue:
        try:
            sent = await _post_collection(ctx, bot, post)
        except TelegramRetryAfter:
            raise
        except TelegramAPIError:
            log.exception("collection post %s failed", post["collection_id"])
            await ctx.db.execute(
                "update collection_posts set attempts = attempts + 1 where collection_id = %s", post["collection_id"]
            )
            continue
        if post["pending"] == "removed":
            await ctx.db.execute(
                "delete from collection_posts where collection_id = %s and queued_at = %s",
                post["collection_id"],
                post["queued_at"],
            )
        else:
            await ctx.db.execute(
                "update collection_posts set pending = null, announced = announced or %s "
                "where collection_id = %s and queued_at = %s",
                sent,
                post["collection_id"],
                post["queued_at"],
            )
        if sent:
            await asyncio.sleep(ctx.settings.post_pause)


async def refresh_counters(ctx: Context, bot: Bot) -> None:
    dirty = await ctx.db.fetch("delete from dirty_votes returning module_id")
    for mid in (row["module_id"] for row in dirty):
        module = await ctx.catalog.get(mid)
        if not module:
            continue
        for attachment in await ctx.db.fetch("select * from attachments where module_id = %s and votes", mid):
            markup = attached_keyboard(ctx, module, attachment)
            try:
                await bot.edit_message_reply_markup(
                    chat_id=attachment["chat_id"], message_id=attachment["message_id"], reply_markup=markup
                )
            except TelegramBadRequest as exc:
                if "not modified" not in str(exc):
                    await ctx.db.execute(
                        "delete from attachments where chat_id = %s and message_id = %s",
                        attachment["chat_id"],
                        attachment["message_id"],
                    )
            await asyncio.sleep(ctx.settings.edit_pause)


def start(ctx: Context, bot: Bot) -> list[asyncio.Task]:
    settings = ctx.settings
    return [
        asyncio.create_task(_every(settings.events_interval, "events", lambda: drain_events(ctx, bot))),
        asyncio.create_task(_every(settings.collections_interval, "collections", lambda: drain_collections(ctx, bot))),
        asyncio.create_task(_every(settings.counters_interval, "counters", lambda: refresh_counters(ctx, bot))),
        asyncio.create_task(_every(settings.admin_log_interval, "journal", lambda: drain_journal(ctx, bot))),
        asyncio.create_task(_every(settings.binds_interval, "binds", lambda: settle(ctx, bot))),
        asyncio.create_task(
            _every(settings.notifications_interval, "notifications", lambda: drain_notifications(ctx, bot))
        ),
    ]
