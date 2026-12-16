import asyncio
import contextlib
from html import escape
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions, Message

from src.bot.context import Context
from src.bot.texts import emoji, t


def _name(value: str | None) -> str:
    controls = "\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
    clean = (value or "").translate(dict.fromkeys(map(ord, controls)))
    return escape(" ".join(clean.split()) or "user")


def _who(person: dict[str, Any]) -> str:
    text = f'<a href="tg://user?id={person["id"]}">{_name(person["name"])}</a>'
    if person.get("username"):
        text += f" @{escape(person['username'])}"
    return text + f" · ID <code>{person['id']}</code>"


def _text(review: dict[str, Any]) -> str:
    user, target = review["user"], review["target"]
    owner = target["owner"]
    lines = [
        f"{emoji(6021452855167164269, '⛓️')} <b>Привязка репозитория</b>",
        f"{emoji(6024039683904772353, '👤')} <b>Пользователь</b> · {_who(user)}"
        + (f" {emoji(6028583295447472629, '🛑')} <b>забанен</b>" if user["banned"] else ""),
        f"{emoji(6024106569430472546, '📦')} <b>Репозиторий</b> · "
        f'<a href="{escape(target["url"])}">{escape(target["repo"])}</a>',
        (
            f"{emoji(6019175208240289774, '✅')} В краулере"
            if target["known"]
            else f"{emoji(5807692706507399432, '❌')} Нет в краулере"
        )
        + f" · Модулей в FHeta <code>{target['module_count']}</code>",
        f"{emoji(6028342760099026706, '⚪️')} Ни за кем не закреплён"
        if not owner
        else f"{emoji(6019568309417023812, '🔒')} Закреплён за ним"
        if owner["id"] == user["id"]
        else f"{emoji(6019102674832595118, '⚠️')} <b>Уже принадлежит</b> {_who(owner)}",
    ]
    if review["binding"] and review["binding"]["id"] != review["id"]:
        lines.append(
            f"{emoji(5807900819147724161, '🔄')} Сейчас привязан <code>{escape(review['binding']['repo'])}</code>"
        )
    if target["rivals"]:
        lines.append(
            f"{emoji(6021690418398239007, '👥')} Других заявок на этот репозиторий: "
            f"<code>{len(target['rivals'])}</code>"
        )
    judge = review["decided_by"]
    by = f' <a href="tg://user?id={judge["id"]}">{_name(judge["name"] or str(judge["id"]))}</a>' if judge else ""
    outcome = {
        "approved": f"{emoji(6019175208240289774, '✅')} <b>Одобрено</b>{by}",
        "rejected": f"{emoji(5807692706507399432, '❌')} <b>Отклонено</b>{by}",
        "cancelled": f"{emoji(5807651380332076999, '🚫')} <b>Отменено пользователем</b>",
        "replaced": f"{emoji(5807492110059838726, '🔄')} <b>Одобрено</b>{by}"
        "<b>, потом заменено другим репозиторием</b>",
        "revoked": f"{emoji(5807492110059838726, '🔄')} <b>Одобрено</b>{by}"
        "<b>, потом передано другому пользователю</b>",
    }.get(review["status"])
    if outcome:
        lines += ["", outcome]
    if review["reason"]:
        lines.append(f"{emoji(6021773809483258483, '📤')} <code>{escape(review['reason'])}</code>")
    return "\n".join(lines)


def _keyboard(bind_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Одобрить",
                    icon_custom_emoji_id="6019175208240289774",
                    style="success",
                    callback_data=f"bind:{bind_id}:approve",
                ),
                InlineKeyboardButton(
                    text="Отклонить",
                    icon_custom_emoji_id="5807692706507399432",
                    style="danger",
                    callback_data=f"bind:{bind_id}:reject",
                ),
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
        mark = emoji(6019175208240289774, "✅") if row["status"] == "approved" else emoji(5807692706507399432, "❌")
        text = mark + " " + t(f"bind_{row['status']}", user["lang"]).replace("{repo}", repo)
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
