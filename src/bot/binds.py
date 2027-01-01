import asyncio
from html import escape

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.types import LinkPreviewOptions

from src.bot.context import Context
from src.bot.texts import emoji, t
from src.hosts import repo_url


def name(value: str | None) -> str:
    controls = "\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
    clean = (value or "").translate(dict.fromkeys(map(ord, controls)))
    return escape(" ".join(clean.split()) or "user")


async def _send(bot: Bot, chat_id: int, text: str) -> None:
    for _ in range(3):
        try:
            await bot.send_message(chat_id, text, link_preview_options=LinkPreviewOptions(is_disabled=True))
            return
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after)
        except TelegramAPIError:
            return


async def settle(ctx: Context, bot: Bot) -> None:
    for row in await ctx.bindings.claim():
        status = row["status"]
        if status not in ("approved", "shared", "rejected", "revoked"):
            continue
        user = await ctx.users.by_uid(row["uid"])
        repo = f'<a href="{escape(repo_url(row["repo"]))}">{escape(row["repo"])}</a>'
        message = t("bind_" + status, user["lang"]).replace("{repo}", repo)
        if status in ("approved", "shared"):
            text = f"<b>{emoji(6019175208240289774, '✅')} {message}</b>"
        elif status == "rejected":
            text = f"<b>{emoji(5807692706507399432, '❌')} {message}</b>"
        else:
            text = f"<b>{emoji(5807492110059838726, '🔄')} {message}</b>"
        reason = await ctx.bindings.reason(row["id"]) if status in ("approved", "shared", "rejected") else None
        if reason:
            label = t("log_note" if status in ("approved", "shared") else "log_reason", user["lang"])
            text += f"\n{emoji(6021773809483258483, '📤')} <b>{label}:</b> <code>{escape(reason)}</code>"
        await _send(bot, user["tg_id"], text)
