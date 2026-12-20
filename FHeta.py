from __future__ import annotations

__version__ = (9, 5, 2)

# meta developer: @NFModules
# meta pic: https://raw.githubusercontent.com/Fixyres/FModules/refs/heads/main/assets/FHeta/logo.png
# meta banner: https://raw.githubusercontent.com/Fixyres/FModules/refs/heads/main/assets/FHeta/logo.png
# scope: hikka_min 1.6.3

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
import importlib.util
import logging.handlers
import re
import sys
import uuid
from typing import Any
from urllib.parse import unquote

import aiohttp

try:
    import telethon
except ImportError:
    import hikkatl as telethon

from .. import loader, utils


class FHetaAPI:
    def __init__(self, main: FHeta) -> None:
        self.main = main
        self.session: aiohttp.ClientSession | None = None

    async def connect(self) -> aiohttp.ClientSession:
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session

    async def call(self, method: str, path: str, timeout: float = 10, retry: bool = True, **kwargs: Any) -> Any:
        session = await self.connect()
        try:
            async with session.request(
                method,
                f"https://api.fixyres.com/v1/{path}",
                headers={
                    "X-Userbot": self.main.userbot,
                    **({"Authorization": f"Bearer {self.main.token}"} if self.main.token else {}),
                },
                timeout=aiohttp.ClientTimeout(total=timeout),
                **kwargs,
            ) as response:
                if response.status == 401 and retry and await self.main.refresh_token():
                    return await self.call(method, path, timeout, False, **kwargs)
                if response.status == 204:
                    return {}
                if response.status < 300:
                    return await response.json()
                return None
        except (asyncio.TimeoutError, aiohttp.ClientError, ValueError):
            return None


