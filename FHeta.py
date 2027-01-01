HOTARU = {
    "id": "fheta",
    "name": "FHeta",
    "version": "9.5.3",
    "developer": "@NFModules",
    "banner": "https://raw.githubusercontent.com/Fixyres/FModules/refs/heads/main/assets/FHeta/fheta.png",
    "commands": ["fheta"],
    "inline_commands": ["fheta"],
    "capabilities": ["net", "state", "mt", "modules"],
    "rise": "rise_fheta",
    "watchers": ["sent"],
    "tasks": {"inbox": {"interval": 1, "autostart": True}},
    "config_schema": {
        "install_via_fheta": {"type": "bool", "default": True, "description": "Enable Install via FHeta?"},
        "theme": {
            "type": "choice",
            "default": "default",
            "options": ["default", "winter", "summer", "spring", "autumn"],
            "description": "Theme for emojis.",
        },
    },
    "lexicon": {
        "en": {
            "description": "Module for searching modules and collections! Watch all FHeta news in @NFHeta_Updates!",
            "commands": {"fheta": {"description": "(query) - search modules and collections."}},
            "inline_commands": {
                "fheta": {"title": "FHeta", "description": "(query) - search modules and collections."}
            },
            "config_fields": {
                "install_via_fheta": "Enable Install via FHeta?",
                "theme": "Theme for emojis.",
            },
        },
        "ru": {
            "description": "Модуль для поиска модулей и коллекций! Следите за всеми новостями FHeta в @NFHeta_Updates!",
            "commands": {"fheta": {"description": "(запрос) - поиск модулей и коллекций."}},
            "inline_commands": {"fheta": {"title": "FHeta", "description": "(запрос) - поиск модулей и коллекций."}},
            "config_fields": {
                "install_via_fheta": "Включить Install via FHeta?",
                "theme": "Тема для эмодзи.",
            },
        },
        "uk": {
            "description": "Модуль для пошуку модулів і колекцій! Слідкуйте за всіма новинами FHeta в @NFHeta_Updates!",
            "commands": {"fheta": {"description": "(запит) - пошук модулів і колекцій."}},
            "inline_commands": {"fheta": {"title": "FHeta", "description": "(запит) - пошук модулів і колекцій."}},
            "config_fields": {
                "install_via_fheta": "Увімкнути Install via FHeta?",
                "theme": "Тема для емодзі.",
            },
        },
        "kz": {
            "description": "Модульдер мен жинақтарды іздеу модулі! FHeta барлық жаңалықтарын @NFHeta_Updates арнасында қадағалаңыз!",
            "commands": {"fheta": {"description": "(сұрау) - модульдер мен жинақтарды іздеу."}},
            "inline_commands": {
                "fheta": {"title": "FHeta", "description": "(сұрау) - модульдер мен жинақтарды іздеу."}
            },
            "config_fields": {
                "install_via_fheta": "Install via FHeta қосу керек пе?",
                "theme": "Эмодзилер үшін тақырып.",
            },
        },
        "ja": {
            "description": "モジュールとコレクション検索用モジュール！@NFHeta_UpdatesでFHetaのすべてのニュースをフォローしてください！",
            "commands": {"fheta": {"description": "(クエリ) - モジュールとコレクションを検索します。"}},
            "inline_commands": {
                "fheta": {"title": "FHeta", "description": "(クエリ) - モジュールとコレクションを検索します。"}
            },
            "config_fields": {
                "install_via_fheta": "Install via FHetaを有効にしますか？",
                "theme": "絵文字のテーマ。",
            },
        },
    },
}

__version__ = (9, 5, 3)

# meta developer: @NFModules
# meta version: 9.5.3
# meta description: en: Module for searching modules and collections! Watch all FHeta news in @NFHeta_Updates! | ru: Модуль для поиска модулей и коллекций! Следите за всеми новостями FHeta в @NFHeta_Updates! | uk: Модуль для пошуку модулів і колекцій! Слідкуйте за всіма новинами FHeta в @NFHeta_Updates!
# meta pic: https://raw.githubusercontent.com/Fixyres/FModules/refs/heads/main/assets/FHeta/logo.png
# meta banner: https://raw.githubusercontent.com/Fixyres/FModules/refs/heads/main/assets/FHeta/logo.png
# scope: hikka_min 1.6.3
# requires: cryptography

# ©️ Fixyres, 2024-2030
# 🌐 https://github.com/Fixyres/FModules
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
# 🔑 http://www.apache.org/licenses/LICENSE-2.0

import asyncio
import base64
import contextlib
import hashlib
import html
import importlib
import inspect
import json
import logging
import re
import secrets
import shutil
import sys
import tempfile
import threading
import time
import types
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import unquote

try:
    from .. import loader, utils
except ImportError:

    class loader:
        Module = object

        @staticmethod
        def tds(cls: Any) -> Any:
            return cls

        @staticmethod
        def command(**docs: str) -> Any:
            def keep(method: Any) -> Any:
                method.docs = docs
                return method

            return keep

        inline_handler = command

    class utils:
        @staticmethod
        def escape_html(text: Any) -> str:
            return html.escape(str(text))

        @staticmethod
        def get_args_raw(message: Any) -> str:
            return importlib.import_module("ataraxia.api").utils.get_args_raw(message)

        @staticmethod
        async def answer(message: Any, text: str) -> Any:
            return await importlib.import_module("ataraxia.api").utils.answer(message, text)

        @staticmethod
        async def dnd(client: Any, peer: str, archive: bool) -> Any:
            return await importlib.import_module("ataraxia.api").utils.dnd(client, peer, archive)


class FHetaAPI:
    def __init__(self, main: "FHeta") -> None:
        self.main = main
        self.session: Any = None

    async def connect(self) -> Any:
        if self.session is None or self.session.closed:
            self.session = importlib.import_module("aiohttp").ClientSession()
        return self.session

    def headers(self) -> dict[str, str]:
        return {
            "X-FHeta": ".".join(map(str, __version__)),
            "X-Userbot": self.main.userbot,
            **({"Authorization": f"Bearer {self.main.token}"} if self.main.token else {}),
        }

    async def send(
        self, method: str, path: str, timeout: float = 10, retry: bool = True, raw: bool = False, **kwargs: Any
    ) -> tuple[int, Any]:
        aiohttp = importlib.import_module("aiohttp")
        session = await self.connect()
        try:
            async with session.request(
                method,
                f"https://api.fixyres.com/v1/{path}",
                headers=self.headers(),
                timeout=aiohttp.ClientTimeout(total=timeout),
                **kwargs,
            ) as response:
                if response.status == 401 and retry and await self.main.refresh_token():
                    return await self.send(method, path, timeout, False, raw, **kwargs)
                if response.status == 204:
                    return 204, {}
                if raw:
                    return response.status, await response.read()
                return response.status, await response.json(content_type=None)
        except (TimeoutError, aiohttp.ClientError, ValueError):
            return 0, None

    async def call(self, method: str, path: str, timeout: float = 10, retry: bool = True, **kwargs: Any) -> Any:
        status, body = await self.send(method, path, timeout, retry, **kwargs)
        return body if 0 < status < 300 else None


class FHetaSign:
    def curve(self) -> Any:
        return importlib.import_module("cryptography.hazmat.primitives.asymmetric.ed25519")

    def create(self) -> bytes:
        return secrets.token_bytes(32)

    def public(self, seed: bytes) -> bytes:
        raw = importlib.import_module("cryptography.hazmat.primitives.serialization")
        key = self.curve().Ed25519PrivateKey.from_private_bytes(seed).public_key()
        return key.public_bytes(raw.Encoding.Raw, raw.PublicFormat.Raw)

    def sign(self, seed: bytes, message: bytes) -> bytes:
        return self.curve().Ed25519PrivateKey.from_private_bytes(seed).sign(message)

    def verify(self, public: bytes, message: bytes, signature: bytes) -> bool:
        try:
            self.curve().Ed25519PublicKey.from_public_bytes(public).verify(signature, message)
        except Exception:
            return False
        return True

    def encode(self, raw: bytes) -> str:
        return base64.urlsafe_b64encode(raw).decode().rstrip("=")

    def decode(self, value: str) -> bytes:
        return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


class FHetaUI:
    def __init__(self, main: "FHeta") -> None:
        self.main = main

    def emoji(self, key: str) -> str:
        return self.main.THEMES[self.main.config["theme"]][key]

    def text(self, value: Any) -> str:
        if isinstance(value, dict):
            return value.get(self.main.strings["lang"]) or value.get("doc") or next(iter(value.values()), "")
        return value or ""

    def format(self, data: dict[str, Any]) -> str:
        if data.get("kind") == "collection":
            return self.collection(data)
        name = utils.escape_html(data.get("name") or "")
        author = utils.escape_html(data.get("author") or "???")
        text = f"{self.emoji('module')} <code>{name}</code> <b>{self.main.strings['author']}</b> <code>{author}</code>"
        if data.get("version"):
            text += f" (<code>v{utils.escape_html(data['version'])}</code>)"
        description = self.text(data.get("description"))
        if description:
            text += f"\n\n{self.emoji('description')} <b>{self.main.strings['description']}:</b>\n<blockquote expandable>{utils.escape_html(description)}</blockquote>"
        for kind in (None, "guest", "bot"):
            commands = [item for item in data.get("commands") or [] if item.get("kind") == kind]
            text += self.render(commands, kind or "cmd", 3700 - len(re.sub(r"<[^>]+>", "", text)))
        text += self.render(data.get("placeholders") or [], "ph", 3700 - len(re.sub(r"<[^>]+>", "", text)))
        return text

    def collection(self, data: dict[str, Any]) -> str:
        owner = data.get("owner") or {}
        who = f"@{owner['username']}" if owner.get("username") else owner.get("name") or "???"
        text = (
            f"{self.emoji('modules_list')} <b>{self.main.strings['collection']}</b> "
            f"<code>{utils.escape_html(data.get('name') or '')}</code> "
            f"<b>{self.main.strings['author']}</b> <code>{utils.escape_html(who)}</code>"
        )
        if data.get("description"):
            text += f"\n\n{self.emoji('description')} <b>{self.main.strings['description']}:</b>\n<blockquote expandable>{utils.escape_html(data['description'])}</blockquote>"
        lines = [
            f"<code>{utils.escape_html(item.get('name') or '')}</code> <b>{self.main.strings['author']}</b> <code>{utils.escape_html(item.get('author') or '???')}</code>"
            for item in data.get("modules", [])[:40]
        ]
        return (
            text
            + f"\n\n{self.emoji('module')} <b>{self.main.strings['modules']}:</b>\n<blockquote expandable>{chr(10).join(lines)}</blockquote>"
        )

    def render(self, items: list[dict[str, Any]], kind: str, limit: int) -> str:
        if not items:
            return ""
        lines = []
        more = "moreplaceholders" if kind == "ph" else "morecommands"
        for index, item in enumerate(items):
            description = self.text(item.get("description"))
            description = utils.escape_html(description).split("\n")[0] if description else ""
            name = utils.escape_html(item.get("name") or "")
            if item.get("inline"):
                bot = self.main.inline.bot_username
                shown = f"@{bot} {name}" if bot else name
            elif kind == "ph":
                shown = f"{{{name}}}"
            elif kind == "bot":
                shown = f"/{name}"
            else:
                shown = f"{self.main.get_prefix()}{name}"
            row = f"<code>{shown}</code> {description}".strip()
            extra = f"<i>{self.main.strings[more].format(remaining=len(items) - index)}</i>"
            if len(re.sub(r"<[^>]+>", "", "\n".join(lines + [row, extra]))) > limit and index > 0:
                lines.append(extra)
                break
            lines.append(row)
        title = {"cmd": "commands", "ph": "placeholders"}.get(kind, f"{kind}commands")
        return f"\n\n{self.emoji('placeholder' if kind == 'ph' else 'command')} <b>{self.main.strings[title]}:</b>\n<blockquote expandable>{chr(10).join(lines)}</blockquote>"

    def buttons(self, index: int, modules: list[dict[str, Any]], query: str) -> list[list[dict[str, Any]]]:
        data = modules[index]
        buttons = [
            [
                {"text": self.main.strings["query"], "copy": query},
                {
                    "text": self.main.strings["install"],
                    "callback": self.main.install,
                    "args": (index, modules, query),
                },
                {
                    "text": self.main.strings["app"],
                    "url": f"https://t.me/FHeta_app?startapp={data.get('kind', 'module')}_{data['id']}",
                },
            ],
            [
                {
                    "text": f"↑ {data.get('likes', 0)}",
                    "callback": self.main.rate,
                    "args": ("like", index, modules, query),
                },
                {
                    "text": f"↓ {data.get('dislikes', 0)}",
                    "callback": self.main.rate,
                    "args": ("dislike", index, modules, query),
                },
            ],
        ]
        if len(modules) > 1:
            buttons[-1].insert(
                1,
                {
                    "text": self.main.strings["counter"].format(idx=index + 1, total=len(modules)),
                    "callback": self.main.show,
                    "args": (index, modules, query),
                },
            )
            navigation = []
            if index > 0:
                navigation.append({"text": "←", "callback": self.main.navigate, "args": (index - 1, modules, query)})
            if index < len(modules) - 1:
                navigation.append({"text": "→", "callback": self.main.navigate, "args": (index + 1, modules, query)})
            buttons.append(navigation)
        return buttons

    def title(self, index: int, data: dict[str, Any]) -> str:
        if data.get("kind") == "collection":
            owner = data.get("owner") or {}
            who = f"@{owner['username']}" if owner.get("username") else owner.get("name") or "???"
            return f"{index + 1}. {self.main.strings['collection']} {data.get('name')} by {who}"
        return f"{index + 1}. {data.get('name')} by {data.get('author') or '???'}"

    def pagination(
        self, modules: list[dict[str, Any]], query: str, page: int, current: int
    ) -> list[list[dict[str, Any]]]:
        buttons = [
            [
                {
                    "text": self.title(index, modules[index]),
                    "callback": self.main.navigate,
                    "args": (index, modules, query),
                }
            ]
            for index in range(page * 8, min(page * 8 + 8, len(modules)))
        ]
        navigation = []
        if page > 0:
            navigation.append({"text": "←", "callback": self.main.page, "args": (page - 1, modules, query, current)})
        if page < (len(modules) + 7) // 8 - 1:
            navigation.append({"text": "→", "callback": self.main.page, "args": (page + 1, modules, query, current)})
        if navigation:
            buttons.append(navigation)
        buttons.append([{"text": "✘", "callback": self.main.navigate, "args": (current, modules, query)}])
        return buttons


