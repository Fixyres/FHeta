from typing import Any

from src.bot.context import Context
from src.hosts import file_url


async def link(ctx: Context, item: dict[str, Any]) -> str:
    if item.get("url"):
        return item["url"]
    branch = await ctx.db.fetchval("select branch from repos where name = %s", item["repo"])
    return file_url(item["repo"], branch or "HEAD", item["path"])
