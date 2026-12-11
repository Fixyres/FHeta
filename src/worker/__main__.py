import asyncio
import contextlib
import logging

from src.config import get_settings
from src.db import connect
from src.search.voyage import Voyage
from src.security import Vault
from src.users.profiles import Profiles
from src.worker.banners import Banners
from src.worker.crawler import Crawler
from src.worker.handles import Handles
from src.worker.indexer import Hinter, Indexer

log = logging.getLogger("fheta.worker")


async def run() -> None:
    settings = get_settings()
    db = await connect(settings, "fheta-worker")
    vault = Vault(settings.data_key.get_secret_value())
    crawler = Crawler(db, vault, settings)
    voyage = Voyage(settings)
    hinter = Hinter(settings)
    indexer = Indexer(db, voyage, hinter, settings)
    banners = Banners(db, crawler.http, settings)
    handles = Handles(db, settings)
    profiles = Profiles(db, vault, settings)
    try:
        while True:
            for name, job in (("crawl", crawler.run_once), ("index", indexer.run_once)):
                try:
                    await job()
                except Exception:
                    log.exception("%s failed", name)
            for _ in range(settings.crawl_interval // settings.worker_tick):
                for name, job in (
                    ("banners", banners.run_once),
                    ("handles", handles.run_once),
                    ("profiles", profiles.run_once),
                ):
                    try:
                        await job()
                    except Exception:
                        log.exception("%s failed", name)
                if await db.execute("delete from meta where key = 'crawl_now'"):
                    break
                await asyncio.sleep(settings.worker_tick)
    finally:
        for closer in (crawler.close, handles.close, profiles.close, voyage.close, hinter.close, db.close):
            with contextlib.suppress(Exception):
                await closer()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    asyncio.run(run())


if __name__ == "__main__":
    main()