@loader.tds
class FHeta(loader.Module):
    """Module for searching modules and collections! Watch all FHeta news in @NFHeta_Updates!"""

    strings = {
        "name": "FHeta",
        "lang": "en",
        "author": "by",
        "description": "Description",
        "commands": "Commands",
        "guestcommands": "Guest commands",
        "botcommands": "Bot commands",
        "placeholders": "Placeholders",
        "morecommands": "...and {remaining} more commands.",
        "moreplaceholders": "...and {remaining} more placeholders.",
        "list": "All found:",
        "search": "Searching for {query}...",
        "noquery": "You didn't enter a search query, example: {prefix}fheta your query",
        "notfound": "Nothing found for query {query}.",
        "toolong": "Your query is too big, please try reducing it to 168 characters.",
        "added": "✔ Rating submitted!",
        "changed": "✔ Rating has been changed!",
        "deleted": "✔ Rating deleted!",
        "prompt": "Enter a query to search.",
        "hint": "Name, command, description, author.",
        "retry": "Try another query.",
        "query": "Query",
        "install": "Install",
        "counter": "{idx}/{total}",
        "app": "Open",
        "collection": "Collection",
        "modules": "Modules",
        "installedall": "{done} of {total} modules successfully installed!",
        "success": "✔ Module successfully installed!",
        "error": "✘ Error, perhaps the module is broken!",
        "overwrite": "✘ Error, module tried to overwrite built-in module!",
        "dependency": "✘ Dependencies installation error!",
        "unsigned": "✘ Module signature not confirmed, update FHeta and try again!",
        "doctheme": "Theme for emojis.",
        "channel": "This is the channel with all updates in FHeta!",
        "install_via_fheta": "Enable Install via FHeta?",
        "sign_accept": "Sign",
        "sign_reject": "Reject",
        "sign_reason": "Why you reject it",
        "sign_note": "Comment, can be empty",
        "sign_signed": "You signed {name}.",
        "sign_rejected": "You rejected {name}.",
        "sign_yours": "Comment",
        "sign_cause": "Reason",
        "sign_mismatch": "Hash does not match the server, do not sign and tell the other admins",
        "sign_failed": "Signature not accepted ({error})",
        "sign_decided": "The review is already closed",
        "sign_twice": "You already voted on it.",
        "sign_empty": "You cannot reject without a reason",
        "sign_conflict": "The server has another signing key of yours. Reset it in the FHeta app in Admin, Team and FHeta will make a new one",
    }

    strings_ru = {
        "_cls_doc": "Модуль для поиска модулей и коллекций! Следите за всеми новостями FHeta в @NFHeta_Updates!",
        "lang": "ru",
        "author": "от",
        "description": "Описание",
        "commands": "Команды",
        "guestcommands": "Гостевые команды",
        "botcommands": "Команды бота",
        "placeholders": "Плейсхолдеры",
        "morecommands": "...и еще {remaining} команд.",
        "moreplaceholders": "...и еще {remaining} плейсхолдеров.",
        "list": "Всё найденное:",
        "search": "Поиск по запросу {query}...",
        "noquery": "Вы не ввели запрос для поиска, пример: {prefix}fheta ваш запрос",
        "notfound": "Ничего не найдено по запросу {query}.",
        "toolong": "Ваш запрос слишком большой, пожалуйста, сократите его до 168 символов.",
        "added": "✔ Оценка добавлена!",
        "changed": "✔ Оценка изменена!",
        "deleted": "✔ Оценка удалена!",
        "prompt": "Введите запрос для поиска.",
        "hint": "Название, команда, описание, автор.",
        "retry": "Попробуйте другой запрос.",
        "query": "Запрос",
        "install": "Установить",
        "counter": "{idx}/{total}",
        "app": "Открыть",
        "collection": "Коллекция",
        "modules": "Модули",
        "installedall": "{done} из {total} модулей успешно установлены!",
        "success": "✔ Модуль успешно установлен!",
        "error": "✘ Ошибка, возможно, модуль сломан!",
        "overwrite": "✘ Ошибка, модуль пытался перезаписать встроенный модуль!",
        "dependency": "✘ Ошибка установки зависимостей!",
        "unsigned": "✘ Подпись модуля не подтверждена, обновите FHeta и попробуйте ещё раз!",
        "doctheme": "Тема для эмодзи.",
        "channel": "Это канал со всеми обновлениями в FHeta!",
        "install_via_fheta": "Включить Install via FHeta?",
        "sign_accept": "Подписать",
        "sign_reject": "Отклонить",
        "sign_reason": "Почему отклоняешь",
        "sign_note": "Комментарий, можно пусто",
        "sign_signed": "Ты подписал {name}.",
        "sign_rejected": "Ты отклонил {name}.",
        "sign_yours": "Комментарий",
        "sign_cause": "Причина",
        "sign_mismatch": "Хеш не совпал с сервером, не подписывай и напиши остальным админам",
        "sign_failed": "Подпись не принята ({error})",
        "sign_decided": "Проверка уже закрыта",
        "sign_twice": "Ты уже голосовал.",
        "sign_empty": "Без причины отклонить нельзя",
        "sign_conflict": "На сервере у тебя другой ключ подписи. Сбрось его в апке FHeta в Админке, Команда, и FHeta создаст новый",
    }

    strings_ua = {
        "_cls_doc": "Модуль для пошуку модулів і колекцій! Слідкуйте за всіма новинами FHeta в @NFHeta_Updates!",
        "lang": "ua",
        "author": "від",
        "description": "Опис",
        "commands": "Команды",
        "guestcommands": "Гостьові команди",
        "botcommands": "Команди бота",
        "placeholders": "Плейсхолдери",
        "morecommands": "...і ще {remaining} команд.",
        "moreplaceholders": "...і ще {remaining} плейсхолдерів.",
        "list": "Все знайдене:",
        "search": "Пошук за запитом {query}...",
        "noquery": "Ви не ввели запит для пошуку, приклад: {prefix}fheta ваш запит",
        "notfound": "Нічого не знайдено за запитом {query}.",
        "toolong": "Ваш запит занадто великий, будь ласка, скоротіть його до 168 символів.",
        "added": "✔ Оцінку додано!",
        "changed": "✔ Оцінку змінено!",
        "deleted": "✔ Оцінку видалено!",
        "prompt": "Введіть запит для пошуку.",
        "hint": "Назва, команда, опис, автор.",
        "retry": "Спробуйте інший запит.",
        "query": "Запит",
        "install": "Встановити",
        "counter": "{idx}/{total}",
        "app": "Відкрити",
        "collection": "Колекція",
        "modules": "Модулі",
        "installedall": "{done} з {total} модулів успішно встановлено!",
        "success": "✔ Модуль успішно встановлено!",
        "error": "✘ Помилка, можливо, модуль поламаний!",
        "overwrite": "✘ Помилка, модуль намагався перезаписати вбудований модуль!",
        "dependency": "✘ Помилка встановлення залежностей!",
        "unsigned": "✘ Підпис модуля не підтверджено, оновіть FHeta і спробуйте ще раз!",
        "doctheme": "Тема для емодзі.",
        "channel": "Це канал з усіма оновленнями в FHeta!",
        "install_via_fheta": "Увімкнути Install via FHeta?",
        "sign_accept": "Підписати",
        "sign_reject": "Відхилити",
        "sign_reason": "Чому відхиляєш",
        "sign_note": "Коментар, можна порожньо",
        "sign_signed": "Ти підписав {name}.",
        "sign_rejected": "Ти відхилив {name}.",
        "sign_yours": "Коментар",
        "sign_cause": "Причина",
        "sign_mismatch": "Хеш не збігся з сервером, не підписуй і напиши іншим адмінам",
        "sign_failed": "Підпис не прийнято ({error})",
        "sign_decided": "Перевірку вже закрито",
        "sign_twice": "Ти вже голосував.",
        "sign_empty": "Без причини відхилити не можна",
        "sign_conflict": "На сервері в тебе інший ключ підпису. Скинь його в апці FHeta в Адмінці, Команда, і FHeta створить новий",
    }

    strings_kz = {
        "_cls_doc": "Модульдер мен жинақтарды іздеу модулі! FHeta барлық жаңалықтарын @NFHeta_Updates арнасында қадағалаңыз!",
        "lang": "kz",
        "author": "авторы",
        "description": "Сипаттама",
        "commands": "Командалар",
        "guestcommands": "Қонақ командалары",
        "botcommands": "Бот командалары",
        "placeholders": "Плейсхолдерлер",
        "morecommands": "...және тағы {remaining} команда.",
        "moreplaceholders": "...және тағы {remaining} плейсхолдер.",
        "list": "Барлық табылғандар:",
        "search": "{query} сұрауы бойынша іздеу...",
        "noquery": "Сіз іздеу сұрауын енгізбедіңіз, мысал: {prefix}fheta сіздің сұрауыңыз",
        "notfound": "{query} сұрауы бойынша ештеңе табылмады.",
        "toolong": "Сіздің сұрауыңыз тым үлкен, оны 168 таңбаға до қысқартыңыз.",
        "added": "✔ Бағалау қосылды!",
        "changed": "✔ Бағалау өзгертілді!",
        "deleted": "✔ Бағалау жойылды!",
        "prompt": "Іздеу үшін сұрау енгізіңіз.",
        "hint": "Атауы, команда, сипаттама, автор.",
        "retry": "Басқа сұрауды қолданып көріңіз.",
        "query": "Сұрау",
        "install": "Орнату",
        "counter": "{idx}/{total}",
        "app": "Ашу",
        "collection": "Жинақ",
        "modules": "Модульдер",
        "installedall": "{total} модульдің {done} сәтті орнатылды!",
        "success": "✔ Модуль сәтті орнатылды!",
        "error": "✘ Қате, мүмкін модуль бұзылған!",
        "overwrite": "✘ Қате, модуль кіріктірілген модульді қайта жазуға тырысты!",
        "dependency": "✘ Тәуелділіктерді орнату қатесі!",
        "unsigned": "✘ Модуль қолтаңбасы расталмады, FHeta-ны жаңартып, қайта көріңіз!",
        "doctheme": "Эмодзилер үшін тақырып.",
        "channel": "Бұл FHeta-дағы барлық жаңартулары бар арна!",
        "install_via_fheta": "Install via FHeta қосу керек пе?",
        "sign_accept": "Қол қою",
        "sign_reject": "Қабылдамау",
        "sign_reason": "Неге қабылдамайсың",
        "sign_note": "Пікір, бос болуы мүмкін",
        "sign_signed": "Сен {name} модуліне қол қойдың.",
        "sign_rejected": "Сен {name} модулін қабылдамадың.",
        "sign_yours": "Пікір",
        "sign_cause": "Себеп",
        "sign_mismatch": "Хеш сервермен сәйкес келмеді, қол қойма және басқа админдерге жаз",
        "sign_failed": "Қол қабылданбады ({error})",
        "sign_decided": "Тексеру жабылып қойған",
        "sign_twice": "Сен дауыс беріп қойдың.",
        "sign_empty": "Себепсіз қабылдамауға болмайды",
        "sign_conflict": "Серверде сенің басқа қолтаңба кілтің бар. Оны FHeta қолданбасында Админ, Команда бөлімінде қалпына келтір, FHeta жаңасын жасайды",
    }

    strings_uz = {
        "_cls_doc": "Modullar va to'plamlarni qidirish moduli! FHeta barcha yangilanishlarini @NFHeta_Updates kanalida kuzatib boring!",
        "lang": "uz",
        "author": "muallif",
        "description": "Tavsif",
        "commands": "Buyruqlar",
        "guestcommands": "Mehmon buyruqlari",
        "botcommands": "Bot buyruqlari",
        "placeholders": "Pleysholderlar",
        "morecommands": "...va yana {remaining} ta buyruq.",
        "moreplaceholders": "...va yana {remaining} ta pleysholder.",
        "list": "Barcha topilganlar:",
        "search": "{query} so'rovi bo'yicha qidiruv...",
        "noquery": "Siz qidiruv so'rovini kiritmadingiz, misol: {prefix}fheta sizning sorovingiz",
        "notfound": "{query} so'rovi bo'yicha hech narsa topilmadi.",
        "toolong": "Sizning so'rovingiz juda katta, iltimos uni 168 belgigacha qisqartiring.",
        "added": "✔ Reyting qo'shildi!",
        "changed": "✔ Reyting o'zgartirildi!",
        "deleted": "✔ Reyting o'chirildi!",
        "prompt": "Qidirish o'rniga so'rov kiritish.",
        "hint": "Nomi, buyruq, tavsif, muallif.",
        "retry": "Boshqa so'rovni sinab ko'ring.",
        "query": "So'rov",
        "install": "O'rnatish",
        "counter": "{idx}/{total}",
        "app": "Ochish",
        "collection": "To'plam",
        "modules": "Modullar",
        "installedall": "{total} tadan {done} ta modul muvaffaqiyatli o'rnatildi!",
        "success": "✔ Modul muvaffaqiyatli o'rnatildi!",
        "error": "✘ Xatolik, ehtimol modul buzilgan!",
        "overwrite": "✘ Xatolik, modul o'rnatilgan modulni qayta yozishga harakat qildi!",
        "dependency": "✘ Bog'liqliklarni o'rnatish xatosi!",
        "unsigned": "✘ Modul imzosi tasdiqlanmadi, FHeta'ni yangilang va qayta urinib ko'ring!",
        "doctheme": "Emojilar uchun mavзу.",
        "channel": "Bu FHeta-dagi barcha yangilanishlari bo'lgan kanal!",
        "install_via_fheta": "Install via FHeta yoqilsinmi?",
        "sign_accept": "Imzolash",
        "sign_reject": "Rad etish",
        "sign_reason": "Nega rad etyapsan",
        "sign_note": "Izoh, bo'sh bo'lishi mumkin",
        "sign_signed": "{name} ni imzolading.",
        "sign_rejected": "{name} ni rad etding.",
        "sign_yours": "Izoh",
        "sign_cause": "Sabab",
        "sign_mismatch": "Xesh server bilan mos kelmadi, imzolama va boshqa adminlarga yoz",
        "sign_failed": "Imzo qabul qilinmadi ({error})",
        "sign_decided": "Tekshiruv allaqachon yopilgan",
        "sign_twice": "Sen allaqachon ovoz bergansan.",
        "sign_empty": "Sababsiz rad etib bo'lmaydi",
        "sign_conflict": "Serverda senga boshqa imzo kaliti bor. Uni FHeta ilovasida Admin, Jamoa bo'limida tikla va FHeta yangisini yaratadi",
    }

    strings_fr = {
        "_cls_doc": "Module de recherche de modules et de collections! Suivez toutes les actualités FHeta sur @NFHeta_Updates!",
        "lang": "fr",
        "author": "par",
        "description": "Description",
        "commands": "Commandes",
        "guestcommands": "Commandes invité",
        "botcommands": "Commandes du bot",
        "placeholders": "Espaces réservés",
        "morecommands": "...et {remaining} commandes supplémentaires.",
        "moreplaceholders": "...et {remaining} espaces réservés supplémentaires.",
        "list": "Tout ce qui a été trouvé:",
        "search": "Recherche pour {query}...",
        "noquery": "Vous n'avez pas entré de requête de recherche, exemple: {prefix}fheta votre requête",
        "notfound": "Rien trouvé for query {query}.",
        "toolong": "Votre requête est too long, please try reducing it to 168 characters.",
        "added": "✔ Note ajoutée!",
        "changed": "✔ Note modifiée!",
        "deleted": "✔ Note supprimée!",
        "prompt": "Entrez une requête pour rechercher.",
        "hint": "Nom, commande, description, auteur.",
        "retry": "Essayez une autre requête.",
        "query": "Requête",
        "install": "Installer",
        "counter": "{idx}/{total}",
        "app": "Ouvrir",
        "collection": "Collection",
        "modules": "Modules",
        "installedall": "{done} sur {total} modules installés avec succès!",
        "success": "✔ Module installé com succès!",
        "error": "✘ Erreur, le module est peut-être cassé!",
        "overwrite": "✘ Erreur, le module a tenté d'écraser le module intégré!",
        "dependency": "✘ Erreur d'installation des dépendances!",
        "unsigned": "✘ Signature du module non confirmée, mettez à jour FHeta et réessayez!",
        "doctheme": "Thème pour les emojis.",
        "channel": "Voici le canal avec toutes les mises à jour dans FHeta!",
        "install_via_fheta": "Activer Install via FHeta ?",
        "sign_accept": "Signer",
        "sign_reject": "Refuser",
        "sign_reason": "Pourquoi tu refuses",
        "sign_note": "Commentaire, peut être vide",
        "sign_signed": "Tu as signé {name}.",
        "sign_rejected": "Tu as refusé {name}.",
        "sign_yours": "Commentaire",
        "sign_cause": "Raison",
        "sign_mismatch": "Le hash ne correspond pas au serveur, ne signe pas et préviens les autres admins",
        "sign_failed": "Signature refusée ({error})",
        "sign_decided": "La vérification est déjà close",
        "sign_twice": "Tu as déjà voté.",
        "sign_empty": "Impossible de refuser sans raison",
        "sign_conflict": "Le serveur a une autre clé de signature pour toi. Réinitialise la dans l'app FHeta, Admin, Équipe et FHeta en créera une nouvelle",
    }

    strings_de = {
        "_cls_doc": "Modul zur Suche nach Modulen und Sammlungen! Verfolgen Sie alle FHeta-Neuigkeiten auf @NFHeta_Updates!",
        "lang": "de",
        "author": "von",
        "description": "Beschreibung",
        "commands": "Befehle",
        "guestcommands": "Gastbefehle",
        "botcommands": "Bot-Befehle",
        "placeholders": "Platzhalter",
        "morecommands": "...und {remaining} weitere Befehle.",
        "moreplaceholders": "...und {remaining} weitere Platzhalter.",
        "list": "Alles Gefundene:",
        "search": "Suche nach {query}...",
        "noquery": "Sie haben keine Suchanfrage eingegeben, Beispiel: {prefix}fheta ihre anfrage",
        "notfound": "Nichts gefunden für Anfrage {query}.",
        "toolong": "Ihre Anfrage ist zu groß, bitte reduzieren Sie sie auf 168 Zeichen.",
        "added": "✔ Bewertung hinzugefügt!",
        "changed": "✔ Bewertung geändert!",
        "deleted": "✔ Bewertung gelöscht!",
        "prompt": "Geben Sie eine Suchanfrage ein.",
        "hint": "Name, Befehl, Beschreibung, Autor.",
        "retry": "Versuchen Sie eine другая запрос.",
        "query": "Anfrage",
        "install": "Installieren",
        "counter": "{idx}/{total}",
        "app": "Öffnen",
        "collection": "Sammlung",
        "modules": "Module",
        "installedall": "{done} von {total} Modulen erfolgreich installiert!",
        "success": "✔ Modul erfolgreich installiert!",
        "error": "✘ Fehler, vielleicht ist das Modul kaputt!",
        "overwrite": "✘ Fehler, Modul hat versucht, das integrierte Modul zu überschreiben!",
        "dependency": "✘ Fehler bei der Installation von Abhängigkeiten!",
        "unsigned": "✘ Modulsignatur nicht bestätigt, aktualisieren Sie FHeta und versuchen Sie es erneut!",
        "doctheme": "Theма für эмодзи.",
        "channel": "Dies ist der Kanal mit allen Updates in FHeta!",
        "install_via_fheta": "Install via FHeta aktivieren?",
        "sign_accept": "Signieren",
        "sign_reject": "Ablehnen",
        "sign_reason": "Warum du ablehnst",
        "sign_note": "Kommentar, darf leer sein",
        "sign_signed": "Du hast {name} signiert.",
        "sign_rejected": "Du hast {name} abgelehnt.",
        "sign_yours": "Kommentar",
        "sign_cause": "Grund",
        "sign_mismatch": "Der Hash stimmt nicht mit dem Server überein, nicht signieren und den anderen Admins melden",
        "sign_failed": "Signatur nicht angenommen ({error})",
        "sign_decided": "Die Prüfung ist schon geschlossen",
        "sign_twice": "Du hast schon abgestimmt.",
        "sign_empty": "Ohne Grund kann man nicht ablehnen",
        "sign_conflict": "Der Server hat einen anderen Signaturschlüssel von dir. Setze ihn in der FHeta App unter Admin, Team zurück und FHeta erstellt einen neuen",
    }

    strings_jp = {
        "_cls_doc": "モジュールとコレクション検索用モジュール！@NFHeta_UpdatesでFHetaのすべてのニュースをフォローしてください！",
        "lang": "jp",
        "author": "作成者",
        "description": "説明",
        "commands": "コマンド",
        "guestcommands": "ゲストコマンド",
        "botcommands": "ボットコマンド",
        "placeholders": "プレースホルダー",
        "morecommands": "...さらに {remaining} 個のコマンド。",
        "moreplaceholders": "...さらに {remaining} 個のプレースホルダー。",
        "list": "見つかったすべて:",
        "search": "{query}を検索中...",
        "noquery": "検索クエリを入力していません、例: {prefix}fheta あなたのクエリ",
        "notfound": "クエリ{query}で何も見つかりませんでした。",
        "toolong": "クエリが大きすぎます。168文字に短縮してください。",
        "added": "✔ 評価が追加されました！",
        "changed": "✔ 評価が変更されました！",
        "deleted": "✔ 評価が削除されました！",
        "prompt": "検索するクエリを入力してください。",
        "hint": "名前、コマンド、説明、作成者。",
        "retry": "別のクエリを試してください。",
        "query": "クエリ",
        "install": "インストール",
        "counter": "{idx}/{total}",
        "app": "開く",
        "collection": "コレクション",
        "modules": "モジュール",
        "installedall": "{total}個中{done}個のモジュールが正常にインストールされました!",
        "success": "✔ モジュールが正常にインストールされました!",
        "error": "✘ エラー, モジュールが壊れている可能性があります!",
        "overwrite": "✘ エラー, モジュールが組み込みモジュールを上書きしようとしました!",
        "dependency": "✘ 依存関係のインストールエラー!",
        "unsigned": "✘ モジュールの署名を確認できません。FHetaを更新してもう一度お試しください!",
        "doctheme": "絵文字のテーマ。",
        "channel": "これはFHetaのすべての更新を含むチャンネルです！",
        "install_via_fheta": "Install via FHetaを有効にしますか？",
        "sign_accept": "署名",
        "sign_reject": "却下",
        "sign_reason": "却下する理由",
        "sign_note": "コメント（空でも可）",
        "sign_signed": "{name} に署名しました。",
        "sign_rejected": "{name} を却下しました。",
        "sign_yours": "コメント",
        "sign_cause": "理由",
        "sign_mismatch": "ハッシュがサーバーと一致しません。署名せず他の管理者に知らせてください",
        "sign_failed": "署名は受理されませんでした（{error}）",
        "sign_decided": "この審査はすでに終了しています",
        "sign_twice": "すでに投票済みです。",
        "sign_empty": "理由なしでは却下できません",
        "sign_conflict": "サーバーに別の署名キーがあります。FHetaアプリの管理、チームでリセットすると、FHetaが新しいキーを作成します",
    }

    strings_uk = strings_ua
    strings_ja = strings_jp

    THEMES = {
        "default": {
            "search": '<tg-emoji emoji-id="6021451978993834164">🔍</tg-emoji>',
            "error": '<tg-emoji emoji-id="5807692706507399432">❌</tg-emoji>',
            "warn": '<tg-emoji emoji-id="6019102674832595118">⚠️</tg-emoji>',
            "description": '<tg-emoji emoji-id="6030591832608479858">📝</tg-emoji>',
            "command": '<tg-emoji emoji-id="6021582331251268218">⚙️</tg-emoji>',
            "placeholder": '<tg-emoji emoji-id="6021594546138257831">🏷️</tg-emoji>',
            "module": '<tg-emoji emoji-id="6021767126514144698">📦</tg-emoji>',
            "channel": "📢",
            "modules_list": '<tg-emoji emoji-id="6021405408663445899">📋</tg-emoji>',
        },
        "winter": {
            "search": '<tg-emoji emoji-id="5431895003821513760">❄️</tg-emoji>',
            "error": '<tg-emoji emoji-id="5404728536810398694">🧊</tg-emoji>',
            "warn": '<tg-emoji emoji-id="5447644880824181073">🌨️</tg-emoji>',
            "description": '<tg-emoji emoji-id="5255850496291259327">📜</tg-emoji>',
            "command": '<tg-emoji emoji-id="5199503707938505333">🎅</tg-emoji>',
            "placeholder": '<tg-emoji emoji-id="5204046675236109418">🗒️</tg-emoji>',
            "module": '<tg-emoji emoji-id="5197708768091061888">🎁</tg-emoji>',
            "channel": "📢",
            "modules_list": '<tg-emoji emoji-id="5345935030143196497">🎄</tg-emoji>',
        },
        "summer": {
            "search": '<tg-emoji emoji-id="5188217332748527444">🔍</tg-emoji>',
            "error": '<tg-emoji emoji-id="5470049770997292425">🌡️</tg-emoji>',
            "warn": '<tg-emoji emoji-id="5447644880824181073">⚠️</tg-emoji>',
            "description": '<tg-emoji emoji-id="5361684086807076580">🍹</tg-emoji>',
            "command": '<tg-emoji emoji-id="5442644589703866634">🏄</tg-emoji>',
            "placeholder": '<tg-emoji emoji-id="5434121252874756456">🗒️</tg-emoji>',
            "module": '<tg-emoji emoji-id="5433645645376264953">🏖️</tg-emoji>',
            "channel": "📢",
            "modules_list": '<tg-emoji emoji-id="5472178859300363509">🏖️</tg-emoji>',
        },
        "spring": {
            "search": '<tg-emoji emoji-id="5449885771420934013">🌱</tg-emoji>',
            "error": '<tg-emoji emoji-id="5208923808169222461">🥀</tg-emoji>',
            "warn": '<tg-emoji emoji-id="5447644880824181073">⚠️</tg-emoji>',
            "description": '<tg-emoji emoji-id="5251524493561569780">🍃</tg-emoji>',
            "command": '<tg-emoji emoji-id="5449850741667668411">🦋</tg-emoji>',
            "placeholder": '<tg-emoji emoji-id="5434121252874756456">🗒️</tg-emoji>',
            "module": '<tg-emoji emoji-id="5440911110838425969">🌿</tg-emoji>',
            "channel": "📢",
            "modules_list": '<tg-emoji emoji-id="5440748683765227563">🌺</tg-emoji>',
        },
        "autumn": {
            "search": '<tg-emoji emoji-id="5253944419870062295">🍂</tg-emoji>',
            "error": '<tg-emoji emoji-id="5281026503658728615">🍁</tg-emoji>',
            "warn": '<tg-emoji emoji-id="5447644880824181073">⚠️</tg-emoji>',
            "description": '<tg-emoji emoji-id="5406631276042002796">📜</tg-emoji>',
            "command": '<tg-emoji emoji-id="5212963577098417551">🍂</tg-emoji>',
            "placeholder": '<tg-emoji emoji-id="5363965354391388799">🗒️</tg-emoji>',
            "module": '<tg-emoji emoji-id="5249157915041865558">🍄</tg-emoji>',
            "channel": "📢",
            "modules_list": '<tg-emoji emoji-id="5305495722618010655">🍂</tg-emoji>',
        },
    }

    def __init__(self) -> None:
        self.cache: dict[str, dict[str, Any]] = {}
        self.token: str | None = None
        self.userbot = ""
        self.synced: dict[str, Any] = {}
        self.mcub = FHetaMCUB(self)
        self.inbox_task: asyncio.Task | None = None
        self.sign_task: asyncio.Task | None = None
        self.ballots: dict[str, dict[str, Any]] = {}
        self.signer = FHetaSign()
        self.admin = False
        self.key_ok = False
        self.installing: set[str] = set()
        self.token_lock = asyncio.Lock()
        self.config = self.make_config()

    def make_config(self) -> Any:
        return loader.ModuleConfig(
            loader.ConfigValue(
                "install_via_fheta",
                True,
                lambda: self.strings["install_via_fheta"],
                validator=loader.validators.Boolean(),
            ),
            loader.ConfigValue(
                "theme",
                "default",
                lambda: self.strings["doctheme"],
                validator=loader.validators.Choice(["default", "winter", "summer", "spring", "autumn"]),
            ),
        )

    def platform(self) -> str:
        if hasattr(loader.Module, "_mcub_bind"):
            return "mcub"
        if loader.__name__.startswith("ataraxia."):
            return "ataraxia"
        return "hikka" if loader.__name__.startswith("hikka.") else "heroku"

    def tl(self, client: Any, path: str) -> Any:
        root = next(
            (cls.__module__.split(".")[0] for cls in type(client).__mro__ if cls.__name__ == "TelegramClient"), None
        )
        for name in (root,) if root else ("telethon", "hikkatl", "ataraxiatl"):
            with contextlib.suppress(ImportError):
                return importlib.import_module(f"{name}.{path}")
        return None

    async def on_unload(self) -> None:
        if self.inbox_task and self.inbox_task is not asyncio.current_task():
            self.inbox_task.cancel()
        if self.sign_task:
            self.sign_task.cancel()
        session = getattr(getattr(self, "api", None), "session", None)
        if session and not session.closed:
            await session.close()
        if hasattr(self.inline, "unregister_bot_update_handler"):
            self.inline.unregister_bot_update_handler("fheta_chosen")
        if getattr(self, "_chosen_client", None) is not None:
            self._chosen_client.remove_event_handler(self.chosen_raw)
        observer = self.chosen_observer()
        if observer is not None:
            observer.handlers[:] = [
                item
                for item in observer.handlers
                if getattr(getattr(item, "handler", None) or getattr(item, "callback", None), "__self__", None)
                is not self
            ]

    def ours(self, result: Any) -> bool:
        return str(getattr(result, "result_id", "")).startswith("fh_")

    def chosen_observer(self) -> Any:
        dispatcher = getattr(self.inline, "_dp", None) if self.platform() == "hikka" else None
        return getattr(dispatcher, "chosen_inline_result_handlers", None) or getattr(
            dispatcher, "chosen_inline_result", None
        )

    @staticmethod
    def save_local(path: Path, source: str) -> None:
        with tempfile.TemporaryDirectory(dir=path.parent) as folder:
            temporary = Path(folder) / path.name
            temporary.write_bytes(source.encode())
            temporary.replace(path)

    def local_path(self) -> Path:
        if self.platform() == "ataraxia":
            return self.allmodules.source_path(type(self).__name__)
        return loader.LOADED_MODULES_PATH / f"{type(self).__name__}_{self._client.tg_id}.py"

    def detach_url(self, origin: str) -> None:
        if self not in self.allmodules.modules:
            return
        manager = self.lookup("loader")
        installed = dict(manager.get("loaded_modules", {}))
        previous = installed.pop(type(self).__name__, None)
        if previous:
            manager.set("loaded_modules", installed)
        if self.platform() == "heroku":
            urls = manager.get("always_update_modules", [])
            manager.set("always_update_modules", [url for url in urls if url not in (origin, previous)])

    async def persist_install(self) -> None:
        origin = self.__origin__
        if not origin.startswith(("http://", "https://")):
            return
        source = __loader__.get_source(__name__)
        await asyncio.to_thread(self.save_local, self.local_path(), source)
        self.__origin__ = "<file>"
        self.detach_url(origin)
        task = asyncio.current_task()
        if self.platform() == "ataraxia" and task:
            task.add_done_callback(lambda _: self.detach_url(origin))

    async def on_dlmod(self, client: Any, _database: Any) -> None:
        await utils.dnd(client, "@FHeta_app", archive=True)

    async def client_ready(self, client: Any, _database: Any) -> None:
        await client(self.tl(client, "tl.functions.contacts").UnblockRequest("@FHeta_app"))
        if self.platform() == "mcub":
            self.mcub.translate()
            if not self.get("userbot"):
                await self.on_dlmod(client, _database)
        self.userbot = self.get("userbot") or uuid.uuid4().hex
        self.set("userbot", self.userbot)
        self.api = FHetaAPI(self)
        self.ui = FHetaUI(self)
        await self.request_join("NFHeta_Updates", f"{self.ui.emoji('channel')} {self.strings['channel']}")
        if hasattr(self.inline, "register_bot_update_handler"):
            update = self.tl(client, "tl.types").UpdateBotInlineSend

            async def fheta_chosen(event: Any) -> None:
                if isinstance(event, update) and getattr(event, "id", "").startswith("fh_"):
                    await self.chosen(event)

            self.inline.register_bot_update_handler("fheta_chosen", "chosen_inline_result", fheta_chosen)
        else:
            self.watch()
        observer = self.chosen_observer()
        if observer is not None:
            if hasattr(observer, "middleware_key"):
                observer.register(self.chosen, [self.ours], index=0)
            else:
                observer.register(self.chosen, self.ours)
                observer.handlers.insert(0, observer.handlers.pop())
        self.token = self.get("token")
        if not self.token or await self.api.call("GET", "me", retry=False) is None:
            await self.refresh_token()
        await self.persist_install()
        self.inbox_task = asyncio.ensure_future(self.inbox())
        self.sign_task = asyncio.ensure_future(self.signing())

    async def refresh_token(self) -> bool:
        async with self.token_lock:
            try:
                async with self._client.conversation("@FHeta_app") as conversation:
                    await conversation.send_message("/token")
                    value = (await conversation.get_response(timeout=10)).raw_text.strip()
            except Exception:
                return False
            if not value.startswith("fh_"):
                return False
            self.token = value
            self.set("token", value)
            return True

    async def push(self, path: str, value: dict[str, Any]) -> None:
        if self.synced.get(path) != value and await self.api.call("PUT", f"me/{path}", json=value) is not None:
            self.synced[path] = value

    def alive(self) -> bool:
        return self in self.allmodules.modules

    async def inbox(self) -> None:
        while await self.sync():
            pass
        if self.api.session and not self.api.session.closed:
            await self.api.session.close()

    async def sync(self) -> bool:
        if self.platform() == "mcub":
            self.mcub.translate()
        if not self.token:
            await asyncio.sleep(10)
            return True
        await self.push("lang", {"lang": self.strings["lang"]})
        await self.push("userbot", {"prefix": self.get_prefix(), "bot": getattr(self.inline, "bot_username", None)})
        await self.push("modules", {"modules": self.loaded()})
        accept = self.config["install_via_fheta"]
        items = await self.api.call(
            "POST",
            "me/inbox",
            timeout=35,
            params={
                "wait": 25 if accept else 0,
                "platform": self.platform(),
                "uninstall": "true",
                "accept": str(accept).lower(),
            },
        )
        if items is None or not accept:
            await asyncio.sleep(5 if items is None else 10)
            return True
        for item in items:
            if item.get("action") == "uninstall":
                result, deps = await self.unload(item), []
            else:
                result, deps = await self.fetch(item["module_id"], item["revision"])
            await self.api.call("PATCH", f"me/installs/{item['id']}", json={"result": result, "deps": deps})
            if not self.alive():
                return False
        return True

    def described(self) -> list[tuple[Any, dict[str, str | None]]]:
        if self.platform() == "mcub":
            return self.mcub.described()
        found = []
        for mod in self.allmodules.modules:
            origin = str(getattr(mod, "__origin__", "") or "")
            if origin.startswith("<core") or mod is self:
                continue
            name = sha = None
            with contextlib.suppress(Exception):
                name = str(mod.strings["name"])
            with contextlib.suppress(Exception):
                sha = hashlib.sha256(sys.modules[type(mod).__module__].__loader__.get_source(None).encode()).hexdigest()
            found.append((mod, {"name": name or type(mod).__name__, "origin": origin[:2000], "sha256": sha}))
        return found

    def loaded(self) -> list[dict[str, str | None]]:
        return sorted((info for _, info in self.described()), key=lambda item: item["name"] or "")

    def matches(self, info: dict[str, str | None], item: dict[str, Any]) -> bool:
        origin = info["origin"] or ""
        if info["sha256"] == item["revision"] or f"/v1/modules/{item['module_id']}/source" in origin:
            return True
        found = re.match(
            r"https?://(?:raw\.githubusercontent\.com/([^/]+/[^/]+)/|github\.com/([^/]+/[^/]+)/(?:raw|blob)/)(.+)",
            origin.split("?")[0],
        )
        if not found or (found.group(1) or found.group(2)).lower() != item["repo"].lower():
            return False
        rest = unquote(found.group(3))
        return rest == item["path"] or rest.endswith(f"/{item['path']}")

    async def unload(self, item: dict[str, Any]) -> str:
        described = self.described()
        targets = [mod for mod, info in described if self.matches(info, item)] or [
            mod for mod, info in described if (info["name"] or "").lower() == item["name"].lower()
        ]
        if not targets:
            return "error"
        try:
            for mod in targets:
                await self.remove(mod)
        except Exception:
            return "error"
        left = [mod for mod, _ in self.described()]
        return "error" if any(mod in left for mod in targets) else "success"

    async def remove(self, mod: Any) -> None:
        if self.platform() == "mcub":
            await self.mcub.uninstall(mod)
        elif self.platform() == "hikka":
            worked = await self.allmodules.unload_module(type(mod).__name__)
            keeper = self.lookup("loader")
            keeper.set(
                "loaded_modules",
                {name: link for name, link in keeper.get("loaded_modules", {}).items() if name not in worked},
            )
        else:
            await self.lookup("loader").unload_module(type(mod).__name__)

    async def fetch(self, module_id: str, revision: str | None = None) -> tuple[str, list[str]]:
        status, source = await self.api.send(
            "GET", f"modules/{module_id}/source", params={"revision": revision} if revision else {}, raw=True
        )
        if status != 200 or not isinstance(source, bytes):
            return "error", []
        sha = hashlib.sha256(source).hexdigest()
        if revision and sha != revision or not await self.trusted(module_id, sha):
            return "unsigned", []
        return await self.load_source(source, module_id, sha)

    async def trusted(self, module_id: str, sha: str) -> bool:
        trusted = {
            "GzhspkHH72Sjf6xzteXyw8AsTdXVxitG5vm55_7KkZo",
            "RVg3DTLh-9TSe1wq7ELhdZallFrnwFyc1EGyD7uJ75I",
            "KkcMl6EeaddA4gBIosZ3AIUl80aqlJd7wZ5mIiDbNxI",
            "TkbnI9wj9eBirZ3CBveqkYjwyfsl5lsCLwAR7C6J--g",
            "H_E8wCCxuBTBrmffefaNwSeF_LpzJQxx8qyv2kxr93Q",
            "Cn4nfSzQaQGGSJdzh8_j4rX1u4bTgexn6c7isvwCMHA",
            "px2HE0Vh8RZa9EfOvJ7HTwRYyrfIwF15XXkJU6MtaKk",
            "oERylJK5_5T4ztVvq15Hdu7PlkFTfVXu1lCm2hRYsmk",
            "rnzyiiOfoEI8pc_6yUDfXkKXWMN0aUFj59rxxCfYcec",
        }
        found = await self.api.call("GET", f"modules/{module_id}/signatures", params={"revision": sha})
        if not isinstance(found, dict) or not isinstance(found.get("signatures"), list):
            return False
        signed = set()
        for item in found["signatures"]:
            if not isinstance(item, dict) or not isinstance(item.get("key"), str):
                continue
            key = item["key"]
            if key not in trusted or key in signed or not isinstance(item.get("payload"), str):
                continue
            with contextlib.suppress(ValueError, TypeError):
                data = json.loads(item["payload"])
                if (
                    isinstance(data, dict)
                    and data.get("v") == 1
                    and data.get("module") == module_id
                    and data.get("sha256") == sha
                    and data.get("verdict") == "accept"
                    and self.signer.verify(
                        self.signer.decode(key),
                        b"FHeta-sign-v1\n" + item["payload"].encode(),
                        self.signer.decode(str(item.get("signature"))),
                    )
                ):
                    signed.add(key)
        return len(signed) >= 5

    async def load_source(self, source: bytes, module_id: str, sha: str) -> tuple[str, list[str]]:
        if self.platform() == "mcub":
            return await self.mcub.install(source, module_id, sha)
        old = {id(mod) for mod in self.allmodules.modules}
        origin = "<string>"
        options = {} if self.platform() == "ataraxia" else {"save_fs": True}
        try:
            done = await self.lookup("loader").load_module(source.decode(), None, origin=origin, **options)
        except Exception:
            logging.exception("FHeta could not load %s", module_id)
            done = False
        if done or any(
            id(mod) not in old and str(getattr(mod, "__origin__", "")) == origin for mod in self.allmodules.modules
        ):
            return "success", []
        return "error", []

    async def signing(self) -> None:
        checked = 0.0
        while True:
            await asyncio.sleep(5)
            if not self.token:
                continue
            if time.monotonic() - checked > 300:
                if not await self.enroll():
                    continue
                checked = time.monotonic()
            if not self.admin or not self.key_ok:
                continue
            for review in await self.api.call("GET", "admin/sign/inbox") or []:
                with contextlib.suppress(Exception):
                    await self.present(review)

    async def enroll(self) -> bool:
        me = await self.api.call("GET", "me")
        if me is None:
            return False
        self.admin = bool(me.get("admin"))
        if self.admin:
            await self.register()
        return True

    async def tell(self, text: str) -> None:
        await self.inline.bot.send_message(self.tg_id, f"{self.ui.emoji('warn')} <b>{text}</b>", parse_mode="HTML")

    async def register(self) -> None:
        for _ in range(2):
            seed = self.get("sign_seed")
            if not seed:
                seed = self.signer.encode(self.signer.create())
                self.set("sign_seed", seed)
            public = self.signer.encode(self.signer.public(self.signer.decode(seed)))
            status, body = await self.api.send("PUT", "admin/key", json={"public_key": public})
            self.key_ok = status == 200
            if status == 409 and (body or {}).get("detail") == "key_taken":
                self.set("sign_seed", None)
                continue
            if status == 409 and (body or {}).get("detail") == "key_exists" and self.get("sign_warned") != public:
                self.set("sign_warned", public)
                await self.tell(self.strings["sign_conflict"])
            return

    def href(self, url: str, label: str) -> str:
        return f'<a href="{utils.escape_html(url)}">{label}</a>'

    def person(self, value: dict[str, Any] | None) -> str:
        if not value:
            return "???"
        label = value.get("name") or (f"@{value['username']}" if value.get("username") else str(value["id"]))
        return self.href(f"https://t.me/FHeta_app?startapp=admin_user_{int(value['id'])}", utils.escape_html(label))

    def card(self, review: dict[str, Any], sha: str) -> str:
        escape = utils.escape_html
        developer = review.get("developer") or {}
        handle = (developer.get("username") or "").lower()
        authors = [
            self.href(f"https://t.me/{part.strip().lstrip('@')}", escape(part.strip()))
            if part.strip().startswith("@")
            else escape(part.strip())
            for part in (review.get("author") or "").split(",")
            if part.strip() and part.strip().lstrip("@").lower() != handle
        ]
        if developer:
            authors.append(self.person(developer))
        version = ""
        if review.get("version") and review.get("previous") and review["previous"] != review["version"]:
            version = f" (<code>v{escape(review['previous'])}</code> → <code>v{escape(review['version'])}</code>)"
        elif review.get("version"):
            version = f" (<code>v{escape(review['version'])}</code>)"
        text = (
            f"{self.ui.emoji('module')} <b>{self.heading(review)}</b> <b>{self.strings['author']}</b> "
            f"<b>{', '.join(authors) or '???'}</b>{version}"
        )
        description = self.ui.text(review.get("description"))
        if description:
            text += (
                f"\n\n{self.ui.emoji('description')} <b>{self.strings['description']}</b>\n"
                f"<blockquote expandable>{escape(description)}</blockquote>"
            )
        text += (
            f"\n\n{self.ui.emoji('placeholder')} <b>SHA-256</b>\n<blockquote expandable><code>{sha}</code></blockquote>"
        )
        return text

    def heading(self, review: dict[str, Any]) -> str:
        return self.href(
            review.get("url") or f"https://t.me/FHeta_app?startapp=module_{review['module_id']}",
            utils.escape_html(review.get("name") or review["path"]),
        )

    def styled(self, buttons: list[list[dict[str, Any]]]) -> dict[str, Any] | None:
        try:
            ready = self.inline.generate_markup(
                [
                    [
                        {"text": button["text"], "data": "fheta"}
                        if "switch" in button
                        else {key: value for key, value in button.items() if key not in ("icon", "style")}
                        for button in row
                    ]
                    for row in buttons
                ]
            )
            if isinstance(ready, dict):
                built = ready
            else:
                built = ready.to_python() if hasattr(ready, "to_python") else ready.model_dump(exclude_none=True)
        except Exception:
            return None
        for row, line in zip(buttons, built["inline_keyboard"], strict=False):
            for button, item in zip(row, line, strict=False):
                if "icon" in button:
                    item["icon_custom_emoji_id"] = button["icon"]
                if "style" in button:
                    item["style"] = button["style"]
                if "switch" in button:
                    item.pop("callback_data", None)
                    item["switch_inline_query_current_chat"] = button["switch"]
        return built

    async def bot_api(self, method: str, body: dict[str, Any]) -> Any:
        token = getattr(self.inline, "_token", None) or getattr(self.inline.bot, "token", None)
        if self.platform() == "mcub":
            token = self.mcub.kernel().config.get("inline_bot_token")
        if not token:
            return None
        aiohttp = importlib.import_module("aiohttp")
        session = await self.api.connect()
        with contextlib.suppress(asyncio.TimeoutError, aiohttp.ClientError, ValueError):
            async with session.post(
                f"https://api.telegram.org/bot{token}/{method}", json=body, timeout=aiohttp.ClientTimeout(total=15)
            ) as response:
                data = await response.json(content_type=None)
                return data.get("result") if data.get("ok") else None
        return None

    async def post(self, state: dict[str, Any], text: str, buttons: list[list[dict[str, Any]]]) -> None:
        markup = self.styled(buttons)
        banner = state["review"].get("banner")
        body = {
            "text": text,
            "parse_mode": "HTML",
            "reply_markup": markup or {"inline_keyboard": []},
            "link_preview_options": {"url": banner, "show_above_text": True, "prefer_large_media": True}
            if banner
            else {"is_disabled": True},
        }
        if state.get("sent"):
            await self.bot_api("editMessageText", {**state["sent"], **body})
            return
        sent = await self.bot_api("sendMessage", {"chat_id": self.tg_id, **body}) if markup else None
        if sent:
            state["sent"] = {"chat_id": sent["chat"]["id"], "message_id": sent["message_id"]}
            return
        state["form"] = await self.inline.form(
            text,
            self.inline.bot_id or self.tg_id,
            reply_markup=self.bare(buttons),
            **({"allow": "owner"} if self.platform() == "ethene" else {"force_me": True}),
        )

    def bare(self, buttons: list[list[dict[str, Any]]]) -> list[list[dict[str, Any]]]:
        return [
            [
                {"text": button["text"], "switch_inline_query_current_chat": button["switch"]}
                if "switch" in button
                else {key: value for key, value in button.items() if key not in ("icon", "style")}
                for button in row
            ]
            for row in buttons
        ]

    def app_button(self, review: dict[str, Any]) -> dict[str, Any]:
        return {
            "text": self.strings["app"],
            "icon": "6024106569430472546",
            "url": f"https://t.me/FHeta_app?startapp=admin_review_{review['id']}",
        }

    async def present(self, review: dict[str, Any]) -> None:
        status, source = await self.api.send("GET", f"admin/reviews/{review['id']}/source", raw=True, timeout=30)
        if status != 200 or not isinstance(source, bytes):
            return
        sha = hashlib.sha256(source).hexdigest()
        state = {"review": review, "sha": sha}
        text = self.card(review, sha)
        if sha != review["sha256"]:
            await self.post(
                state,
                f"{text}\n\n{self.ui.emoji('warn')} <b>{self.strings['sign_mismatch']}</b>",
                [[self.app_button(review)]],
            )
            return
        key = uuid.uuid4().hex[:12]
        while len(self.ballots) >= 50:
            self.ballots.pop(next(iter(self.ballots)))
        self.ballots[key] = state
        await self.post(
            state,
            text,
            [
                [
                    {
                        "text": self.strings["sign_accept"],
                        "icon": "6019175208240289774",
                        "style": "success",
                        "switch": f"fheta sign {key} ",
                    },
                    {
                        "text": self.strings["sign_reject"],
                        "icon": "5807692706507399432",
                        "style": "danger",
                        "switch": f"fheta reject {key} ",
                    },
                ],
                [self.app_button(review)],
            ],
        )

    def caller(self, event: Any) -> int | None:
        for item in (event, getattr(event, "inline_query", None), getattr(event, "query", None)):
            user = getattr(item, "from_user", None)
            if user is not None:
                return getattr(user, "id", None)
            if isinstance(getattr(item, "user_id", None), int):
                return item.user_id
        return None

    async def ballot(self, event: Any, query: str) -> Any:
        parts = query.split(maxsplit=2)
        if len(parts) < 2 or parts[0] not in ("sign", "reject") or parts[1] not in self.ballots:
            return None
        if self.caller(event) not in (None, self.tg_id):
            return None
        reason = parts[2].strip()[:500] if len(parts) == 3 else ""
        if parts[0] == "reject" and not reason:
            return await self.stub(
                event,
                {
                    "title": self.strings["sign_reason"],
                    "description": self.strings["sign_empty"],
                    "message": f"{self.ui.emoji('warn')} <b>{self.strings['sign_empty']}</b>",
                    "thumb": "https://raw.githubusercontent.com/Fixyres/FModules/refs/heads/main/assets/FHeta/try_other_query.png",
                },
            )
        key = self.remember(
            {"ballot": parts[1], "verdict": "accept" if parts[0] == "sign" else "reject", "reason": reason}
        )
        title = self.strings["sign_accept" if parts[0] == "sign" else "sign_reject"]
        description = reason or self.strings["sign_note"]
        if self.platform() == "mcub":
            confirm = [[{"text": "🪐", "callback": self.cast, "args": (self.cache[key],)}]]
            self.mcub.expect(f"fh_{key}_0")
            return [await self.mcub.article(event, f"fh_{key}_0", title, description, None, "🪐", confirm)]
        if hasattr(event, "builder"):
            await event.answer(
                [
                    await event.builder.article(
                        id=f"fh_{key}_0",
                        title=utils.escape_html(title),
                        description=utils.escape_html(description),
                        text="🪐",
                        buttons=self.inline.generate_markup(
                            self.bare([[self.app_button(self.ballots[parts[1]]["review"])]])
                        ),
                    )
                ],
                cache_time=0,
            )
            return None
        self.watch()
        await event.answer(
            [
                {
                    "type": "article",
                    "id": f"fh_{key}_0",
                    "title": title,
                    "description": description,
                    "input_message_content": {"message_text": "🪐", "parse_mode": "HTML"},
                    "reply_markup": {"inline_keyboard": [[{"text": "🪐", "callback_data": "fheta"}]]},
                }
            ],
            cache_time=0,
        )
        return None

    async def cast(self, event: Any, saved: dict[str, Any]) -> None:
        if self.caller(event) not in (None, self.tg_id):
            return
        state = self.ballots.get(saved["ballot"])
        if not state:
            return
        text, done = await self.vote(state, saved["verdict"], saved["reason"] or None)
        await self.put(event, text, self.bare([[self.app_button(state["review"])]]), state["review"].get("banner"))
        if not done:
            return
        self.ballots.pop(saved["ballot"], None)
        if state.get("sent"):
            await self.bot_api("deleteMessage", state["sent"])
        elif state.get("form"):
            with contextlib.suppress(Exception):
                await state["form"].delete()

    async def vote(self, state: dict[str, Any], verdict: str, reason: str | None) -> tuple[str, bool]:
        review = state["review"]
        payload = json.dumps(
            {
                "v": 1,
                "review": review["id"],
                "module": review["module_id"],
                "sha256": state["sha"],
                "verdict": verdict,
                "at": int(time.time()),
            },
            separators=(",", ":"),
        )
        signature = self.signer.encode(
            self.signer.sign(self.signer.decode(self.get("sign_seed") or ""), b"FHeta-sign-v1\n" + payload.encode())
        )
        status, body = await self.api.send(
            "POST",
            f"admin/reviews/{review['id']}/signatures",
            json={"payload": payload, "signature": signature, "reason": reason},
        )
        if status != 200 or not isinstance(body, dict):
            error = str((body or {}).get("detail") if isinstance(body, dict) else status)
            text = {
                "already_decided": self.strings["sign_decided"],
                "already_signed": self.strings["sign_twice"],
                "reason_required": self.strings["sign_empty"],
            }.get(error) or self.strings["sign_failed"].format(error=utils.escape_html(error))
            return f"{self.ui.emoji('error')} <b>{text}</b>", error == "already_signed"
        icon = (
            '<tg-emoji emoji-id="6019175208240289774">✅</tg-emoji>'
            if verdict == "accept"
            else '<tg-emoji emoji-id="5807692706507399432">❌</tg-emoji>'
        )
        text = f"{icon} <b>{self.strings['sign_signed' if verdict == 'accept' else 'sign_rejected'].format(name=self.heading(review))}</b>"
        if reason:
            text += f"\n\n{self.ui.emoji('description')} <b>{self.strings['sign_yours' if verdict == 'accept' else 'sign_cause']}:</b> <code>{utils.escape_html(reason)}</code>"
        return text, True

    async def put(self, event: Any, text: str, buttons: list[list[dict[str, Any]]], banner: str | None) -> None:
        if self.platform() in ("hikka", "mcub"):
            await self.edit(event, text, buttons, banner)
            return
        markup = self.inline.generate_markup(buttons)
        if not hasattr(self.inline.bot, "edit_message"):
            await self.inline.bot.edit_message_text(
                text,
                inline_message_id=base64.urlsafe_b64encode(bytes(event.msg_id)[4:]).decode().rstrip("="),
                parse_mode="HTML",
                reply_markup=markup,
                link_preview_options={"url": banner, "show_above_text": True} if banner else {"is_disabled": True},
            )
            return
        await self.inline.bot.edit_message(
            event.msg_id,
            None,
            text,
            parse_mode="HTML",
            buttons=markup,
            link_preview=banner is not None,
            invert_media=banner is not None,
        )

    async def answer(self, callback: Any, text: str | None = None, alert: bool = False) -> None:
        if hasattr(callback, "answer"):
            await callback.answer(text=text or "", show_alert=alert)

    def banner(self, text: str, data: dict[str, Any]) -> str:
        banner = data.get("banner")
        return f'<a href="{banner}">&#8204;</a>' + text if banner and banner not in text else text

    def markup(self, buttons: list[list[dict[str, Any]]]) -> Any:
        if self.platform() != "hikka":
            return self.inline.generate_markup(buttons)
        ready = self.inline.generate_markup(self.plain(buttons))
        built = ready.to_python() if hasattr(ready, "to_python") else ready.model_dump(exclude_none=True)
        for row_index, row in enumerate(buttons):
            for index, button in enumerate(row):
                if "copy" in button:
                    built["inline_keyboard"][row_index][index] = {
                        "text": button["text"],
                        "copy_text": {"text": button["copy"]},
                    }
        return built

    def plain(self, buttons: list[list[dict[str, Any]]]) -> list[list[dict[str, Any]]]:
        return [
            [{"text": button["text"], "data": "fheta"} if "copy" in button else button for button in row]
            for row in buttons
        ]

    def client_html(self, text: str) -> str:
        if self.platform() != "hikka":
            return text
        return re.sub(r'<tg-emoji emoji-id="(\d+)">(.*?)</tg-emoji>', r"<emoji document_id=\1>\2</emoji>", text)

    def remember(self, entry: dict[str, Any]) -> str:
        key = uuid.uuid4().hex[:8]
        while len(self.cache) >= 100:
            self.cache.pop(next(iter(self.cache)))
        self.cache[key] = entry
        return key

    async def stub(self, event: Any, result: dict[str, str]) -> Any:
        if self.platform() == "mcub":
            key = f"fh_{uuid.uuid4().hex[:8]}_0"
            return [
                await self.mcub.article(
                    event, key, result["title"], result["description"], result["thumb"], result["message"], []
                )
            ]
        if self.platform() != "hikka":
            return result
        await event.answer(
            [
                {
                    "type": "article",
                    "id": f"fh_{self.remember({'text': result['message']})}_0",
                    "title": result["title"],
                    "description": result["description"],
                    "thumbnail_url": result["thumb"],
                    "input_message_content": {"message_text": result["message"], "parse_mode": "HTML"},
                    "reply_markup": {"inline_keyboard": [[{"text": "🪐", "callback_data": "fheta"}]]},
                }
            ],
            cache_time=0,
        )
        return None

    async def edit(
        self, target: Any, text: str, buttons: list[list[dict[str, Any]]], banner: str | None = None
    ) -> None:
        if self.platform() == "mcub":
            await self.mcub.edit(target, text, buttons, banner)
            return
        if self.platform() == "hikka":
            inline_id = getattr(target, "inline_message_id", None)
            message = getattr(target, "message", None)
            aiohttp = importlib.import_module("aiohttp")
            session = await self.api.connect()
            with contextlib.suppress(asyncio.TimeoutError, aiohttp.ClientError):
                async with session.post(
                    f"https://api.telegram.org/bot{getattr(self.inline, '_token', None) or self.inline.bot.token}/editMessageText",
                    json={
                        **(
                            {"inline_message_id": inline_id}
                            if inline_id
                            else {"chat_id": message.chat.id, "message_id": message.message_id}
                        ),
                        "text": text,
                        "parse_mode": "HTML",
                        "reply_markup": self.markup(buttons) if buttons else {"inline_keyboard": []},
                        "link_preview_options": {"url": banner, "show_above_text": True}
                        if banner
                        else {"is_disabled": True},
                    },
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as response:
                    await response.read()
            return
        if not hasattr(self.inline.bot, "edit_message"):
            await target.edit(
                text,
                reply_markup=buttons,
                link_preview_options={"url": banner, "show_above_text": True} if banner else {"is_disabled": True},
            )
            return
        inline_id = getattr(target, "inline_message_id", None)
        await self.inline.bot.edit_message(
            inline_id or target.chat_id,
            None if inline_id else target.message_id,
            text,
            parse_mode="HTML",
            buttons=self.inline.generate_markup(buttons),
            link_preview=banner is not None,
            invert_media=banner is not None,
        )

    async def chosen(self, event: Any) -> None:
        parts = str(getattr(event, "result_id", None) or getattr(event, "id", "")).split("_")
        if len(parts) != 3 or parts[1] not in self.cache:
            return
        saved, index = self.cache[parts[1]], int(parts[2])
        if "ballot" in saved:
            return await self.cast(event, saved)
        if "text" in saved:
            return await self.edit(event, saved["text"], [])
        if index >= len(saved["mods"]):
            return
        data = saved["mods"][index]
        await self.put(
            event,
            self.banner(self.ui.format(data), data),
            self.ui.buttons(0, [data], saved["query"]),
            data.get("banner"),
        )

    def watch(self) -> None:
        client = getattr(self.inline, "_bot_client", None)
        if client is None or client is getattr(self, "_chosen_client", None):
            return
        if getattr(self, "_chosen_client", None) is not None:
            self._chosen_client.remove_event_handler(self.chosen_raw)
        client.add_event_handler(
            self.chosen_raw,
            self.tl(client, "events").Raw(types=self.tl(client, "tl.types").UpdateBotInlineSend),
        )
        self._chosen_client = client

    async def chosen_raw(self, event: Any) -> None:
        if str(getattr(event, "id", "")).startswith("fh_") and getattr(event, "msg_id", None) is not None:
            await self.chosen(event)

    async def show(self, callback: Any, index: int, modules: list[dict[str, Any]], query: str) -> None:
        await self.answer(callback)
        await self.edit(
            callback,
            f"{self.ui.emoji('modules_list')} <b>{self.strings['list']}</b>",
            self.ui.pagination(modules, query, index // 8, index),
        )

    async def page(self, callback: Any, page: int, modules: list[dict[str, Any]], query: str, current: int) -> None:
        await self.answer(callback)
        await self.edit(
            callback,
            f"{self.ui.emoji('modules_list')} <b>{self.strings['list']}</b>",
            self.ui.pagination(modules, query, page, current),
        )

    async def navigate(self, callback: Any, index: int, modules: list[dict[str, Any]], query: str) -> None:
        await self.answer(callback)
        if 0 <= index < len(modules):
            data = modules[index]
            await self.edit(
                callback,
                self.banner(self.ui.format(data), data),
                self.ui.buttons(index, modules, query),
                data.get("banner"),
            )

    async def rate(self, callback: Any, action: str, index: int, modules: list[dict[str, Any]], query: str) -> None:
        data = modules[index]
        collection = data.get("kind") == "collection"
        path = f"{'collections' if collection else 'modules'}/{data['id']}"
        current = await self.api.call("GET", path if collection else f"{path}/rating")
        if current is None:
            return await self.answer(callback, self.strings["error"], True)
        if current.get("my_vote") == action:
            stats, key = await self.api.call("DELETE", f"{path}/rating"), "deleted"
        else:
            stats = await self.api.call("PUT", f"{path}/rating", json={"vote": action})
            key = "changed" if current.get("my_vote") else "added"
        if stats is None:
            return await self.answer(callback, self.strings["error"], True)
        data.update(likes=stats["likes"], dislikes=stats["dislikes"])
        await self.edit(
            callback,
            self.banner(self.ui.format(data), data),
            self.ui.buttons(index, modules, query),
            data.get("banner"),
        )
        await self.answer(callback, self.strings[key], True)

    async def install(self, callback: Any, index: int, modules: list[dict[str, Any]], query: str) -> None:
        data = modules[index]
        if data.get("kind") != "collection":
            result, _ = await self.fetch(data["id"])
            if result == "success":
                await self.api.call("POST", "me/installs", json={"module_id": data["id"], "done": True})
            return await self.answer(callback, self.strings[{"requirements": "dependency"}.get(result, result)], True)
        if data["id"] in self.installing:
            return await self.answer(callback)
        self.installing.add(data["id"])
        items = data.get("modules") or []
        done = 0
        try:
            for item in items:
                if (await self.fetch(item["id"]))[0] == "success":
                    done += 1
                    await self.api.call("POST", "me/installs", json={"module_id": item["id"], "done": True})
        finally:
            self.installing.discard(data["id"])
        await self.answer(
            callback,
            f"{'✔' if done == len(items) else '✘'} " + self.strings["installedall"].format(done=done, total=len(items)),
            True,
        )

    async def search(self, query: str) -> list[dict[str, Any]] | None:
        found = await self.api.call(
            "GET",
            "search",
            params={
                "query": query,
                "userbot": self.platform(),
            },
        )
        if not found:
            return None
        items = [
            {**item, "kind": "collection", "banner": item.get("avatar")} for item in found.get("collections", [])
        ] + found.get("results", [])
        return items or None

    @loader.inline_handler(
        ru_doc="(запрос) - поиск модулей и коллекций.",
        ua_doc="(запит) - пошук модулів і колекцій.",
        kz_doc="(сұрау) - модульдер мен жинақтарды іздеу.",
        uz_doc="(so'rov) - modullar va to'plamlarni qidirish.",
        fr_doc="(requête) - rechercher des modules et des collections.",
        de_doc="(anfrage) - module und sammlungen suchen.",
        jp_doc="(クエリ) - モジュールとコレクションを検索します。",
    )
    async def fheta(self, event: Any) -> Any:
        """(query) - search modules and collections."""
        query = event.args
        if query.startswith(("sign ", "reject ")) and self.ballots:
            return await self.ballot(event, query)
        if not query:
            return await self.stub(
                event,
                {
                    "title": self.strings["prompt"],
                    "description": self.strings["hint"],
                    "message": f"{self.ui.emoji('error')} <b>{self.strings['noquery'].format(prefix=f'<code>@{self.inline.bot_username} ')}</code></b>",
                    "thumb": "https://raw.githubusercontent.com/Fixyres/FModules/refs/heads/main/assets/FHeta/magnifying_glass.png",
                },
            )
        if len(query) > 168:
            return await self.stub(
                event,
                {
                    "title": self.strings["toolong"],
                    "description": self.strings["retry"],
                    "message": f"{self.ui.emoji('warn')} <b>{self.strings['toolong']}</b>",
                    "thumb": "https://raw.githubusercontent.com/Fixyres/FModules/refs/heads/main/assets/FHeta/try_other_query.png",
                },
            )
        modules = await self.search(query)
        if not modules:
            return await self.stub(
                event,
                {
                    "title": self.strings["retry"],
                    "description": self.strings["hint"],
                    "message": f"{self.ui.emoji('error')} <b>{self.strings['notfound'].format(query=f'<code>{utils.escape_html(query)}</code>')}</b>",
                    "thumb": "https://raw.githubusercontent.com/Fixyres/FModules/refs/heads/main/assets/FHeta/try_other_query.png",
                },
            )
        key = self.remember({"query": query, "mods": modules[:50]})
        results = []
        for index, data in enumerate(modules[:50]):
            description = self.ui.text(data.get("description"))
            description = description[:250] + ("..." if len(description) > 250 else "")
            thumb = (
                data.get("icon")
                or data.get("avatar")
                or "https://raw.githubusercontent.com/Fixyres/FModules/refs/heads/main/assets/FHeta/empty_pic.png"
            )
            name = data.get("name") or ""
            if self.platform() == "mcub":
                text = self.banner(self.ui.format(data), data)
                buttons = self.ui.buttons(0, [data], query)
                results.append(
                    await self.mcub.article(
                        event, f"fh_{key}_{index}", name, description, thumb, text, buttons, data.get("banner")
                    )
                )
                continue
            if not hasattr(event, "builder"):
                self.watch()
                results.append(
                    {
                        "type": "article",
                        "id": f"fh_{key}_{index}",
                        "title": name,
                        "description": description,
                        "thumbnail_url": thumb,
                        "input_message_content": {"message_text": "🪐", "parse_mode": "HTML"},
                        "reply_markup": self.markup(self.ui.buttons(0, [data], query)),
                    }
                )
                continue
            results.append(
                await event.builder.article(
                    id=f"fh_{key}_{index}",
                    title=utils.escape_html(name),
                    description=utils.escape_html(description),
                    thumb=self.inline._web_document(thumb),
                    text="🪐",
                    parse_mode="HTML",
                    buttons=self.inline.generate_markup(self.ui.buttons(0, [data], query)),
                )
            )
        if self.platform() == "mcub":
            return results
        await event.answer(results, cache_time=0)

    @loader.command(
        ru_doc="(запрос) - поиск модулей и коллекций.",
        ua_doc="(запит) - пошук модулів і колекцій.",
        kz_doc="(сұрау) - модульдер мен жинақтарды іздеу.",
        uz_doc="(so'rov) - modullar va to'plamlarni qidirish.",
        fr_doc="(requête) - rechercher des modules et des collections.",
        de_doc="(anfrage) - module und sammlungen suchen.",
        jp_doc="(クエリ) - モジュールとコレクションを検索します。",
    )
    async def fhetacmd(self, message: Any) -> Any:
        """(query) - search modules and collections."""
        query = utils.get_args_raw(message)
        if not query:
            return await utils.answer(
                message,
                self.client_html(
                    f"{self.ui.emoji('error')} <b>{self.strings['noquery'].format(prefix=f'<code>{self.get_prefix()}')}</code></b>"
                ),
            )
        if len(query) > 168:
            return await utils.answer(
                message, self.client_html(f"{self.ui.emoji('warn')} <b>{self.strings['toolong']}</b>")
            )
        message = await utils.answer(
            message,
            self.client_html(
                f"{self.ui.emoji('search')} <b>{self.strings['search'].format(query=f'<code>{utils.escape_html(query)}</code>')}</b>"
            ),
        )
        modules = await self.search(query)
        if not modules:
            return await utils.answer(
                message,
                self.client_html(
                    f"{self.ui.emoji('error')} <b>{self.strings['notfound'].format(query=f'<code>{utils.escape_html(query)}</code>')}</b>"
                ),
            )
        data = modules[0]
        buttons = self.ui.buttons(0, modules, query)
        text = self.banner(self.ui.format(data), data)
        form = await self.inline.form(
            text,
            message,
            reply_markup=self.plain(buttons) if self.platform() == "hikka" else buttons,
            silent=True,
        )
        if self.platform() == "mcub":
            if not form:
                return await utils.answer(message, text)
            await message.delete()
        if form and (data.get("banner") or self.platform() in ("hikka", "mcub")):
            await asyncio.sleep(0.4)
            await self.edit(form, text, buttons, data.get("banner"))


class FHetaMCUB:
    def __init__(self, main: "FHeta") -> None:
        self.main = main

    def kernel(self) -> Any:
        return self.main.lookup("loader")._kernel

    def translate(self) -> None:
        lang = self.kernel().config.get("language", "ru")
        self.main.strings.external_strings = getattr(self.main, f"strings_{lang}", {})

    def expect(self, key: str) -> None:
        self.kernel().cache.set(f"inline_temp_{key}", {"handler": self.main.chosen}, ttl=600)

    async def article(
        self,
        event: Any,
        key: str,
        title: str,
        description: str,
        thumb: str | None,
        text: str,
        buttons: list[list[dict[str, Any]]],
        banner: str | None = None,
    ) -> Any:
        document = self.main.tl(self.main._client, "tl.types").InputWebDocument
        made = event._original_event.builder.article(
            id=key,
            title=title,
            description=description,
            text=text,
            parse_mode="html",
            thumb=document(url=thumb, size=0, mime_type="image/png", attributes=[]) if thumb else None,
            buttons=self.main.inline._to_telethon_buttons(buttons),
        )
        if inspect.isawaitable(made):
            made = await made
        if hasattr(made, "send_message"):
            made.send_message.no_webpage = not banner
            made.send_message.invert_media = bool(banner)
        else:
            made.input_message_content.link_preview_options = importlib.import_module(
                "aiogram.types"
            ).LinkPreviewOptions(is_disabled=not banner, url=banner, show_above_text=bool(banner))
        return made

    def spot(self, target: Any) -> Any:
        client = self.main._client
        tl = self.main.tl(client, "tl.types")
        call = getattr(target, "original_call", None)
        for item in (target, call, getattr(call, "query", None), getattr(call, "_q", None)):
            for name in ("inline_message_id", "msg_id", "message_id"):
                value = getattr(item, name, None)
                if hasattr(value, "dc_id"):
                    return value
                if not isinstance(value, str) or not value:
                    continue
                if ":" in value:
                    parts = [int(part) for part in value.split(":")]
                    kind = tl.InputBotInlineMessageID64 if len(parts) == 4 else tl.InputBotInlineMessageID
                    return kind(*parts)
                raw = self.main.signer.decode(value)
                kind = tl.InputBotInlineMessageID64 if len(raw) == 24 else tl.InputBotInlineMessageID
                return kind.from_reader(self.main.tl(client, "extensions").BinaryReader(raw))
        return None

    async def edit(self, target: Any, text: str, buttons: list[list[dict[str, Any]]], banner: str | None) -> None:
        spot = self.spot(target)
        if spot is not None:
            await self.main.inline.bot.edit_message(
                spot,
                None,
                text,
                parse_mode="html",
                buttons=self.main.inline._to_telethon_buttons(buttons),
                link_preview=banner is not None,
                invert_media=banner is not None,
            )

    def described(self) -> list[tuple[str, dict[str, str | None]]]:
        kernel = self.kernel()
        found = []
        for key, mod in list(kernel.loaded_modules.items()):
            if mod is self.main:
                continue
            name = sha = None
            with contextlib.suppress(Exception):
                name = str(mod.strings["name"])
            with contextlib.suppress(Exception):
                sha = hashlib.sha256(Path(kernel._loader.get_module_path(key)).read_bytes()).hexdigest()
            link = kernel._module_sources.get(key)
            origin = str((link.get("url") if isinstance(link, dict) else link) or "")
            found.append((key, {"name": name or key, "origin": origin[:2000], "sha256": sha}))
        return found

    async def stop(self, key: str) -> None:
        kernel = self.kernel()
        commands = [name for name, owner in kernel.command_owners.items() if owner == key]
        await kernel.unregister_module_commands(key)
        if getattr(kernel.loaded_modules.get(key), "_hikka_compat", False):
            package = importlib.import_module("core.lib.loader.hikka_compat.fake_package")
            await package.unload_hikka_module(kernel, key)
        else:
            kernel._loader.remove_module_aliases(key, commands)
        kernel.loaded_modules.pop(key, None)
        for name in [name for name in sys.modules if name == key or name.startswith(f"{key}.")]:
            sys.modules.pop(name)

    async def uninstall(self, key: str) -> None:
        kernel = self.kernel()
        path = Path(kernel._loader.get_module_path(key))
        await self.stop(key)
        if path.name == "__init__.py":
            shutil.rmtree(path.parent)
        else:
            path.unlink(missing_ok=True)
        kernel._module_sources.pop(key, None)
        await kernel.save_module_sources()

    async def install(self, source: bytes, module_id: str, sha: str) -> tuple[str, list[str]]:
        kernel = self.kernel()
        manager = kernel._loader
        code = source.decode()
        meta = await kernel.get_module_metadata(code)
        name = manager._sanitize_module_name(
            manager._parse_module_name_from_code(code) or meta.get("name") or meta.get("class_name") or module_id
        )
        same = {type(mod).__name__: key for key, mod in kernel.loaded_modules.items() if mod is not self.main}
        name = same.get(meta.get("class_name"), name)
        if name in kernel.system_modules:
            return "overwrite", []
        try:
            await manager.pre_install_requirements(code, name)
        except Exception:
            return "requirements", sorted(manager.parse_requires(code))[:50]
        path = Path(manager.get_user_module_install_path(name))
        backup = path.read_bytes() if path.exists() else None
        if name in kernel.loaded_modules:
            await self.stop(name)
        path.write_bytes(source)
        try:
            done, reason = (await manager.load_module_from_file(str(path), name, False))[:2]
        except Exception as error:
            done, reason = False, error
        if done:
            link = f"https://api.fixyres.com/v1/modules/{module_id}/source?revision={sha}"
            kernel._module_sources[name] = {"url": link}
            await kernel.save_module_sources()
            return "success", []
        logging.error("FHeta could not load %s: %s", module_id, reason)
        path.unlink(missing_ok=True)
        if backup is not None:
            path.write_bytes(backup)
            with contextlib.suppress(Exception):
                await manager.load_module_from_file(str(path), name, False)
        return "overwrite" if getattr(reason, "conflict_type", None) == "system" else "error", []


class FHetaCurve(FHetaSign):
    def __init__(self) -> None:
        self.prime = 2**255 - 19
        self.order = 2**252 + 27742317777372353535851937790883648493
        self.edge = -121665 * pow(121666, -1, self.prime) % self.prime
        self.base = self.point((4 * pow(5, -1, self.prime) % self.prime).to_bytes(32, "little"))

    def point(self, raw: bytes) -> tuple[int, int, int, int]:
        packed = int.from_bytes(raw, "little")
        y, odd = packed & (1 << 255) - 1, packed >> 255
        square = (y * y - 1) * pow(self.edge * y * y + 1, -1, self.prime) % self.prime
        x = pow(square, (self.prime + 3) // 8, self.prime)
        if x * x % self.prime != square:
            x = x * pow(2, (self.prime - 1) // 4, self.prime) % self.prime
        if len(raw) != 32 or y >= self.prime or x * x % self.prime != square or odd and not x:
            raise ValueError
        if x & 1 != odd:
            x = self.prime - x
        return x, y, 1, x * y % self.prime

    def add(self, one: tuple[int, int, int, int], two: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
        a = (one[1] - one[0]) * (two[1] - two[0]) % self.prime
        b = (one[1] + one[0]) * (two[1] + two[0]) % self.prime
        c = 2 * one[3] * two[3] * self.edge % self.prime
        d = 2 * one[2] * two[2] % self.prime
        e, f, g, h = b - a, d - c, d + c, b + a
        return e * f % self.prime, g * h % self.prime, f * g % self.prime, e * h % self.prime

    def times(self, number: int, point: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
        total = (0, 1, 1, 0)
        while number:
            if number & 1:
                total = self.add(total, point)
            point = self.add(point, point)
            number >>= 1
        return total

    def pack(self, point: tuple[int, int, int, int]) -> bytes:
        turn = pow(point[2], -1, self.prime)
        x, y = point[0] * turn % self.prime, point[1] * turn % self.prime
        return (y | (x & 1) << 255).to_bytes(32, "little")

    def digest(self, *parts: bytes) -> int:
        return int.from_bytes(hashlib.sha512(b"".join(parts)).digest(), "little") % self.order

    def split(self, seed: bytes) -> tuple[int, bytes]:
        if len(seed) != 32:
            raise ValueError
        raw = hashlib.sha512(seed).digest()
        return int.from_bytes(raw[:32], "little") & (1 << 254) - 8 | 1 << 254, raw[32:]

    def public(self, seed: bytes) -> bytes:
        return self.pack(self.times(self.split(seed)[0], self.base))

    def sign(self, seed: bytes, message: bytes) -> bytes:
        number, prefix = self.split(seed)
        nonce = self.digest(prefix, message)
        head = self.pack(self.times(nonce, self.base))
        tail = (nonce + self.digest(head, self.public(seed), message) * number) % self.order
        return head + tail.to_bytes(32, "little")

    def verify(self, public: bytes, message: bytes, signature: bytes) -> bool:
        tail = int.from_bytes(signature[32:], "little")
        if len(signature) != 64 or tail >= self.order:
            return False
        try:
            x, y, z, t = self.point(public)
        except ValueError:
            return False
        back = self.times(self.digest(signature[:32], public, message), (-x % self.prime, y, z, -t % self.prime))
        return self.pack(self.add(self.times(tail, self.base), back)) == signature[:32]


class FHetaNet(FHetaAPI):
    async def send(
        self, method: str, path: str, timeout: float = 10, retry: bool = True, raw: bool = False, **kwargs: Any
    ) -> tuple[int, Any]:
        request = {
            "url": f"https://api.fixyres.com/v1/{path}",
            "method": method,
            "headers": self.headers(),
            "params": kwargs.get("params"),
            "data": kwargs.get("json"),
            "timeout": timeout,
            "binary": True,
            "max_bytes": 33554432,
        }
        try:
            answer = self.main.cap("net", **{key: value for key, value in request.items() if value is not None})
            if answer["status"] == 401 and retry and await self.main.refresh_token():
                return await self.send(method, path, timeout, False, raw, **kwargs)
            if answer["status"] == 204:
                return 204, {}
            body = base64.b64decode(answer["body"])
            return (0, None) if answer["truncated"] else (answer["status"], body if raw else json.loads(body))
        except (OSError, RuntimeError, ValueError, TypeError):
            return 0, None


class FHetaHotaru:
    gate = threading.Lock()

    def __init__(self, ctx: Any = None) -> None:
        self.ctx = ctx
        host = self.get("host", {"lang": "en", "prefix": "."})
        if ctx is not None and host != (now := {"lang": ctx.i18n.language, "prefix": self.cap("$sys", op="prefix")}):
            self.set("host", host := now)
        self.host = host
        self.strings = {**FHeta.strings, **getattr(FHeta, f"strings_{host['lang']}", {})}
        self.config = {
            "theme": self.get("theme", "default"),
            "install_via_fheta": self.get("install_via_fheta", True),
        }
        self.inline = types.SimpleNamespace(bot_username=self.get("bot"))
        self.token = self.get("token")
        self.userbot = self.get("userbot") or uuid.uuid4().hex
        self.synced = self.get("synced", {})
        self.installing = set()
        self.ballots = {}
        self.signer = FHetaCurve()
        self.api = FHetaNet(self)
        self.ui = FHetaUI(self)
        self.found = {}
        self.reply = {}
        self.reviewed = False
        self.inside = False
        self.form = None

    def cap(self, name: str, **payload: Any) -> Any:
        return globals()["cap"](name, payload)

    def mt(self, method: str, **kwargs: Any) -> Any:
        return self.cap("mt", method=method, kwargs=kwargs)

    def get(self, key: str, default: Any = None) -> Any:
        value = self.cap("state", op="get", key=key)
        return default if value is None else value

    def set(self, key: str, value: Any) -> None:
        self.cap("state", op="set", key=key, value=value)

    def platform(self) -> str:
        return "hotaru"

    def get_prefix(self) -> str:
        return self.host["prefix"]

    def alive(self) -> bool:
        return True

    async def refresh_token(self) -> bool:
        with self.gate:
            stale, self.token = self.token, self.get("token")
            if self.token and self.token != stale:
                return True
            if time.time() - self.get("asked", 0) < 300:
                return False
            self.set("asked", time.time())
            try:
                last = max((item["id"] for item in self.talk(0)), default=0)
                self.mt("messages.sendMessage", peer="@FHeta_app", message="/token", random_id=secrets.randbits(63))
                for _ in range(20):
                    await asyncio.sleep(0.5)
                    for item in self.talk(last):
                        value = str(item.get("message") or "").strip()
                        if value.startswith("fh_") and not item.get("out"):
                            self.token = value
                            self.set("token", value)
                            return True
            except (OSError, RuntimeError, ValueError, TypeError, KeyError):
                logging.exception("FHeta could not get a token")
            return False

    def history(self, peer: Any, **bounds: int) -> dict[str, Any]:
        empty = dict.fromkeys(("offset_id", "offset_date", "add_offset", "max_id", "min_id", "hash"), 0)
        return self.mt("messages.getHistory", peer=peer, **{"limit": 5, **empty, **bounds})

    def talk(self, last: int) -> list[dict[str, Any]]:
        found = self.history("@FHeta_app", min_id=last)
        return [item for item in found["messages"] if item.get("id", 0) > last]

    async def greet(self) -> None:
        with contextlib.suppress(OSError, RuntimeError, ValueError, TypeError):
            self.mt("contacts.unblock", id="@FHeta_app")
        if not self.get("userbot"):
            self.set("userbot", self.userbot)
            with contextlib.suppress(OSError, RuntimeError, ValueError, TypeError):
                self.mt(
                    "account.updateNotifySettings",
                    peer={"_": "inputNotifyPeer", "peer": "@FHeta_app"},
                    settings={"_": "inputPeerNotifySettings", "silent": True, "mute_until": 2147483647},
                )
                self.mt(
                    "folders.editPeerFolders",
                    folder_peers=[{"_": "inputFolderPeer", "peer": "@FHeta_app", "folder_id": 1}],
                )

    async def push(self, path: str, value: dict[str, Any]) -> None:
        before = self.synced.get(path)
        await super().push(path, value)
        if self.synced.get(path) != before:
            self.set("synced", self.synced)

    async def turn(self) -> None:
        if not self.get("awake"):
            await self.greet()
            self.set("awake", True)
        if not self.token:
            await self.refresh_token()
        if self.token and time.time() - self.get("checked", 0) > 300 and await self.enroll():
            self.set("checked", time.time())
        await self.sync()

    async def tell(self, text: str) -> None:
        self.mt("messages.sendMessage", peer="me", message=text, random_id=secrets.randbits(63))

    def builtin(self, item: dict[str, Any]) -> bool:
        return "/constellations/" in str(item["path"])

    def described(self) -> list[tuple[str, dict[str, str | None]]]:
        links = self.get("links", {})
        return [
            (
                item["module_id"],
                {
                    "name": item["module_id"],
                    "origin": f"https://api.fixyres.com/v1/modules/{links[item['module_id']]}/source"
                    if item["module_id"] in links
                    else "",
                    "sha256": item["digest"],
                },
            )
            for item in self.cap("modules", op="list")
            if item["active"] and item["module_id"] != "fheta" and not self.builtin(item)
        ]

    async def remove(self, mod: str) -> None:
        self.cap("modules", op="unload", module_id=mod)

    async def load_source(self, source: bytes, module_id: str, sha: str) -> tuple[str, list[str]]:
        packed = source.startswith(b"(\xb5/\xfd")
        body = {"package": base64.b64encode(source).decode()} if packed else {"text": source.decode()}
        try:
            done = self.cap("modules", op="load", edit=self.inside, **body)
        except (OSError, RuntimeError, ValueError, TypeError) as error:
            logging.exception("FHeta could not load %s", module_id)
            kernel = [item["module_id"] for item in self.cap("modules", op="list") if self.builtin(item)]
            if "is reserved" in str(error) or set(kernel) & set(re.findall(r"[\w-]+", str(error))):
                return "overwrite", []
            return "requirements" if re.search("DependencyError|ActivationError", str(error)) else "error", []
        self.reviewed = True
        if done["action"] not in ("loaded", "updated", "reloaded"):
            return "cancelled" if self.inside and done["action"] == "cancelled" else "error", []
        self.set("links", {**self.get("links", {}), done["module_id"]: module_id})
        return "success", []

    def remember(self, entry: dict[str, Any]) -> str:
        key = uuid.uuid4().hex[:8]
        recent = [*self.get("recent", []), key]
        for old in recent[:-20]:
            self.cap("state", op="delete", key=f"found:{old}")
        self.set("recent", recent[-20:])
        self.set(f"found:{key}", entry)
        self.found = {**entry, "key": key}
        return key

    def rows(self, buttons: list[list[dict[str, Any]]]) -> list[list[dict[str, Any]]]:
        ready = []
        for row in buttons:
            line = []
            for button in row:
                item = {"text": button["text"]}
                if "copy" in button:
                    item["copy_text"] = button["copy"]
                elif "url" in button:
                    item["url"] = button["url"]
                else:
                    values = [
                        next((f"${name}" for name in ("mods", "query") if value is self.found.get(name)), value)
                        for value in button["args"]
                    ]
                    item.update(
                        k="input" if "hint" in button else "go",
                        p=button.get("hint", ""),
                        m="fheta",
                        f="screen_fheta",
                        a={"key": self.found.get("key"), "name": button["callback"].__name__, "args": values},
                    )
                line.append(item)
            ready.append(line)
        return ready

    def banner(self, text: str, data: dict[str, Any]) -> str:
        return text

    async def answer(self, callback: Any, text: str | None = None, alert: bool = False) -> None:
        if text:
            self.reply.update(toast=text, alert=alert)

    def tight(self, text: str) -> str:
        text = re.sub(r"\n+(.+)\n<blockquote expandable>", r"<footer>\n\1</footer><blockquote expandable>", text)
        return re.sub(r"</blockquote>\n+", "</blockquote>", text)

    async def edit(
        self, target: Any, text: str, buttons: list[list[dict[str, Any]]], banner: str | None = None
    ) -> None:
        link = re.sub(r"/([a-z])([a-z]*\.(?:png|mp4))$", lambda name: f"/%{ord(name[1]):02X}{name[2]}", banner or "")
        picture = f'<img src="{utils.escape_html(link).replace("&amp;", "&")}"/>\n' if link else ""
        self.reply.update(text=self.tight(text), rows=self.rows(buttons), banner=picture, rich=True)
        if self.form is not None:
            await self.ctx.screens.show({**self.reply, "form_id": self.form, "op": "edit"})

    async def install(self, callback: Any, index: int, modules: list[dict[str, Any]], query: str) -> None:
        self.strings["cancelled"] = ""
        await super().install(callback, index, modules, query)
        await self.navigate(callback, index, modules, query)
        if self.reviewed and self.reply.get("toast"):
            self.reply["notice"] = f"<b>{utils.escape_html(self.reply['toast'])}</b>\n"

    async def press(self, nav: Any) -> Any:
        found = self.get(f"found:{nav.arg('key')}")
        if found is None:
            return self.strings["retry"]
        self.found = {**found, "key": nav.arg("key")}
        self.inside = True
        values = [self.found[value[1:]] if value in ("$mods", "$query") else value for value in nav.arg("args")]
        if nav.is_input:
            values.append(nav.text)
        await getattr(self, nav.arg("name"))(nav, *values)
        if nav.arg("name") == "rate":
            self.set(f"found:{nav.arg('key')}", self.found)
        if "text" in self.reply:
            return self.reply
        if self.reply:
            await nav.answer(self.reply["toast"], alert=self.reply["alert"])
        return None

    def scout(self) -> None:
        with contextlib.suppress(OSError, RuntimeError, ValueError, TypeError, KeyError):
            found = self.history(self.ctx.chat_id)
            saved = self.ctx.chat_id == self.ctx.message.from_id
            bots = {item.get("via_bot_id") for item in found["messages"] if saved or item.get("out")}
            name = next((user.get("username") for user in found["users"] if user.get("id") in bots), None)
            if name:
                self.inline.bot_username = name
                self.set("bot", name)

    async def command(self, query: str) -> Any:
        if not query:
            shown = self.strings["noquery"].format(prefix=f"<code>{utils.escape_html(self.get_prefix())}")
            return await self.ctx.respond(f"{self.ui.emoji('error')} <b>{shown}</code></b>")
        if len(query) > 168:
            return await self.ctx.respond(f"{self.ui.emoji('warn')} <b>{self.strings['toolong']}</b>")
        if query == "sign" and await self.reviews():
            return None
        shown = f"<code>{utils.escape_html(query)}</code>"
        searching = f"{self.ui.emoji('search')} <b>{self.strings['search'].format(query=shown)}</b>"
        self.form = await self.ctx.screens.show({"text": searching, "rows": [], "rich": True})
        if not self.inline.bot_username:
            self.scout()
        modules = await self.search(query)
        if not modules:
            await self.edit(None, f"{self.ui.emoji('error')} <b>{self.strings['notfound'].format(query=shown)}</b>", [])
            return None
        self.remember({"query": query, "mods": modules})
        await self.navigate(None, 0, self.found["mods"], self.found["query"])
        return None

    async def arm(self) -> None:
        number = self.ctx.message_id
        found = self.history(self.ctx.chat_id, offset_id=number + 1, limit=1)["messages"]
        sent = next((item for item in found if item.get("id") == number), {})
        if not sent.get("via_bot_id") or sent.get("fwd_from"):
            return
        rows = (sent.get("reply_markup") or {}).get("rows") or []
        line = [button.get("type", button) for row in rows for button in row["buttons"]]
        query = next((button["copy_text"] for button in line if button.get("copy_text")), None)
        links = [str(button.get("url") or "").partition("https://t.me/FHeta_app?startapp=")[2] for button in line]
        if not query or not any(links) or any(button.get("data") for button in line):
            return
        for data in await self.search(query) or []:
            if f"{data.get('kind', 'module')}_{data['id']}" in links:
                self.remember({"query": query, "mods": [data]})
                await self.navigate(None, 0, self.found["mods"], self.found["query"])
                await self.ctx.screens.show(self.reply)
                break

    async def pictures(self, links: list[str]) -> dict[str, float]:
        now = time.time()
        ready = {link: stamp for link, stamp in self.get("pictures", {}).items() if now - stamp < 3600}
        for pause in (0, 1.5):
            missing = [link for link in dict.fromkeys(links) if link not in ready]
            if not missing:
                break
            await asyncio.sleep(pause)
            for link in missing:
                with contextlib.suppress(OSError, RuntimeError, ValueError, TypeError, KeyError):
                    if self.mt("messages.getWebPagePreview", message=link)["media"]["webpage"].get("photo"):
                        ready[link] = now
        self.set("pictures", ready)
        return ready

    async def offer(self, query: str) -> list[dict[str, Any]]:
        art = "https://raw.githubusercontent.com/Fixyres/FModules/refs/heads/main/assets/FHeta"
        shown = f"<code>{utils.escape_html(query)}</code>"
        modules = await self.search(query) if 0 < len(query) <= 168 else None
        if modules:
            ready = await self.pictures([data["banner"] for data in modules[:50] if data.get("banner")])
            self.set("offered", time.time())
            return [
                self.card_of(
                    data.get("name") or "",
                    self.ui.text(data.get("description"))[:250],
                    data.get("icon") or data.get("avatar") or f"{art}/empty_pic.png",
                    self.ui.format(data),
                    [button for button in self.ui.buttons(0, [data], query)[0] if "callback" not in button],
                    data["banner"] if data.get("banner") in ready else None,
                )
                for data in modules[:50]
            ]
        if not query:
            bot = f"@{self.inline.bot_username} " if self.inline.bot_username else self.get_prefix()
            text = self.strings["noquery"].format(prefix=f"<code>{utils.escape_html(bot)}")
            text = f"{self.ui.emoji('error')} <b>{text}</code></b>"
            return [self.card_of(self.strings["prompt"], self.strings["hint"], f"{art}/magnifying_glass.png", text)]
        if len(query) > 168:
            text = f"{self.ui.emoji('warn')} <b>{self.strings['toolong']}</b>"
            return [self.card_of(self.strings["toolong"], self.strings["retry"], f"{art}/try_other_query.png", text)]
        text = f"{self.ui.emoji('error')} <b>{self.strings['notfound'].format(query=shown)}</b>"
        return [self.card_of(self.strings["retry"], self.strings["hint"], f"{art}/try_other_query.png", text)]

    def card_of(
        self,
        title: str,
        description: str,
        thumb: str,
        text: str,
        buttons: list[dict[str, Any]] | None = None,
        banner: str | None = None,
    ) -> dict[str, Any]:
        line = [
            {"text": button["text"], "copy_text": button["copy"]} if "copy" in button else button
            for button in buttons or []
        ]
        picture = f'<img src="{utils.escape_html(banner)}"/>' if banner else ""
        page = picture + self.tight(text).replace("\n", "<br>")
        return {
            "type": "article",
            "id": secrets.token_hex(8),
            "title": title,
            "description": description,
            "thumbnail_url": thumb,
            "message": text,
            "input_message_content": {"rich_message": {"_": "inputRichMessageHTML", "html": page}},
            **({"reply_markup": {"inline_keyboard": [line]}} if line else {}),
        }

    async def reviews(self) -> bool:
        if not self.token or not await self.enroll() or not self.admin:
            return False
        found = await self.api.call("GET", "admin/sign/inbox") or []
        for review in found:
            waiting = f"{self.ui.emoji('search')} <b>...</b>"
            self.form = await self.ctx.screens.show({"text": waiting, "rows": [], "rich": True})
            await self.present(review)
        return bool(found)

    async def post(self, state: dict[str, Any], text: str, buttons: list[list[dict[str, Any]]]) -> None:
        self.remember({"mods": state, "query": ""})
        votes = [
            {"text": self.strings["sign_accept"], "hint": self.strings["sign_note"], "callback": self.accept},
            {"text": self.strings["sign_reject"], "hint": self.strings["sign_reason"], "callback": self.decline},
        ]
        line = [{**vote, "args": (self.found["mods"],)} for vote in votes]
        buttons = [line, *buttons[1:]] if len(buttons) > 1 else buttons
        await self.edit(None, text, buttons, state["review"].get("banner"))

    async def accept(self, target: Any, state: dict[str, Any], reason: str) -> None:
        await self.settle(target, state, "accept", reason)

    async def decline(self, target: Any, state: dict[str, Any], reason: str) -> None:
        await self.settle(target, state, "reject", reason)

    async def settle(self, target: Any, state: dict[str, Any], verdict: str, reason: str) -> None:
        text, done = await self.vote(state, verdict, reason.strip()[:500] or None)
        buttons = [[self.app_button(state["review"])]]
        if done:
            await self.edit(target, text, buttons, state["review"].get("banner"))
        else:
            await self.post(state, f"{self.card(state['review'], state['sha'])}\n\n{text}", [[], *buttons])


class FHetaEthene:
    def __init__(self, module: Any) -> None:
        self.module = module
        super().__init__()

    @property
    def strings(self) -> dict[str, str]:
        names = ["strings" if lang == "en" else f"strings_{lang}" for lang in self.module.account.languages]
        return {**FHeta.strings, **next((getattr(FHeta, name) for name in names if hasattr(FHeta, name)), {})}

    @property
    def inline(self) -> Any:
        return self.module.inline

    @property
    def tg_id(self) -> int:
        return self.module.account.id

    @property
    def _client(self) -> Any:
        return self.module.client

    def make_config(self) -> Any:
        return self.module.config

    def platform(self) -> str:
        return "ethene"

    def get(self, key: str, default: Any = None) -> Any:
        return self.module.store.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self.module.store[key] = value

    def get_prefix(self) -> str:
        return self.module.account.prefix

    def alive(self) -> bool:
        return self.module.modules.get(self.module.meta.id) is self.module

    async def request_join(self, peer: str, reason: str) -> None:
        async def ask() -> None:
            while not self.inline.init_complete:
                await asyncio.sleep(5)
            self.set("joined", await self.module.ask_join(peer, reason))

        if self.get("joined") is None:
            self.module.spawn(ask())

    async def persist_install(self) -> None:
        return None

    def described(self) -> list[tuple[str, dict[str, str | None]]]:
        found = []
        for item in self.module.modules.all():
            if item.core or item.meta.id == self.module.meta.id:
                continue
            origin = str(item.record.get("url") or "")
            pinned = re.search(r"/source\?revision=([0-9a-f]{64})$", origin)
            sha = pinned[1] if pinned else None
            found.append((item.meta.id, {"name": item.meta.name, "origin": origin[:2000], "sha256": sha}))
        return found

    async def remove(self, mod: str) -> None:
        await self.module.account.loader.uninstall(mod)

    async def load_source(self, source: bytes, module_id: str, sha: str) -> tuple[str, list[str]]:
        try:
            archive = importlib.import_module("ataraxia.runtime.source")
            foreign = await asyncio.to_thread(importlib.import_module(".compat", __package__).wrap, source)
            package = await asyncio.to_thread(archive.read, archive.pack(foreign) if foreign else source)
            if package.meta.id == self.module.meta.id:
                return "overwrite", []
            confirm = getattr(self.module.modules.get("loader"), "_package_confirm", None)
            await self.module.account.loader.install(
                package,
                f"{'' if foreign else 'https://'}api.fixyres.com/v1/modules/{module_id}/source?revision={sha}",
                confirm=confirm(None) if confirm else None,
            )
        except Exception as error:
            logging.exception("FHeta could not load %s", module_id)
            reason = getattr(error, "reason", None)
            if reason in ("dependencies", "system_packages", "needs", "python", "no_package"):
                names = getattr(package.meta, reason, None) or [error.detail]
                return "requirements", [str(name)[:100] for name in names][:50]
            return "overwrite" if reason == "core_id" else "error", []
        return "success", []


def ethene() -> Any:
    api = importlib.import_module("ataraxia.api")
    base: Any = api.Module

    class Settings(api.Config):
        install_via_fheta = api.Option(
            True, lambda module: module.main.strings["install_via_fheta"], api.validators.Boolean()
        )
        theme = api.Option(
            "default", lambda module: module.main.strings["doctheme"], api.validators.Choice(list(FHeta.THEMES))
        )

        def __getitem__(self, name: str) -> Any:
            return getattr(self, name)

    class Ethene(base):
        config: Settings
        strings = {
            lang: {
                "_cls_doc": FHeta.__doc__ if lang == "en" else getattr(FHeta, f"strings_{lang}")["_cls_doc"],
                "_cmd_doc_fheta": FHeta.fhetacmd.docs.get(f"{lang}_doc", FHeta.fhetacmd.__doc__),
                "_ihandle_doc_fheta": FHeta.fheta.docs.get(f"{lang}_doc", FHeta.fheta.__doc__),
            }
            for lang in ("en", "ru", "ua", "kz", "uz", "fr", "de", "jp")
        }

        def __init__(self) -> None:
            self.main = type("FHeta", (FHetaEthene, FHeta), {})(self)

        async def on_install(self) -> None:
            if not self.store.get("userbot"):
                await self.main.on_dlmod(self.client, None)

        async def on_load(self) -> None:
            await self.main.client_ready(self.client, None)
            importlib.import_module(".compat", __package__).attach(self.meta.id)

        async def on_unload(self) -> None:
            importlib.import_module(".compat", __package__).detach()
            await self.main.on_unload()

        @api.command("fheta")
        async def find(self, message: Any, args: str) -> None:
            await self.main.fhetacmd(message)

        @api.inline_query("fheta")
        async def find_inline(self, query: Any) -> Any:
            return await self.main.fheta(query)

    return Ethene


async def rise_fheta(ctx: Any) -> None:
    for key in ("awake", "asked", "checked", "synced"):
        ctx.state.delete(key)


async def task_inbox(ctx: Any) -> None:
    await type("Hotaru", (FHetaHotaru, FHeta), {})(ctx).turn()


async def command_fheta(ctx: Any, invocation: Any) -> None:
    await type("Hotaru", (FHetaHotaru, FHeta), {})(ctx).command(invocation.raw_args.strip())


async def screen_fheta(ctx: Any, nav: Any) -> Any:
    return await type("Hotaru", (FHetaHotaru, FHeta), {})(ctx).press(nav)


async def watcher_sent(ctx: Any, event: Any) -> None:
    mine = ctx.message.out or ctx.chat_id == ctx.message.from_id
    if mine and time.time() - (ctx.state.get("offered") or 0) < 600:
        await type("Hotaru", (FHetaHotaru, FHeta), {})(ctx).arm()


async def inline_fheta(query: Any, args: Any) -> list[dict[str, Any]]:
    return await type("Hotaru", (FHetaHotaru, FHeta), {})().offer(query.query.strip().partition(" ")[2].strip())
