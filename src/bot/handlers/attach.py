import contextlib
import re
from typing import Any
from urllib.parse import unquote

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message
from psycopg.types.json import Jsonb

from src.bot.context import Context
from src.bot.render import attached_keyboard
from src.catalog.models import module_id

router = Router(name="attach")
router.channel_post.filter(F.text | F.caption)
router.edited_channel_post.filter(F.text | F.caption)


def _module_ref(ctx: Context, content: str) -> str | None:
    if match := re.search(re.escape(ctx.settings.public_url) + r"/v1/modules/([a-z2-7]{12})/source", content):
        return match.group(1)
    if match := re.search(re.escape(ctx.settings.legacy_api_url) + r"/module/([^/\s]+/[^/\s]+)/([^\s?#]+)", content):
        return module_id(match.group(1), unquote(match.group(2)))
    return None


def _foreign(message: Message) -> list[list[dict[str, Any]]]:
    rows = []
    for row in message.reply_markup.inline_keyboard if message.reply_markup else []:
        kept = [
            button.model_dump(mode="json", exclude_none=True)
            for button in row
            if button.text != "Install via FHeta"
            and not (button.callback_data or "").startswith(("install:", "vote:", "cinstall:", "h_", "rl", "rd", "c_"))
        ]
        if kept:
            rows.append(kept)
    return rows


@router.channel_post()
@router.edited_channel_post()
async def attach(message: Message, ctx: Context) -> None:
    content = message.text or message.caption or ""
    tags = {m.lower() for m in re.findall(r"#(fheta|rates)\b", content, re.IGNORECASE)}
    mid = _module_ref(ctx, content)
    if not tags or not mid:
        return
    module = await ctx.catalog.get(mid, include_removed=True)
    if not module:
        return
    attachment = await ctx.db.fetchrow(
        "insert into attachments (chat_id, message_id, module_id, install, votes, links, diff, extra) "
        "values (%s, %s, %s, %s, %s, false, false, %s) on conflict (chat_id, message_id) do update set "
        "module_id = excluded.module_id, install = attachments.install <> excluded.install, "
        "votes = attachments.votes <> excluded.votes, links = false, diff = false, extra = excluded.extra, "
        "at = now() returning *",
        message.chat.id,
        message.message_id,
        module["id"],
        "fheta" in tags,
        "rates" in tags,
        Jsonb(_foreign(message)),
    )
    if not attachment["install"] and not attachment["votes"]:
        await ctx.db.execute(
            "delete from attachments where chat_id = %s and message_id = %s", message.chat.id, message.message_id
        )
    markup = attached_keyboard(ctx, None if module["removed"] else module, attachment)
    text = re.sub(r"#(?:fheta|rates)\b", "", message.html_text, flags=re.IGNORECASE).strip()
    with contextlib.suppress(TelegramBadRequest):
        if message.text:
            await message.edit_text(text, reply_markup=markup, link_preview_options=message.link_preview_options)
        else:
            await message.edit_caption(caption=text, reply_markup=markup)
