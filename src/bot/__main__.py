import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.enums import ParseMode
from aiogram.types import TelegramObject, User

from src.bot import loops
from src.bot.context import Context
from src.bot.handlers import admin, attach, bind, user
from src.catalog.service import Catalog
from src.config import get_settings
from src.db import connect
from src.security import Keyring, Vault
from src.social import Social
from src.users.bindings import Bindings
from src.users.service import Users


async def seen(
    handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]], event: TelegramObject, data: dict[str, Any]
) -> Any:
    user: User | None = data.get("event_from_user")
    if user and not user.is_bot:
        ctx: Context = data["ctx"]
        name = " ".join(filter(None, (user.first_name, user.last_name))) or None
        await ctx.users.seen(user.id, name, user.username, ctx.settings.profiles_fresh)
    return await handler(event, data)


async def run() -> None:
    settings = get_settings()
    db = await connect(settings, "fheta-bot")
    bot = Bot(
        settings.bot_token.get_secret_value(),
        session=AiohttpSession(api=TelegramAPIServer.from_base(settings.telegram_api_url)),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    me = await bot.get_me()
    vault = Vault(settings.data_key.get_secret_value())
    users = Users(db, Keyring(settings.token_pepper.get_secret_value()), vault)
    ctx = Context(
        settings=settings,
        db=db,
        catalog=Catalog(db),
        users=users,
        vault=vault,
        bindings=Bindings(db, users, settings),
        social=Social(db, settings),
        username=me.username,
    )
    dispatcher = Dispatcher(ctx=ctx)
    dispatcher.update.outer_middleware(seen)
    dispatcher.include_routers(admin.router, attach.router, bind.router, user.router)
    tasks = loops.start(ctx, bot)
    try:
        await dispatcher.start_polling(bot, allowed_updates=dispatcher.resolve_used_update_types())
    finally:
        for task in tasks:
            task.cancel()
        await bot.session.close()
        await db.close()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    asyncio.run(run())


if __name__ == "__main__":
    main()
