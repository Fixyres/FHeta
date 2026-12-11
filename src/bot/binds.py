import asyncio
import contextlib
from html import escape
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions, Message

from src.bot.context import Context
from src.bot.texts import t


def _who(person: dict[str, Any]) -> str:
    text = f'<a href="tg://user?id={person["id"]}">{escape(person["name"] or "user")}</a>'
    if person.get("username"):
        text += f" @{escape(person['username'])}"
    return text + f" <code>{person['id']}</code>"


def _text(review: dict[str, Any]) -> str:
    user, target = review["user"], review["target"]
    owner = target["owner"]
    lines = [
        "🔗 <b>Привязка репозитория</b>",
        f"👤 {_who(user)}" + (" ⛔ <b>забанен</b>" if user["banned"] else ""),
        f'📦 <a href="{target["url"]}">{escape(target["repo"])}</a>',
        f"🕷 {'✅ в краулере' if target['known'] else '❌ нет в краулере'}, "
        f"модулей: <code>{target['module_count']}</code>",
        "🆓 Ни за кем не закреплён"
        if not owner
        else "🔒 Закреплён за ним"
        if owner["id"] == user["id"]
        else f"⚠️ <b>Уже принадлежит</b> {_who(owner)}",
    ]
    if review["binding"] and review["binding"]["id"] != review["id"]:
        lines.append(f"🔁 Сейчас привязан <code>{escape(review['binding']['repo'])}</code>")
    if target["rivals"]:
        lines.append(f"👥 Других заявок на этот репозиторий: <code>{len(target['rivals'])}</code>")
    judge = review["decided_by"]
    by = f' <a href="tg://user?id={judge["id"]}">{escape(judge["name"] or str(judge["id"]))}</a>' if judge else ""
    outcome = {
        "approved": f"✅ <b>Одобрено</b>{by}",
        "rejected": f"❌ <b>Отклонено</b>{by}",
        "cancelled": "🚫 <b>Отменено пользователем</b>",
        "replaced": f"♻️ <b>Одобрено</b>{by}<b>, потом заменено другим репозиторием</b>",
        "revoked": f"↩️ <b>Одобрено</b>{by}<b>, потом передано другому пользователю</b>",
    }.get(review["status"])
    if outcome:
        lines += ["", outcome]
    if review["reason"]:
        lines.append(f"📤 <code>{escape(review['reason'])}</code>")
    return "\n".join(lines)


def _keyboard(bind_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅", callback_data=f"bind:{bind_id}:approve"),
                InlineKeyboardButton(text="❌", callback_data=f"bind:{bind_id}:reject"),
            ]
        ]
    )


async def _send(bot: Bot, chat_id: int, text: str, markup: InlineKeyboardMarkup | None) -> Message | None:
    for _ in range(3):
        try:
            return await bot.send_message(
                chat_id, text, reply_markup=markup, link_preview_options=LinkPreviewOptions(is_disabled=True)
            )
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after)
        except TelegramAPIError:
            return None
    return None


async def _close(ctx: Context, bot: Bot, row: dict[str, Any]) -> None:
    review = await ctx.bindings.review(row["id"])
    for chat_id, message_id in row["admin_messages"]:
        with contextlib.suppress(TelegramAPIError):
            await bot.edit_message_text(
                _text(review),
                chat_id=chat_id,
                message_id=message_id,
                reply_markup=None,
                link_preview_options=LinkPreviewOptions(is_disabled=True),
            )


async def settle(ctx: Context, bot: Bot, bind_id: int | None = None) -> None:
    for row in await ctx.bindings.claim(bind_id):
        await _close(ctx, bot, row)
        if row["status"] not in ("approved", "rejected"):
            continue
        user = await ctx.users.by_uid(row["uid"])
        repo = f'<a href="{ctx.settings.github_url}/{escape(row["repo"])}">{escape(row["repo"])}</a>'
        text = t(f"bind_{row['status']}", user["lang"]).replace("{repo}", repo)
        if row["reason"]:
            text += "\n" + t("bind_reason", user["lang"]).replace("{reason}", escape(row["reason"]))
        text = f"<b>{text}</b>"
        await _send(bot, user["tg_id"], text, None)


async def post_binds(ctx: Context, bot: Bot) -> None:
    for row in await ctx.bindings.unnotified():
        review = await ctx.bindings.review(row["id"])
        sent = await _send(bot, ctx.settings.admin_chat_id, _text(review), _keyboard(row["id"]))
        messages = [[sent.chat.id, sent.message_id]] if sent else []
        saved = await ctx.bindings.notified(row["id"], messages)
        if saved["settled"]:
            await _close(ctx, bot, saved)
    await settle(ctx, bot)
