from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery, Message

from src.bot.binds import settle
from src.bot.context import Context
from src.bot.texts import emoji

router = Router(name="bind")


def _from_admin(message: Message, ctx: Context) -> bool:
    return (
        message.chat.id == ctx.settings.admin_chat_id
        and message.from_user is not None
        and ctx.is_admin(message.from_user.id)
    )


router.callback_query.filter(F.data.startswith("bind:"))
router.message.filter(F.reply_to_message, F.text, ~F.text.startswith("/"), _from_admin)


@router.callback_query()
async def decide(query: CallbackQuery, ctx: Context, bot: Bot) -> None:
    _, bind_id, verdict = (query.data.split(":") + ["", ""])[:3]
    if not ctx.is_admin(query.from_user.id) or not bind_id.isdigit() or verdict not in ("approve", "reject"):
        await query.answer()
        return
    decided = await ctx.bindings.decide(int(bind_id), verdict == "approve", query.from_user.id, None)
    await settle(ctx, bot, int(bind_id))
    await query.answer("✅" if decided else "Уже решено")


@router.message()
async def reason(message: Message, ctx: Context, bot: Bot) -> None:
    bind_id = await ctx.bindings.by_message(message.chat.id, message.reply_to_message.message_id)
    if bind_id is None:
        return
    decided = await ctx.bindings.decide(bind_id, False, message.from_user.id, message.text.strip()[:500])
    await settle(ctx, bot, bind_id)
    await message.reply(emoji(6019175208240289774, "✅") if decided else "Уже решено")