class FHetaUI:
    def __init__(self, main: FHeta) -> None:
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
        text += self.render(data.get("commands") or [], "cmd", 3700 - len(re.sub(r"<[^>]+>", "", text)))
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
        more = "morecommands" if kind == "cmd" else "moreplaceholders"
        for index, item in enumerate(items):
            description = self.text(item.get("description"))
            description = utils.escape_html(description).split("\n")[0] if description else ""
            name = utils.escape_html(item.get("name") or "")
            if item.get("inline"):
                shown = f"@{self.main.inline.bot_username} {name}"
            elif kind == "ph":
                shown = f"{{{name}}}"
            else:
                shown = f"{self.main.get_prefix()}{name}"
            row = f"<code>{shown}</code> {description}".strip()
            extra = f"<i>{self.main.strings[more].format(remaining=len(items) - index)}</i>"
            if len(re.sub(r"<[^>]+>", "", "\n".join(lines + [row, extra]))) > limit and index > 0:
                lines.append(extra)
                break
            lines.append(row)
        title = "commands" if kind == "cmd" else "placeholders"
        return f"\n\n{self.emoji('command' if kind == 'cmd' else 'placeholder')} <b>{self.main.strings[title]}:</b>\n<blockquote expandable>{chr(10).join(lines)}</blockquote>"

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
        "doctheme": "Theme for emojis.",
        "channel": "This is the channel with all updates in FHeta!",
        "install_via_fheta": "Enable Install via FHeta?",
    }

    strings_ru = {
        "_cls_doc": "Модуль для поиска модулей и коллекций! Следите за всеми новостями FHeta в @NFHeta_Updates!",
        "lang": "ru",
        "author": "от",
        "description": "Описание",
        "commands": "Команды",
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
        "doctheme": "Тема для эмодзи.",
        "channel": "Это канал со всеми обновлениями в FHeta!",
        "install_via_fheta": "Включить Install via FHeta?",
    }

    strings_ua = {
        "_cls_doc": "Модуль для пошуку модулів і колекцій! Слідкуйте за всіма новинами FHeta в @NFHeta_Updates!",
        "lang": "ua",
        "author": "від",
        "description": "Опис",
        "commands": "Команды",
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
        "doctheme": "Тема для емодзі.",
        "channel": "Це канал з усіма оновленнями в FHeta!",
        "install_via_fheta": "Увімкнути Install via FHeta?",
    }

    strings_kz = {
        "_cls_doc": "Модульдер мен жинақтарды іздеу модулі! FHeta барлық жаңалықтарын @NFHeta_Updates арнасында қадағалаңыз!",
        "lang": "kz",
        "author": "авторы",
        "description": "Сипаттама",
        "commands": "Командалар",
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
        "doctheme": "Эмодзилер үшін тақырып.",
        "channel": "Бұл FHeta-дағы барлық жаңартулары бар арна!",
        "install_via_fheta": "Install via FHeta қосу керек пе?",
    }

    strings_uz = {
        "_cls_doc": "Modullar va to'plamlarni qidirish moduli! FHeta barcha yangilanishlarini @NFHeta_Updates kanalida kuzatib boring!",
        "lang": "uz",
        "author": "muallif",
        "description": "Tavsif",
        "commands": "Buyruqlar",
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
        "doctheme": "Emojilar uchun mavзу.",
        "channel": "Bu FHeta-dagi barcha yangilanishlari bo'lgan kanal!",
        "install_via_fheta": "Install via FHeta yoqilsinmi?",
    }

    strings_fr = {
        "_cls_doc": "Module de recherche de modules et de collections! Suivez toutes les actualités FHeta sur @NFHeta_Updates!",
        "lang": "fr",
        "author": "par",
        "description": "Description",
        "commands": "Commandes",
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
        "doctheme": "Thème pour les emojis.",
        "channel": "Voici le canal avec toutes les mises à jour dans FHeta!",
        "install_via_fheta": "Activer Install via FHeta ?",
    }

    strings_de = {
        "_cls_doc": "Modul zur Suche nach Modulen und Sammlungen! Verfolgen Sie alle FHeta-Neuigkeiten auf @NFHeta_Updates!",
        "lang": "de",
        "author": "von",
        "description": "Beschreibung",
        "commands": "Befehle",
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
        "doctheme": "Theма für эмодзи.",
        "channel": "Dies ist der Kanal mit allen Updates in FHeta!",
        "install_via_fheta": "Install via FHeta aktivieren?",
    }

    strings_jp = {
        "_cls_doc": "モジュールとコレクション検索用モジュール！@NFHeta_UpdatesでFHetaのすべてのニュースをフォローしてください！",
        "lang": "jp",
        "author": "作成者",
        "description": "説明",
        "commands": "コマンド",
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
        "doctheme": "絵文字のテーマ。",
        "channel": "これはFHetaのすべての更新を含むチャンネルです！",
        "install_via_fheta": "Install via FHetaを有効にしますか？",
    }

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
        self.synced_lang: str | None = None
        self.synced_userbot: dict[str, str | None] | None = None
        self.synced_modules: list[dict[str, str | None]] | None = None
        self.inbox_task: asyncio.Task | None = None
        self.installing: set[str] = set()
        self.token_lock = asyncio.Lock()
        self.load_lock = asyncio.Lock()
        self.config = loader.ModuleConfig(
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
        if importlib.util.find_spec("ataraxiatl"):
            return "ataraxia"
        return "hikka" if __name__.startswith("hikka.") else "heroku"

    def tl(self, client: Any, path: str) -> Any:
        root = next(
            (cls.__module__.split(".")[0] for cls in type(client).__mro__ if cls.__name__ == "TelegramClient"),
            telethon.__name__,
        )
        return importlib.import_module(f"{root}.{path}")

    async def on_unload(self) -> None:
        if self.inbox_task:
            self.inbox_task.cancel()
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

    async def client_ready(self, client: telethon.TelegramClient, _database: loader.Database) -> None:
        await client(self.tl(client, "tl.functions.contacts").UnblockRequest("@FHeta_app"))
        await utils.dnd(client, "@FHeta_app", archive=True)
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
        self.inbox_task = asyncio.ensure_future(self.inbox())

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

    async def inbox(self) -> None:
        while True:
            lang = self.strings["lang"]
            if (
                self.token
                and lang != self.synced_lang
                and await self.api.call("PUT", "me/lang", json={"lang": lang}) is not None
            ):
                self.synced_lang = lang
            userbot = {"prefix": self.get_prefix(), "bot": getattr(self.inline, "bot_username", None)}
            if (
                self.token
                and userbot != self.synced_userbot
                and await self.api.call("PUT", "me/userbot", json=userbot) is not None
            ):
                self.synced_userbot = userbot
            loaded = self.loaded()
            if (
                self.token
                and loaded != self.synced_modules
                and await self.api.call("PUT", "me/modules", json={"modules": loaded}) is not None
            ):
                self.synced_modules = loaded
            if not self.token:
                await asyncio.sleep(10)
                continue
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
            if items is None:
                await asyncio.sleep(5)
                continue
            if not accept:
                await asyncio.sleep(10)
                continue
            for item in items:
                if item.get("action") == "uninstall":
                    result, deps = await self.unload(item), []
                else:
                    result, deps = await self.load(
                        f"https://api.fixyres.com/v1/modules/{item['module_id']}/source?revision={item['revision']}"
                    )
                await self.api.call("PATCH", f"me/installs/{item['id']}", json={"result": result, "deps": deps})

    def described(self) -> list[tuple[loader.Module, dict[str, str | None]]]:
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
                if self.platform() == "hikka":
                    worked = await self.allmodules.unload_module(type(mod).__name__)
                    keeper = self.lookup("loader")
                    keeper.set(
                        "loaded_modules",
                        {name: link for name, link in keeper.get("loaded_modules", {}).items() if name not in worked},
                    )
                else:
                    await self.lookup("loader").unload_module(type(mod).__name__)
        except Exception:
            return "error"
        return "error" if any(mod in self.allmodules.modules for mod in targets) else "success"

    def watched(self, method: Any, caught: list[Exception]) -> Any:
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                return await method(*args, **kwargs)
            except Exception as error:
                caught.append(error)
                raise

        return wrapper

    async def load(self, url: str) -> tuple[str, list[str]]:
        async with self.load_lock:
            modules = self.allmodules
            hikka = self.platform() == "hikka"
            caught: list[Exception] = []
            records = logging.handlers.BufferingHandler(100000)
            logging.getLogger().addHandler(records)
            old = {id(mod) for mod in modules.modules}
            if hikka:
                for name in ("register_module", "send_ready_one"):
                    setattr(modules, name, self.watched(getattr(modules, name), caught))
            try:
                status = await asyncio.wait_for(self.lookup("loader").download_and_install(url), 300)
            except asyncio.TimeoutError:
                status = None
            finally:
                logging.getLogger().removeHandler(records)
                if hikka:
                    for name in ("register_module", "send_ready_one"):
                        delattr(modules, name)
            failed = {type(error).__name__ for error in caught}
            if status == 1 or (
                hikka
                and "SelfSuspend" not in failed
                and any(id(mod) not in old and str(getattr(mod, "__origin__", "")) == url for mod in modules.modules)
            ):
                return "success", []
            logs = "\n".join(logging.Formatter().format(record) for record in records.buffer)
            if "CoreOverwriteError" in failed or "overwrit" in logs.lower():
                return "overwrite", []
            deps = sorted(
                {
                    item.strip(" '\"")
                    for found in re.findall(
                        r"(?:dependency installation \(|missing dependency |installation failed: \[|"
                        r"failed to install: \[|Module needs |install failed \(\[)([^)\]\n]+?)(?:\)|\]|, installing| after)",
                        logs,
                    )
                    for item in found.split(",")
                    if item.strip(" '\"")
                }
            )
            if deps or re.search(r"requirement|dependenc|module needs", logs, re.IGNORECASE):
                return "requirements", deps[:50]
            return "error", []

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

    async def stub(self, event: Any, result: dict[str, str]) -> dict[str, str] | None:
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
        if self.platform() == "hikka":
            inline_id = getattr(target, "inline_message_id", None)
            message = getattr(target, "message", None)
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
        if "text" in saved:
            return await self.edit(event, saved["text"], [])
        if index >= len(saved["mods"]):
            return
        data = saved["mods"][index]
        text = self.banner(self.ui.format(data), data)
        banner = data.get("banner")
        if self.platform() == "hikka":
            return await self.edit(event, text, self.ui.buttons(0, [data], saved["query"]), banner)
        buttons = self.inline.generate_markup(self.ui.buttons(0, [data], saved["query"]))
        if not hasattr(self.inline.bot, "edit_message"):
            await self.inline.bot.edit_message_text(
                text,
                inline_message_id=base64.urlsafe_b64encode(bytes(event.msg_id)[4:]).decode().rstrip("="),
                parse_mode="HTML",
                reply_markup=buttons,
                link_preview_options={"url": banner, "show_above_text": True} if banner else {"is_disabled": True},
            )
            return
        await self.inline.bot.edit_message(
            event.msg_id,
            None,
            text,
            parse_mode="HTML",
            buttons=buttons,
            link_preview=banner is not None,
            invert_media=banner is not None,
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
            result, _ = await self.load(f"https://api.fixyres.com/v1/modules/{data['id']}/source")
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
                if (await self.load(f"https://api.fixyres.com/v1/modules/{item['id']}/source"))[0] == "success":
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
    async def fheta(self, event: loader.InlineCall) -> dict[str, str] | None:
        """(query) - search modules and collections."""
        query = event.args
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
            if not hasattr(event, "builder"):
                self.watch()
                banner = data.get("banner")
                results.append(
                    {
                        "type": "article",
                        "id": f"fh_{key}_{index}",
                        "title": name,
                        "description": description,
                        "thumbnail_url": thumb,
                        "input_message_content": {
                            "message_text": self.banner(self.ui.format(data), data),
                            "parse_mode": "HTML",
                            "link_preview_options": {"url": banner, "show_above_text": True}
                            if banner
                            else {"is_disabled": True},
                        },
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
                    buttons=self.inline.generate_markup(self.ui.buttons(index, modules[:50], query)),
                )
            )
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
    async def fhetacmd(self, message: telethon.types.Message) -> Any:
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
        if form and (data.get("banner") or self.platform() == "hikka"):
            await asyncio.sleep(0.4)
            await self.edit(form, text, buttons, data.get("banner"))
