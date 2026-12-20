from typing import Any
from urllib.parse import quote

from src.bot.context import Context


async def link(ctx: Context, item: dict[str, Any]) -> str:
    if item.get("url"):
        return item["url"]
    branch = await ctx.db.fetchval("select branch from repos where name = %s", item["repo"])
    return f"{ctx.settings.github_url}/{item['repo']}/blob/{branch or 'HEAD'}/{quote(item['path'])}"
