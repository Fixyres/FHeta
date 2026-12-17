import re
from html import escape
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

import aiohttp
from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from src.bot.context import Context
from src.bot.moderation import decide, link
from src.bot.texts import emoji
from src.catalog.models import module_id
from src.catalog.service import InvalidModule

router = Router(name="admin")


def _in_admin_chat(message: Message, ctx: Context) -> bool:
    return message.chat.id == ctx.settings.admin_chat_id


router.message.filter(_in_admin_chat)
router.callback_query.filter(F.data.startswith("moderate:"))


def _user_link(user: Any) -> str:
    return f'<a href="tg://user?id={user.id}">{escape(user.first_name or "user")}</a>'


def _repo(value: str) -> str | None:
    match = re.fullmatch(r"(?:https://github\.com/)?([A-Za-z0-9-]+/[A-Za-z0-9._-]+?)(?:\.git)?/?", value.strip())
    return match.group(1) if match else None


def _blob(value: str) -> tuple[str, str, str] | None:
    match = re.fullmatch(r"https://github\.com/([A-Za-z0-9-]+/[A-Za-z0-9._-]+)/blob/([^/]+)/(.+)", value.strip())
    return (match.group(1), match.group(2), unquote(match.group(3))) if match else None


def _module_ref(value: str) -> str | None:
    value = value.strip()
    if blob := _blob(value):
        return module_id(blob[0], blob[2])
    match = re.search(r"(?:/v1/modules/|startapp=module_|^)([a-z2-7]{12})(?:/|$|&)", value)
    return match.group(1) if match else None


def _app_module(value: str, username: str) -> str | None:
    value = value.strip()
    try:
        link = urlsplit(value if "://" in value else f"https://{value}")
    except ValueError:
        return None
    params = parse_qs(link.query)
    if link.scheme == "tg" and link.hostname == "resolve":
        bot = params.get("domain", [""])[0]
    elif link.scheme in ("http", "https") and link.hostname in ("t.me", "telegram.me"):
        bot = link.path.strip("/").split("/")[0]
    else:
        return None
    if bot.casefold() != username.casefold():
        return None
    match = re.fullmatch(r"(?:module|diff)_([a-z2-7]{12})(?:_\d+)?", params.get("startapp", [""])[0])
    return match.group(1) if match else None


def _ids(value: str) -> list[int]:
    return [int(part) for part in re.split(r"[\s,]+", value.strip()) if part.isdigit()]


@router.callback_query()
async def moderation(query: CallbackQuery, ctx: Context) -> None:
    if query.message.chat.id != ctx.settings.admin_chat_id:
        await query.answer()
        return
    _, item_id, verdict = query.data.split(":")
    decided = await decide(ctx, item_id, verdict == "accept", query.from_user.id)
    if not decided:
        await query.answer("Не хочу. Ну нетттт. Ну не надо.")
        return
    item, accepted = decided
    await _close(ctx, query.message, item, accepted, query.from_user)
    await query.answer()


async def _close(ctx: Context, message: Message, item: dict[str, Any], accepted: bool, admin: Any) -> None:
    mark = emoji(6019175208240289774, "✅") if accepted else emoji(5807692706507399432, "❌")
    text = f"{mark} <code>{escape(await link(ctx, item))}</code> {_user_link(admin)}"
    if message.document:
        await message.edit_caption(caption=text, reply_markup=None)
    else:
        await message.edit_text(text, reply_markup=None)


@router.message(Command("help"))
async def help_(message: Message) -> None:
    await message.reply(
        f"<b>{emoji(6019175208240289774, '✅')} Все команды:\n<code>/help</code> - все команды.\n"
        "<code>/add</code> (github link) - добавить модуль.\n"
        "<code>/delete</code> (ссылка на модуль в апке) - удалить модуль.\n"
        "<code>/dc</code> (ссылка на коллекцию в апке) - удалить коллекцию.\n"
        "<code>/addrepo</code> (owner/name) - добавить репозиторий.\n"
        "<code>/delrepo</code> (owner/name) - удалить репозиторий.\n"
        "<code>/unlink</code> (owner/name) - отвязать репо.\n"
        "<code>/repos</code> - получить список репозиториев.\n"
        "<code>/rates</code> (ссылка на модуль в апке) - показать ID пользователей, оценивших модуль.\n"
        "<code>/ban</code> (id) [-del] (причина с новой строки) - забанить, оценки и всё остальное остаются. "
        "С <code>-del</code> ещё удаляет все его коллекции, модули, реакции, комменты и ответы, уведы и профиль "
        "в FHeta, без постов в канал.\n"
        "<code>/unban</code> (id) - разбанить.</b>"
    )


@router.message(Command("add"))
async def add(message: Message, command: CommandObject, ctx: Context) -> None:
    blob = _blob(command.args or "")
    if not blob:
        await message.reply(emoji(5807692706507399432, "❌"))
        return
    repo, branch, path = blob
    async with (
        aiohttp.ClientSession() as session,
        session.get(f"{ctx.settings.github_raw_url}/{repo}/{branch}/{path}") as response,
    ):
        source = await response.text() if response.status == 200 else None
    if source is None:
        await message.reply(emoji(5807692706507399432, "❌"))
        return
    official = bool(await ctx.db.fetchval("select official from repos where name = %s", repo))
    try:
        await ctx.catalog.apply_revision(repo, path, source, official=official)
    except InvalidModule:
        await message.reply(emoji(5807692706507399432, "❌"))
        return
    await message.reply(emoji(6019175208240289774, "✅"))


