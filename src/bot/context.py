from dataclasses import dataclass

from src.catalog.service import Catalog
from src.config import Settings
from src.db import Database
from src.security import Vault
from src.social import Social
from src.users.bindings import Bindings
from src.users.service import Users


@dataclass(slots=True)
class Context:
    settings: Settings
    db: Database
    catalog: Catalog
    users: Users
    vault: Vault
    bindings: Bindings
    social: Social
    username: str

    def app_link(self, start: str) -> str:
        return f"{self.settings.telegram_url}/{self.username}?startapp={start}"

    def is_admin(self, user_id: int) -> bool:
        return user_id in self.settings.admin_ids
