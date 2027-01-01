import asyncio
import contextlib
from typing import Any, get_args
from zoneinfo import ZoneInfo

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

from src import installs
from src.bot.context import Context
from src.bot.texts import banned_text, pick_lang, t
from src.catalog.models import Platform, platform_name, platforms
from src.users.service import Banned

router = Router(name="user")
router.message.filter(F.chat.type == "private")


async def _profile(ctx: Context, user_id: int, code: str | None) -> tuple[dict[str, Any] | None, str]:
    user = await ctx.users.get(user_id)
    return user, (user or {}).get("lang") or pick_lang(code)


def _silent(user: dict[str, Any] | None) -> str:
    return "timeout" if user and user["connected_at"] else "missing"


def _ban(user: dict[str, Any], lang: str | None) -> str:
    at = user["banned_at"].astimezone(ZoneInfo("Europe/Kyiv")).strftime("%Y-%m-%d %H:%M:%S ")
    return banned_text(user["ban_reason"], at, lang)


@router.message(CommandStart())
async def start(message: Message, command: CommandObject, ctx: Context, bot: Bot) -> None:
    if command.args == "token":
        await token(message, ctx, bot)
        return
    user, lang = await _profile(ctx, message.from_user.id, message.from_user.language_code)
    if user and user["banned"]:
        await message.reply(_ban(user, lang))
        return
    if not user or not user["lang"]:
        await ctx.users.set_lang(message.from_user.id, lang)
    await message.answer_photo(
        ctx.settings.logo_url,
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=t("open_app", lang),
                        icon_custom_emoji_id="6019199238582311098",
                        web_app=WebAppInfo(url=f"{ctx.settings.public_url}/app/"),
                    )
                ],
                [
                    InlineKeyboardButton(
                        text=t("channel", lang),
                        icon_custom_emoji_id="6021726637857446455",
                        url=ctx.settings.updates_channel_url,
                    )
                ],
                [
                    InlineKeyboardButton(
                        text=t("how_to_connect", lang),
                        icon_custom_emoji_id="5807800879553715710",
                        url=ctx.settings.connect_guide_url,
                    )
                ],
            ]
        ),
    )


@router.message(Command("token"))
async def token(message: Message, ctx: Context, bot: Bot) -> None:
    try:
        value = await ctx.users.token(message.from_user.id)
    except Banned:
        user, lang = await _profile(ctx, message.from_user.id, message.from_user.language_code)
        value = _ban(user, lang)
    sent = await message.reply(value)
    await asyncio.sleep(ctx.settings.token_message_ttl)
    with contextlib.suppress(TelegramBadRequest):
        await bot.delete_messages(message.chat.id, [sent.message_id, message.message_id])


@router.callback_query(F.data.startswith("install:"))
async def install(query: CallbackQuery, ctx: Context) -> None:
    user, lang = await _profile(ctx, query.from_user.id, query.from_user.language_code)
    module = await ctx.catalog.get(query.data.split(":", 1)[1])
    if (user and user["banned"]) or not module:
        await query.answer()
        return
    key, deps, platform = _silent(user), "", ""
    bots = await installs.userbots(ctx.db, user["uid"]) if user else []
    current = installs.modern(bots)
    accepting = installs.fits(module, [bot for bot in current if bot["accepts_installs"]])
    if bots:
        if not current:
            key = "outdated"
        elif not installs.fits(module, current):
            only = module["platform"] in ("ataraxia", "ethene", "mcub", "hotaru")
            key = "platform_only" if only else "platform_unfit"
            platform = ", ".join(
                platform_name(kind)
                for kind in (get_args(Platform) if only else sorted({bot["platform"] for bot in current}))
                if not only or module["platform"] in platforms(kind)
            )
        elif not accepting:
            key = "disabled"
        else:
            ids = await installs.queue(ctx.db, user["uid"], [module], "bot", accepting)
            done = await installs.outcome(ctx.db, ids, ctx.settings.bot_install_wait)
            if done:
                key, _, deps = done["detail"].partition(":")
                key = "requirements_deps" if deps else key
    await query.answer(t(key, lang).replace("{deps}", deps).replace("{platform}", platform), show_alert=True)


@router.callback_query(F.data.startswith("cinstall:"))
async def install_collection(query: CallbackQuery, ctx: Context) -> None:
    user, lang = await _profile(ctx, query.from_user.id, query.from_user.language_code)
    if user and user["banned"]:
        await query.answer()
        return
    bots = await installs.userbots(ctx.db, user["uid"]) if user else []
    if not bots:
        await query.answer(t(_silent(user), lang), show_alert=True)
        return
    current = installs.modern(bots)
    if not current:
        await query.answer(t("outdated", lang), show_alert=True)
        return
    accepting = [bot for bot in current if bot["accepts_installs"]]
    if not accepting:
        await query.answer(t("disabled", lang), show_alert=True)
        return
    modules = await ctx.db.fetch(
        "select m.id, m.revision, m.platform from collection_items i join collections c on c.id = i.collection_id "
        "join modules m on m.id = i.module_id where c.id = %s and c.public and not m.removed "
        "and m.platform = any(%s) order by i.position",
        query.data.split(":", 1)[1],
        platforms(*(bot["platform"] for bot in accepting)),
    )
    if not modules:
        await query.answer()
        return
    ids = await installs.queue(ctx.db, user["uid"], modules, "bot", accepting)
    results = await installs.outcomes(ctx.db, ids, ctx.settings.bot_install_wait)
    done = list(results.values()).count("installed")
    if not done and "failed" not in results.values():
        await query.answer(t("timeout", lang), show_alert=True)
        return
    await query.answer(
        f"{'✔' if done == len(results) else '✘'} "
        + t("installed_count", lang).replace("{done}", str(done)).replace("{total}", str(len(results))),
        show_alert=True,
    )


@router.callback_query(F.data.startswith("vote:"))
async def vote(query: CallbackQuery, ctx: Context) -> None:
    user, lang = await _profile(ctx, query.from_user.id, query.from_user.language_code)
    _, mid, choice = query.data.split(":")
    if (user and user["banned"]) or not await ctx.catalog.get(mid):
        await query.answer()
        return
    value = 1 if choice == "like" else -1
    current = await ctx.users.my_vote(mid, query.from_user.id)
    if current == value:
        await ctx.users.unvote(mid, query.from_user.id)
        status = "rating_removed"
    else:
        await ctx.users.vote(mid, query.from_user.id, value)
        status = "rating_changed" if current else "rating_added"
    await query.answer(t(status, lang), show_alert=True)