@router.message(Command("delete"))
async def delete(message: Message, command: CommandObject, ctx: Context) -> None:
    mid = _module_ref(command.args or "")
    await message.reply(
        emoji(6019175208240289774, "✅") if mid and await ctx.catalog.remove(mid) else emoji(5807692706507399432, "❌")
    )


@router.message(Command("dc"))
async def delete_collection(message: Message, command: CommandObject, ctx: Context) -> None:
    match = re.search(r"(?:startapp=collection_|/collections/|^)([a-z2-7]{10})(?:/|$|&)", (command.args or "").strip())
    await message.reply(
        emoji(6019175208240289774, "✅")
        if match and await ctx.social.delete_collection(match.group(1))
        else emoji(5807692706507399432, "❌")
    )


@router.message(Command("addrepo"))
async def add_repo(message: Message, command: CommandObject, ctx: Context) -> None:
    repo = _repo(command.args or "")
    if not repo:
        await message.reply(emoji(5807692706507399432, "❌"))
        return
    async with (
        aiohttp.ClientSession() as session,
        session.get(
            f"{ctx.settings.github_api_url}/repos/{repo}",
            headers={"Authorization": f"Bearer {ctx.settings.github_token.get_secret_value()}"},
        ) as response,
    ):
        status = response.status
    if status == 404:
        await message.reply(f"{emoji(5807692706507399432, '❌')} <code>{escape(repo)}</code> (404 not found)")
        return
    added = await ctx.db.execute(
        "insert into repos (name) values (%s) on conflict (name) do update set enabled = true where not repos.enabled",
        repo,
    )
    await message.reply(
        emoji(6019175208240289774, "✅") if status == 200 and added else emoji(5807692706507399432, "❌")
    )


@router.message(Command("delrepo"))
async def del_repo(message: Message, command: CommandObject, ctx: Context) -> None:
    repo = _repo(command.args or "")
    done = repo and await ctx.db.execute("update repos set enabled = false where name = %s and enabled", repo)
    await message.reply(emoji(6019175208240289774, "✅") if done else emoji(5807692706507399432, "❌"))


@router.message(Command("unlink"))
async def unlink(message: Message, command: CommandObject, ctx: Context) -> None:
    repo = _repo(command.args or "")
    done = repo and await ctx.bindings.unlink(repo)
    await message.reply(emoji(6019175208240289774, "✅") if done else emoji(5807692706507399432, "❌"))


@router.message(Command("repos"))
async def repos(message: Message, ctx: Context) -> None:
    names = [r["name"] for r in await ctx.db.fetch("select name from repos where enabled order by name")]
    await message.reply_document(BufferedInputFile("\n".join(names).encode(), "repos.txt"))


@router.message(Command("rates"))
async def rates(message: Message, command: CommandObject, ctx: Context) -> None:
    mid = _app_module(command.args or "", ctx.username)
    if not mid:
        await message.reply("<code>/rates</code> (ссылка на модуль в апке)")
        return
    if not await ctx.catalog.get(mid, include_removed=True):
        await message.reply(emoji(5807692706507399432, "❌"))
        return
    voters = await ctx.users.voters(mid)
    likes = "<b>,</b> ".join(f"<code>{uid}</code>" for uid in voters[1])
    dislikes = "<b>,</b> ".join(f"<code>{uid}</code>" for uid in voters[-1])
    likes = f"{emoji(6023940002008799618, '👍')} {likes}" if likes else emoji(5807692706507399432, "❌")
    dislikes = f"{emoji(6021852682262682598, '👎')} {dislikes}" if dislikes else emoji(5807692706507399432, "❌")
    await message.reply(f"{likes}\n\n{dislikes}")


@router.message(Command("ban"))
async def ban(message: Message, command: CommandObject, ctx: Context) -> None:
    if not ctx.is_admin(message.from_user.id):
        return
    head, _, reason = (command.args or "").partition("\n")
    ids = _ids(head)
    if not ids:
        await message.reply(emoji(5807692706507399432, "❌"))
        return
    reason = reason.strip()
    purge = "-del" in head.split()
    banned = [uid for uid in ids if await ctx.users.ban(uid, reason or None, purge=purge)]
    await message.reply(
        f"{emoji(6019175208240289774, '✅')} <code>{len(banned)}</code>\n"
        f"{emoji(5807692706507399432, '❌')} <code>{len(ids) - len(banned)}</code>\n"
        f"{emoji(6021773809483258483, '📤')} <code>{escape(reason or '-')}</code>"
    )


@router.message(Command("unban"))
async def unban(message: Message, command: CommandObject, ctx: Context) -> None:
    if not ctx.is_admin(message.from_user.id):
        return
    ids = _ids(command.args or "")
    if not ids:
        await message.reply(emoji(5807692706507399432, "❌"))
        return
    unbanned = [uid for uid in ids if await ctx.users.unban(uid)]
    await message.reply(
        f"{emoji(6019175208240289774, '✅')} <code>{len(unbanned)}</code>\n"
        f"{emoji(5807692706507399432, '❌')} <code>{len(ids) - len(unbanned)}</code>"
    )


@router.message(Command("stats"))
async def stats(message: Message, ctx: Context) -> None:
    row = await ctx.db.fetchrow(
        "select (select count(*) from modules where not removed) modules, "
        "(select count(*) from users where token_hash is not null) users, "
        "(select count(*) from moderation where status = 'pending') pending"
    )
    await message.reply(
        f"{emoji(6024106569430472546, '📦')} <code>{row['modules']}</code>\n"
        f"{emoji(6024039683904772353, '👤')} <code>{row['users']}</code>\n"
        f"{emoji(5807879906951960923, '⌛️')} <code>{row['pending']}</code>"
    )
