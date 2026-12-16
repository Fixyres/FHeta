from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery

from src.bot.binds import settle
from src.bot.context import Context

router = Router(name="bind")
router.callback_query.filter(F.data.startswith("bind:"))


@router.callback_query()
async def decide(query: CallbackQuery, ctx: Context, bot: Bot) -> None:
    _, bind_id, verdict = (query.data.split(":") + ["", ""])[:3]
    if not ctx.is_admin(query.from_user.id) or not bind_id.isdigit() or verdict not in ("approve", "reject"):
        await query.answer()
        return
    decided = await ctx.bindings.decide(int(bind_id), verdict == "approve", query.from_user.id)
    await settle(ctx, bot, int(bind_id))
    await query.answer("✅" if decided else "Уже решено")
