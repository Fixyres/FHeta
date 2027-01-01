# Support for all userbots by @dihes

from __future__ import annotations

import ast
import asyncio
import contextlib
import importlib
import importlib.util
import inspect
import json
import logging
import pkgutil
import re
import sys
import time
import types
from collections.abc import Callable
from pathlib import Path
from typing import Any

VERSION = 1
ROOT = "fheta_compat"
TELETHON = ("telethon", "herokutl", "hikkatl")
USERBOTS = ("heroku", "hikka", "friendly_telegram", "ataraxia")
SUPPLIED = {*TELETHON, *USERBOTS, "ataraxiatl", "aiogram", "hikka-tl", "hikka-tl-new", "heroku-tl-new", "hikkatl-new"}
WORD = re.compile(r"[^\s.@]+")

log = logging.getLogger(__name__)


def real(name: str) -> Any:
    return importlib.import_module(name)


def exists(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def holds(module: str, name: str) -> bool:
    try:
        return hasattr(real(module), name) or exists(f"{module}.{name}")
    except ImportError:
        return False


async def settle(value: Any) -> Any:
    return await value if inspect.isawaitable(value) else value


async def flexible(method: Callable[..., Any], *args: Any) -> Any:
    try:
        params = inspect.signature(method).parameters.values()
    except (TypeError, ValueError):
        return await settle(method(*args))
    if not any(item.kind is item.VAR_POSITIONAL for item in params):
        args = args[: sum(item.kind in (item.POSITIONAL_ONLY, item.POSITIONAL_OR_KEYWORD) for item in params)]
    return await settle(method(*args))


class Shim(types.ModuleType):
    def __init__(self, name: str, **content: Any) -> None:
        super().__init__(name)
        self.__path__: list[str] = []
        self.__dict__.update(content)


class Lenient(Shim):
    def __getattr__(self, name: str) -> Any:
        if name.startswith("__"):
            raise AttributeError(name)
        value = self.fallback(name)
        setattr(self, name, value)
        return value


class Rewriter:
    def __init__(self, text: str, tree: ast.Module, platform: str) -> None:
        self.text = text
        self.tree = tree
        self.platform = platform

    def module(self, name: str) -> str | None:
        root, _, rest = name.partition(".")
        if root in TELETHON:
            return f"ataraxiatl.{rest}" if rest else "ataraxiatl"
        if root == "aiogram":
            return f"{ROOT}.{name}"
        if root == "hotaru_sdk":
            return f"{ROOT}.{name}"
        if self.platform == "mcub" and root in ("core", "utils", "core_inline", "mcub_utils"):
            return f"{ROOT}.mcub.{name}"
        if root in USERBOTS and self.platform != "mcub":
            return self.inner(rest)
        return None

    def inner(self, rest: str) -> str:
        name = f"{ROOT}.{rest}" if rest else ROOT
        return name if name in sys.modules or not exists(f"ataraxia.{rest}") else f"ataraxia.{rest}"

    def plain(self, node: ast.Import) -> str | None:
        found = []
        for item in node.names:
            target = self.module(item.name)
            if target is None:
                found.append(f"import {item.name}" + (f" as {item.asname}" if item.asname else ""))
            elif item.asname:
                found.append(f"import {target} as {item.asname}")
            else:
                found.append(f"import {target}")
                old, new = item.name.split(".")[0], target.split(".")[0]
                if old != new:
                    depth = len(target.split(".")) - len(item.name.split("."))
                    found.append(f"import {'.'.join(target.split('.')[: depth + 1])} as {old}")
        return "; ".join(found) if any(self.module(item.name) for item in node.names) else None

    def members(self, node: ast.ImportFrom) -> str | None:
        name = node.module or ""
        if node.level > 1 and self.platform != "hotaru":
            target: str | None = self.inner(name)
        elif node.level:
            return None
        else:
            target = self.module(name)
        if target is None:
            return None
        groups: dict[str, list[str]] = {}
        for item in node.names:
            source = target
            if target == ROOT and not hasattr(sys.modules[ROOT], item.name) and exists(f"ataraxia.{item.name}"):
                source = "ataraxia"
            if target.startswith("ataraxiatl") and item.name != "*" and not holds(target, item.name):
                source = self.moved(target, item.name)
            groups.setdefault(source, []).append(item.name + (f" as {item.asname}" if item.asname else ""))
        return "; ".join(f"from {source} import {', '.join(names)}" for source, names in groups.items())

    def moved(self, target: str, name: str) -> str:
        if hasattr(sys.modules.get(f"{ROOT}.lost"), name):
            return f"{ROOT}.lost"
        for place in ("ataraxiatl", "ataraxiatl.errors", "ataraxiatl.tl.types"):
            if hasattr(real(place), name):
                return place
        functions = real("ataraxiatl.tl.functions")
        for space in dir(functions):
            if getattr(getattr(functions, space), "__name__", "").startswith("ataraxiatl") and holds(
                f"ataraxiatl.tl.functions.{space}", name
            ):
                return f"ataraxiatl.tl.functions.{space}"
        return target

    def run(self) -> str:
        edits = []
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Import):
                text = self.plain(node)
            elif isinstance(node, ast.ImportFrom):
                text = self.members(node)
            else:
                continue
            if text is not None:
                edits.append((node.lineno, node.col_offset, node.end_lineno or node.lineno, node.end_col_offset, text))
        lines = self.text.encode().splitlines(keepends=True)
        for line, column, last, end, text in sorted(edits, reverse=True):
            tail = lines[last - 1][end:]
            filler = b" \\\n" * (last - line)
            lines[line - 1 : last] = [lines[line - 1][:column] + text.encode() + filler + tail]
        return b"".join(lines).decode()


def literal(node: ast.AST | None) -> Any:
    if node is None:
        return None
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return None


def assigned(body: list[ast.stmt], name: str) -> ast.expr | None:
    for node in body:
        targets = (
            node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        )
        if any(isinstance(target, ast.Name) and target.id == name for target in targets):
            return node.value
    return None


def entry(node: ast.expr | None, key: str) -> Any:
    if not isinstance(node, ast.Dict):
        return None
    for name, value in zip(node.keys, node.values, strict=True):
        if literal(name) == key:
            return literal(value)
    return None


def main_class(tree: ast.Module) -> ast.ClassDef | None:
    known = {node.name: node for node in tree.body if isinstance(node, ast.ClassDef)}

    def native(node: ast.ClassDef) -> bool:
        for base in node.bases:
            name = ast.unparse(base)
            if name.split(".")[-1] in ("Module", "ModuleBase") or (
                name in known and name != node.name and native(known[name])
            ):
                return True
        return False

    found = [node for node in known.values() if native(node)]
    parents = {ast.unparse(base) for node in found for base in node.bases}
    leaves = [node for node in found if node.name not in parents]
    marked = [node for node in leaves if any("tds" in ast.unparse(item) for item in node.decorator_list)]
    return (marked or leaves or found or [None])[-1]


def header(text: str, *names: str) -> str:
    for name in names:
        if found := re.search(rf"^\s*#\s*(?:meta\s+)?{name}\s*:[ \t]*(\S[^\n]*)$", text, re.MULTILINE | re.IGNORECASE):
            return found[1].strip()
    return ""


def listed(text: str, name: str, pattern: str) -> list[str]:
    found: dict[str, None] = {}
    for line in re.findall(rf"^\s*#\s*{name}\s*:([^\n]*)$", text, re.MULTILINE | re.IGNORECASE):
        for item in re.split(r"[\s,]+", line):
            if re.fullmatch(pattern, item):
                found[item] = None
    return list(found)


def wanted(names: list[str]) -> list[str]:
    return [name for name in names if re.split(r"[\[=<>!~@ ]", name)[0].lower().replace("_", "-") not in SUPPLIED]


def identifier(*names: str) -> str:
    for name in names:
        value = re.sub(r"[^a-z0-9_]+", "_", name.lower()).strip("_")
        value = (value if value[:1].isalpha() else f"m_{value}")[:28].rstrip("_")
        if len(re.sub(r"[^a-z0-9]", "", value)) > 1 and value != "m_":
            break
    else:
        value = "module"
    core = {item.name for item in pkgutil.iter_modules(real("ataraxia.modules").__path__)}
    return f"{value}_ext" if value in core else value


def manifest(**meta: Any) -> bytes:
    lines = ["api = 1"]
    for key, value in meta.items():
        if value:
            key = key.replace("_", "-")
            value = [str(item) for item in value] if isinstance(value, (list, tuple)) else str(value)
            lines.append(f"{key} = {json.dumps(value, ensure_ascii=False)}")
    return "\n".join(lines).encode() + b"\n"


def package(meta: dict[str, Any], kind: str, files: dict[str, bytes]) -> dict[str, bytes]:
    starter = (
        "import sys\n\n"
        f"if getattr(sys.modules.get({ROOT!r}), 'VERSION', 0) < {VERSION}:\n"
        "    from . import compat\n\n"
        "    compat.shared(compat)\n"
        f"Main = sys.modules[{ROOT!r}].runtime.{kind}(__name__, __file__)\n"
    )
    own = Path(__file__).read_bytes() if Path(__file__).exists() else inspect.getsource(sys.modules[__name__]).encode()
    return {"module.toml": manifest(**meta), "__init__.py": starter.encode(), "compat.py": own, **files}


def shared(module: Any) -> Any:
    current = sys.modules.get(ROOT)
    if current is None or current.VERSION < module.VERSION:
        for name in [name for name in sys.modules if name == ROOT or name.startswith(f"{ROOT}.")]:
            del sys.modules[name]
        module.install()
    return sys.modules[ROOT].runtime


def wrap(data: bytes) -> dict[str, bytes] | None:
    shared(sys.modules[__name__])
    if data.startswith(b"\x28\xb5\x2f\xfd"):
        return wrap_hotaru(data)
    try:
        text = data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
        tree = ast.parse(text)
    except (UnicodeDecodeError, SyntaxError, ValueError, RecursionError, MemoryError):
        return None
    if assigned(tree.body, "HOTARU") is not None:
        return wrap_hmod(text, tree)
    return (wrap_mcub if is_mcub(text, tree) else wrap_hikka)(text, tree)


def attach(own: str) -> None:
    source = real("ataraxia.runtime.source")
    native = getattr(source.read, "native", source.read)

    def read(data: bytes) -> Any:
        try:
            return native(data)
        except source.SourceError as error:
            found = None
            with contextlib.suppress(Exception):
                files = wrap(data)
                found = native(source.pack(files)) if files else None
            if found is None or found.meta.id == own:
                raise error
            return found

    read.native = native
    source.read = read


def detach() -> None:
    source = real("ataraxia.runtime.source")
    source.read = getattr(source.read, "native", source.read)


def wrap_hikka(text: str, tree: ast.Module) -> dict[str, bytes] | None:
    cls = main_class(tree)
    if cls is None:
        return None
    strings = assigned(cls.body, "strings")
    name = entry(strings, "name") or literal(assigned(cls.body, "name")) or cls.name
    version = literal(assigned(tree.body, "__version__"))
    meta = {
        "id": identifier(cls.name, str(name)),
        "name": name,
        "version": ".".join(map(str, version)) if isinstance(version, (tuple, list)) else version,
        "author": header(text, "developer", "author"),
        "description": (ast.get_docstring(cls) or "").strip().partition("\n")[0],
        "banner": header(text, "banner"),
        "icon": header(text, "pic", "icon"),
        "dependencies": wanted(listed(text, "requires", r"[A-Za-z0-9].*")),
        "system-packages": listed(text, "packages", r"[A-Za-z0-9][A-Za-z0-9+._:@/=~-]*(?<!-)"),
    }
    body = Rewriter(text, tree, "hikka").run() + f"\n\n__fheta_main__ = {cls.name}\n"
    return package(meta, "hikka", {"source.py": body.encode()})


def install() -> None:
    root = Shim(ROOT, VERSION=VERSION, runtime=types.SimpleNamespace(hikka=hikka, mcub=mcub, hotaru=hotaru, hmod=hmod))
    sys.modules[ROOT] = root
    for name, module in {**hikka_shims(), **aiogram_shims(), **mcub_shims(), **hotaru_shims()}.items():
        sys.modules[f"{ROOT}.{name}"] = module
        parent, _, child = f"{ROOT}.{name}".rpartition(".")
        setattr(sys.modules[parent], child, module)


SECURITY = (
    "OWNER",
    "SUDO",
    "SUPPORT",
    "GROUP_OWNER",
    "GROUP_ADMIN_ADD_ADMINS",
    "GROUP_ADMIN_CHANGE_INFO",
    "GROUP_ADMIN_BAN_USERS",
    "GROUP_ADMIN_DELETE_MESSAGES",
    "GROUP_ADMIN_PIN_MESSAGES",
    "GROUP_ADMIN_INVITE_USERS",
    "GROUP_MEMBER",
    "PM",
    "EVERYONE",
)
ROLES = {
    "GROUP_OWNER": "creator",
    "GROUP_ADMIN_ADD_ADMINS": "admin:add_admins",
    "GROUP_ADMIN_CHANGE_INFO": "admin:change_info",
    "GROUP_ADMIN_BAN_USERS": "admin:ban_users",
    "GROUP_ADMIN_DELETE_MESSAGES": "admin:delete_messages",
    "GROUP_ADMIN_PIN_MESSAGES": "admin:pin_messages",
    "GROUP_ADMIN_INVITE_USERS": "admin:invite_users",
    "GROUP_MEMBER": "member",
    "PM": "pm",
    "EVERYONE": "everyone",
}
BITS = {name: 1 << index for index, name in enumerate(SECURITY)}
ADMIN = sum(bit for name, bit in BITS.items() if name.startswith("GROUP_ADMIN_"))
DEFAULT = BITS["OWNER"] | BITS["SUDO"]
RENAMED = {"dlmod": "dlm", "loadmod": "lm", "unloadmod": "ulm", "cfg": "config", "fcfg": "fconfig"}
LEGACY_ALLOW = ("force_me", "always_allow", "disable_security", "manual_security", "perms_map", "no_cache")


class StopLoop(Exception):
    pass


class HikkaException(Exception):
    pass


class CoreUnloadError(Exception):
    pass


class CoreOverwriteError(Exception):
    pass


class ConfigValue:
    def __init__(
        self,
        option: str,
        default: Any = None,
        doc: Any = None,
        validator: Any = None,
        on_change: Any = None,
        **extra: Any,
    ) -> None:
        self.option = option
        self.default = self.value = default
        self.doc = doc
        self.validator = validator
        self.on_change = on_change
        self.folder = extra.get("folder") or ""

    def describe(self) -> str:
        try:
            return str((self.doc() if callable(self.doc) else self.doc) or "")
        except Exception:
            return ""


class ModuleConfig(dict):
    def __init__(self, *items: Any) -> None:
        super().__init__()
        self._config: dict[str, ConfigValue] = {}
        flat: list[Any] = []
        for item in items:
            nested = getattr(item, "values_", None)
            flat += nested if nested is not None else [item]
        while flat:
            item = flat.pop(0)
            if not hasattr(item, "option"):
                default = flat.pop(0) if flat else None
                item = ConfigValue(item, default, flat.pop(0) if flat else None)
            self._config[item.option] = item
            super().__setitem__(item.option, item.default)

    def __missing__(self, key: str) -> Any:
        return None

    def getdoc(self, key: str, message: Any = None) -> str:
        return self._config[key].describe()

    def getdef(self, key: str) -> Any:
        return self._config[key].default

    def set_no_raise(self, key: str, value: Any) -> None:
        self[key] = value

    def reload(self) -> None:
        return None

    def change_validator(self, key: str, validator: Any) -> None:
        self._config[key].validator = validator


class ConfigCategory:
    def __init__(self, name: str = "", *values: Any, **extra: Any) -> None:
        self.name = name
        self.values_ = [item for item in (*values, *extra.get("values", ())) if hasattr(item, "option")]


class BoundConfig(ModuleConfig):
    def __init__(self, own: Any, names: dict[str, str], declared: ModuleConfig) -> None:
        dict.__init__(self)
        self._own = own
        self._names = names
        self._config = declared._config
        for key in self._config:
            super(ModuleConfig, self).__setitem__(key, self[key])

    def __getitem__(self, key: str) -> Any:
        if key in self._names:
            return getattr(self._own, self._names[key])
        return super().__getitem__(key)

    def __setitem__(self, key: str, value: Any) -> None:
        if key in self._names:
            setattr(self._own, self._names[key], value)
            value = getattr(self._own, self._names[key])
        super().__setitem__(key, value)

    def get(self, key: str, default: Any = None) -> Any:
        if key not in self:
            return default
        return self[key]

    def items(self) -> Any:
        return {key: self[key] for key in self}.items()

    def values(self) -> Any:
        return {key: self[key] for key in self}.values()

    def set_no_raise(self, key: str, value: Any) -> None:
        with contextlib.suppress(Exception):
            self[key] = value

    def reload(self) -> None:
        self._own._reload()


class Strings(dict):
    def __init__(
        self, languages: Callable[[], list[str]], tables: dict[str, dict[str, Any]], base: dict[str, Any]
    ) -> None:
        super().__init__(base)
        self._languages = languages
        self._tables = tables
        self._base_strings = base

    def _find(self, key: str) -> Any:
        for language in self._languages():
            if language == "en":
                break
            table = self._tables.get(language) or {}
            if key in table:
                return table[key]
        return super().__getitem__(key)

    def __getitem__(self, key: str) -> Any:
        try:
            return self._find(key)
        except KeyError:
            return f"Unknown strings: {key}"

    def get(self, key: str, default: Any = None) -> Any:
        try:
            return self._find(key)
        except KeyError:
            return default

    def __call__(self, key: str, _: Any = None) -> Any:
        return self[key]


class InfiniteLoop:
    def __init__(self, func: Any, interval: float, autostart: bool, wait_before: bool, stop_clause: str | None) -> None:
        self.func = func
        self.interval = interval
        self.autostart = autostart
        self.wait_before = wait_before
        self.stop_clause = stop_clause
        self.module_instance: Any = None
        self._task: asyncio.Task[Any] | None = None

    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name

    def __get__(self, instance: Any, owner: Any = None) -> Any:
        if instance is None:
            return self
        key = f"_loop_{self.name}"
        if key not in vars(instance):
            runner = InfiniteLoop(self.func, self.interval, self.autostart, self.wait_before, self.stop_clause)
            runner.name, runner.module_instance = self.name, instance
            vars(instance)[key] = runner
        return vars(instance)[key]

    @property
    def status(self) -> bool:
        return self._task is not None and not self._task.done()

    is_running = running = status

    def start(self, *args: Any, **kwargs: Any) -> None:
        if not self.status:
            spawn = getattr(self.module_instance, "_spawn", None) or asyncio.ensure_future
            self._task = spawn(self._run(*args, **kwargs))

    def stop(self, *_: Any, **__: Any) -> Any:
        task, self._task = self._task, None

        async def stopped() -> bool:
            return True

        if task is not None and task is not asyncio.current_task():
            task.cancel()
        return asyncio.ensure_future(stopped())

    async def _run(self, *args: Any, **kwargs: Any) -> None:
        task = asyncio.current_task()
        if self.wait_before:
            await asyncio.sleep(self.interval)
        while self._task is task or self._task is None:
            if self.stop_clause and not self.module_instance.get(self.stop_clause, False):
                break
            try:
                await self.func(self.module_instance, *args, **kwargs)
            except StopLoop:
                break
            except Exception:
                log.exception("Loop %s failed", self.name)
            if self._task is not task:
                break
            await asyncio.sleep(self.interval)


def loop(
    interval: float = 5,
    autostart: bool = False,
    wait_before: bool = False,
    stop_clause: str | None = None,
) -> Callable[[Any], InfiniteLoop]:
    return lambda func: InfiniteLoop(func, interval, autostart, wait_before, stop_clause)


def mark(flag: str | None) -> Callable[..., Any]:
    def declare(*args: Any, **kwargs: Any) -> Any:
        def decorate(func: Any) -> Any:
            if flag:
                setattr(func, flag, True)
            func._tags = {**getattr(func, "_tags", {}), **dict.fromkeys(tags, True), **kwargs}
            for key, value in kwargs.items():
                with contextlib.suppress(AttributeError, TypeError):
                    setattr(func, key, value)
            return func

        if len(args) == 1 and callable(args[0]) and not kwargs:
            tags: tuple[Any, ...] = ()
            return decorate(args[0])
        tags = tuple(item for item in args if isinstance(item, str))
        return decorate

    return declare


def secure(bits: int) -> Callable[[Any], Any]:
    def decorate(func: Any) -> Any:
        func.security = (getattr(func, "security", 0) or 0) | DEFAULT | bits
        return func

    return decorate


def keep(value: Any = None, *_: Any, **__: Any) -> Any:
    return value if callable(value) else lambda item: item


def raw_handler(*updates: Any) -> Callable[[Any], Any]:
    def decorate(func: Any) -> Any:
        func.is_raw_handler = True
        func.updates = updates
        return func

    return decorate


def roles_of(mask: int | None) -> list[str]:
    mask = mask or 0
    if mask & BITS["EVERYONE"] and mask != sum(BITS.values()):
        return ["everyone"]
    found = [role for name, role in ROLES.items() if mask & BITS[name] and name != "EVERYONE"]
    if mask & ADMIN == ADMIN:
        found = [role for role in found if not role.startswith("admin:")] + ["admin"]
    if mask == sum(BITS.values()):
        return ["everyone"]
    return found


def handlers(obj: Any, suffix: str, flag: str) -> dict[str, Any]:
    found = {}
    for name in dir(obj):
        if name.startswith("__"):
            continue
        value = None
        with contextlib.suppress(Exception):
            if not isinstance(inspect.getattr_static(obj, name), property):
                value = getattr(obj, name)
        if not callable(value) or isinstance(value, type):
            continue
        cut = name.removesuffix(suffix).rstrip("_") if name.endswith(suffix) and len(name) > len(suffix) else ""
        if cut or getattr(value, flag, False) is True:
            found[(cut or name).lower()] = value
    return found


def get_commands(obj: Any) -> dict[str, Any]:
    return handlers(obj, "cmd", "is_command")


def get_inline_handlers(obj: Any) -> dict[str, Any]:
    return handlers(obj, "_inline_handler", "is_inline_handler")


def get_callback_handlers(obj: Any) -> dict[str, Any]:
    return handlers(obj, "_callback_handler", "is_callback_handler")


def get_watchers(obj: Any) -> list[Any]:
    found = handlers(obj, "\0", "is_watcher")
    plain = getattr(obj, "watcher", None)
    if callable(plain):
        found.setdefault("watcher", plain)
    return list(found.values())


def has(message: Any, name: str) -> bool:
    return bool(getattr(message, name, None))


def mime(message: Any, kind: str) -> bool:
    return str(getattr(getattr(message, "file", None), "mime_type", None) or "").startswith(kind)


CHECKS: dict[str, Callable[[Any], bool]] = {
    "out": lambda m: has(m, "out"),
    "in": lambda m: not has(m, "out"),
    "messages": lambda m: getattr(m, "action", None) is None,
    "editable": lambda m: (
        has(m, "out") and not has(m, "fwd_from") and not has(m, "sticker") and not has(m, "via_bot_id")
    ),
    "media": lambda m: has(m, "media"),
    "photos": lambda m: mime(m, "image/"),
    "videos": lambda m: mime(m, "video/"),
    "audios": lambda m: mime(m, "audio/"),
    "stickers": lambda m: has(m, "sticker"),
    "docs": lambda m: has(m, "document"),
    "inline": lambda m: has(m, "via_bot_id"),
    "channels": lambda m: has(m, "is_channel") and not has(m, "is_group"),
    "groups": lambda m: has(m, "is_group"),
    "pm": lambda m: has(m, "is_private"),
    "forwards": lambda m: has(m, "fwd_from"),
    "reply": lambda m: has(m, "reply_to_msg_id"),
    "commands": lambda m: has(m, "is_command"),
    "mention": lambda m: has(m, "mentioned"),
}
SYNONYMS = {
    "outgoing": "out",
    "incoming": "in",
    "only_incoming": "in",
    "only_outgoing": "out",
    "only_chats": "only_groups",
    "no_mention": "no_mention",
    "mention": "only_mention",
    "editable": "only_editable",
}


def fits(tags: dict[str, Any], message: Any) -> bool:
    text = str(getattr(message, "raw_text", None) or "")
    for tag, value in tags.items():
        tag = SYNONYMS.get(tag, tag)
        kind, _, name = tag.partition("_")
        if tag in ("out", "in"):
            good = not value or CHECKS[tag](message)
        elif kind in ("only", "no") and name in CHECKS:
            good = not value or CHECKS[name](message) is (kind == "only")
        elif tag == "startswith":
            good = text.startswith(value)
        elif tag == "endswith":
            good = text.endswith(value)
        elif tag == "contains":
            good = value in text
        elif tag == "regex":
            good = bool(re.search(value, text))
        elif tag == "filter" and callable(value):
            good = bool(value(message))
        elif tag in ("from_id", "chat_id"):
            ids = set(value) if isinstance(value, (list, tuple, set)) else {value}
            got = getattr(message, "sender_id" if tag == "from_id" else "chat_id", None)
            good = got in ids or (tag == "chat_id" and real("ataraxia.utils").get_chat_id(message) in ids)
        else:
            continue
        if not good:
            return False
    return True


def sieve(tags: dict[str, Any]) -> Any:
    from ataraxia.api import filters

    used = {
        key: value
        for key, value in tags.items()
        if SYNONYMS.get(key, key)
        in ("out", "in", "startswith", "endswith", "contains", "regex", "filter", "from_id", "chat_id")
        or SYNONYMS.get(key, key).partition("_")[2] in CHECKS
    }
    return filters.Filter(lambda message: fits(used, message)) if used else None


def permission(kwargs: dict[str, Any]) -> None:
    given = {key: kwargs.pop(key, None) for key in LEGACY_ALLOW}
    if kwargs.get("allow") is not None:
        return
    people = given["always_allow"]
    if given["disable_security"]:
        kwargs["allow"] = "anyone"
    elif isinstance(people, (list, tuple, set)) and people:
        kwargs["allow"] = [item for item in people if type(item) is int]
    elif type(people) is int:
        kwargs["allow"] = [people]
    elif given["force_me"]:
        kwargs["allow"] = "owner"


def patched(target: Any) -> Any:
    edit = getattr(target, "edit", None)
    if not callable(edit) or getattr(edit, "_fheta", False) or not hasattr(target, "__dict__"):
        return target
    known = inspect.signature(real("ataraxia.inline.core").InlineManager._edit_unit).parameters

    async def legacy(*args: Any, **kwargs: Any) -> Any:
        permission(kwargs)
        if len(args) > 1:
            args = (args[0], buttons(args[1]), *args[2:])
        if "reply_markup" in kwargs:
            kwargs["reply_markup"] = buttons(kwargs["reply_markup"])
        return patched(await edit(*args, **{key: value for key, value in kwargs.items() if key in known}))

    legacy._fheta = True
    with contextlib.suppress(AttributeError, TypeError):
        target.edit = legacy
    return target


def bridged(callback: Any) -> Any:
    if not callable(callback) or getattr(callback, "_fheta", False):
        return callback

    async def call(event: Any, *args: Any, **kwargs: Any) -> Any:
        return await settle(callback(patched(event), *args, **kwargs))

    call._fheta = True
    return call


def buttons(markup: Any) -> Any:
    if isinstance(markup, (list, tuple)):
        return [buttons(item) for item in markup]
    if not isinstance(markup, dict):
        return markup
    markup = dict(markup)
    permission(markup)
    for key in ("callback", "handler"):
        if key in markup:
            markup[key] = bridged(markup[key])
    return markup


class Inline:
    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self._states: dict[Any, Any] = {}

    def __bool__(self) -> bool:
        return self._inner is not None

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)

    def _options(self, method: Any, kwargs: dict[str, Any]) -> dict[str, Any]:
        permission(kwargs)
        for key in ("reply_markup", "custom_buttons"):
            if key in kwargs:
                kwargs[key] = buttons(kwargs[key])
        if not kwargs.get("ttl"):
            kwargs.pop("ttl", None)
        known = inspect.signature(method).parameters
        return {key: value for key, value in kwargs.items() if key in known}

    async def form(self, text: str = "", message: Any = None, reply_markup: Any = None, **kwargs: Any) -> Any:
        if self._inner is None:
            return await real("ataraxia.utils").answer(message, text)
        kwargs = self._options(self._inner.form, {**kwargs, "reply_markup": reply_markup or []})
        return patched(await self._inner.form(text, message, **kwargs))

    async def list(self, message: Any, strings: Any, **kwargs: Any) -> Any:
        if self._inner is None:
            return await real("ataraxia.utils").answer(message, "\n\n".join(strings))
        return patched(await self._inner.list(message, list(strings), **self._options(self._inner.list, kwargs)))

    async def gallery(self, message: Any, next_handler: Any, caption: Any = "", **kwargs: Any) -> Any:
        kind = "gif" if kwargs.pop("gif", False) else "photo"
        extra = kwargs.pop("custom_buttons", None) or []
        extra = [extra] if isinstance(extra, dict) else extra
        extra = [extra] if extra and isinstance(extra[0], dict) else extra
        kwargs.pop("preload", None)
        seen: list[Any] = []

        async def media(index: int) -> Any:
            while len(seen) <= index:
                if isinstance(next_handler, (list, tuple)):
                    if index >= len(next_handler):
                        return None
                    seen[:] = next_handler
                    break
                found = await settle(next_handler()) if callable(next_handler) else next_handler
                if not found:
                    return None
                seen.extend(found if isinstance(found, (list, tuple)) else [found])
            return seen[index]

        async def words() -> str:
            return str(await settle(caption()) if callable(caption) else caption or "")

        def markup(index: int) -> list[Any]:
            row = [{"text": "◀️", "callback": turn, "args": (index - 1,)}] if index else []
            return [
                [*row, {"text": "▶️", "callback": turn, "args": (index + 1,)}],
                [{"text": "✖️", "action": "close"}],
                *extra,
            ]

        async def turn(call: Any, index: int) -> None:
            found = await media(index)
            if found is None:
                await call.answer("✖️")
                return
            await call.edit(await words(), reply_markup=markup(index), **{kind: found})

        first = await media(0)
        return await self.form(await words(), message, markup(0), **{**kwargs, **({kind: first} if first else {})})

    async def query_gallery(self, query: Any, items: Any, **kwargs: Any) -> Any:
        found = []
        for item in items if isinstance(items, (list, tuple)) else [items]:
            photo = item.get("next_handler")
            photo = await settle(photo()) if callable(photo) else photo
            photo = photo[0] if isinstance(photo, (list, tuple)) and photo else photo
            caption = item.get("caption")
            caption = await settle(caption()) if callable(caption) else caption
            found.append(
                {
                    "title": item.get("title") or "",
                    "description": item.get("description") or "",
                    "thumb": item.get("thumb_handler") if isinstance(item.get("thumb_handler"), str) else photo,
                    "photo": photo,
                    "caption": caption or "",
                }
            )
        builtin = real("ataraxia.inline.botapi").InlineQueryResultPhoto
        await query.answer(
            [
                builtin(
                    id=str(index),
                    photo_url=item["photo"],
                    thumbnail_url=item["thumb"],
                    title=item["title"],
                    description=item["description"],
                    caption=item["caption"],
                    parse_mode="HTML",
                )
                for index, item in enumerate(found)
            ],
            cache_time=0,
        )

    def generate_markup(self, markup: Any) -> Any:
        return self._inner.generate_markup(buttons(markup) if isinstance(markup, (list, dict)) else markup)

    _generate_markup = generate_markup

    def build_pagination(
        self, callback: Any, total_pages: int, unit_id: Any = None, current_page: int = 1
    ) -> list[Any]:
        pages = range(max(1, current_page - 2), min(total_pages, current_page + 2) + 1)
        return [
            [
                {
                    "text": f"· {page} ·" if page == current_page else str(page),
                    "callback": callback,
                    "args": (page - 1,),
                }
                for page in pages
            ]
        ]

    def ss(self, user: Any, state: Any) -> bool:
        if state is False:
            self._states.pop(str(user), None)
        else:
            self._states[str(user)] = state
        return True

    set_fsm_state = ss

    def gs(self, user: Any) -> Any:
        return self._states.get(str(user), False)

    get_fsm_state = gs


class CoreLoader:
    fully_loaded = True

    def __init__(self, module: Any) -> None:
        self._module = module
        self.inner = module.modules.get("loader")

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)

    def get(self, key: str, default: Any = None) -> Any:
        return self._module.account.db.get("loader", key, default)

    def set(self, key: str, value: Any) -> Any:
        return self._module.account.db.set("loader", key, value)

    async def unload_module(self, name: str) -> list[str]:
        item = self._module.modules.find(name)
        if item is None or item.core:
            return []
        title = str(item.meta.name)
        await self._module.account.loader.uninstall(item.meta.id)
        return [title]


class Evaluator:
    def __init__(self, module: Any) -> None:
        self._module = module

    async def getattrs(self, message: Any) -> dict[str, Any]:
        account = self._module.account
        reply = await message.get_reply_message() if getattr(message, "is_reply", False) else None
        modules = AllModules(self._module)
        return {
            "message": message,
            "event": message,
            "m": message,
            "client": account.client,
            "c": account.client,
            "chat": getattr(message, "chat_id", None),
            "reply": reply,
            "r": reply,
            "db": account.db,
            "self": self,
            "allmodules": modules,
            "lookup": modules.lookup,
            "loader": importlib.import_module(f"{ROOT}.loader"),
            "utils": importlib.import_module(f"{ROOT}.utils"),
            "telethon": real("ataraxiatl"),
        }

    def censor(self, text: str) -> str:
        phone = str(getattr(getattr(self._module.client, "hikka_me", None), "phone", "") or "")
        return str(text).replace(phone, "***") if phone else str(text)


def shared_evaluator(module: Any) -> Evaluator:
    client = module.client
    found = vars(client).get("_fheta_evaluator")
    if found is None:
        found = client._fheta_evaluator = Evaluator(module)
    return found


class AllModules:
    secure_boot = False

    def __init__(self, module: Any) -> None:
        self._module = module
        self.client = self._client = module.client
        self.db = self._db = module.account.db

    def _handlers(self, kind: str) -> list[Any]:
        return self._module.account.loader.registry.all(getattr(real("ataraxia.runtime.specs"), kind))

    @property
    def modules(self) -> list[Any]:
        found = [getattr(item, "instance", None) for item in self._module.modules.all()]
        return [getattr(item, "legacy", item) for item in found if item is not None]

    @property
    def commands(self) -> dict[str, Any]:
        def bind(handler: Any) -> Any:
            async def call(message: Any) -> Any:
                return await handler.run(message, real("ataraxia.utils").get_args_raw(message))

            call.__doc__ = handler.spec.doc
            call.__self__ = getattr(handler.owner.instance, "legacy", handler.owner.instance)
            return call

        found: dict[str, Any] = {}
        for handler in self._handlers("Command"):
            call = bind(handler)
            for name in (handler.spec.name, *handler.spec.aliases):
                found.setdefault(name, call)
        for old, new in RENAMED.items():
            if new in found:
                found.setdefault(old, found[new])
        return found

    @property
    def aliases(self) -> dict[str, str]:
        return self._module.account.loader.registry.aliases

    @property
    def watchers(self) -> list[Any]:
        return [handler.call for handler in self._handlers("Watcher")]

    @property
    def inline_handlers(self) -> dict[str, Any]:
        return {handler.spec.name: handler.call for handler in self._handlers("InlineQuery")}

    @property
    def callback_handlers(self) -> dict[str, Any]:
        return {handler.key: handler.call for handler in self._handlers("BotEvent")}

    def lookup(self, name: str) -> Any:
        if str(name).lower() in ("loader", "loadermod"):
            return CoreLoader(self._module)
        if str(name).lower() in ("evaluator", "evaluatormod", "eval", "python"):
            return shared_evaluator(self._module)
        item = self._module.modules.find(name) or self._module.modules.find(str(name).removesuffix("Mod"))
        item = getattr(item, "instance", None)
        return getattr(item, "legacy", item) or False

    def dispatch(self, name: str) -> tuple[str, Any]:
        handler, _ = self._module.account.loader.registry.resolve(name)
        return (name, self.commands.get(handler.spec.name)) if handler else (name, None)

    def get_prefix(self) -> str:
        return self._module.account.prefix

    async def log(self, *_: Any, **__: Any) -> None:
        return None

    async def reload_translations(self) -> bool:
        return await self._module.account.reload_translations()

    async def check_security(self, message: Any, func: Any) -> bool:
        from ataraxia.api import Role
        from ataraxia.runtime.guard import Place
        from ataraxia.runtime.registry import Handler
        from ataraxia.runtime.specs import Command

        mask = func if isinstance(func, int) else getattr(func, "security", 0)
        name = "check" if isinstance(func, int) else getattr(func, "__name__", "check")
        spec = Command(name, (), tuple(Role(role) for role in roles_of(mask)), False, None, "")
        account = self._module.account
        owner = account.loader.modules.get(self._module.meta.id)
        handler = Handler(account, owner, spec, flexible, f"{self._module.meta.id}.{name}")
        sender = account.id if getattr(message, "out", False) else getattr(message, "sender_id", None)
        return await account.guard.allows(sender, handler, Place.from_message(message))


class Legacy:
    strings: Any = {"name": "Unknown"}
    hikka = heroku = True
    allow_deletes = True

    def _spawn(self, coro: Any) -> Any:
        return self._bridge.spawn(coro)

    create_task = _spawn

    def config_complete(self) -> None:
        return None

    async def client_ready(self, *_: Any) -> None:
        return None

    async def on_unload(self) -> None:
        return None

    async def on_dlmod(self, *_: Any) -> None:
        return None

    @property
    def commands(self) -> dict[str, Any]:
        return get_commands(self)

    @property
    def inline_handlers(self) -> dict[str, Any]:
        return get_inline_handlers(self)

    @property
    def callback_handlers(self) -> dict[str, Any]:
        return get_callback_handlers(self)

    def get(self, key: str, default: Any = None) -> Any:
        return self._db.get(type(self).__name__, key, default)

    def set(self, key: str, value: Any) -> Any:
        return self._db.set(type(self).__name__, key, value)

    def pointer(self, key: str, default: Any = None, item_type: Any = None) -> Any:
        return self._db.pointer(type(self).__name__, key, default, item_type)

    _db_get, _db_set = get, set

    def get_prefix(self, *_: Any) -> str:
        return self._bridge.account.prefix

    def get_prefixes(self, *_: Any) -> list[str]:
        return list(self._bridge.account.prefixes)

    def lookup(self, name: str, *_: Any) -> Any:
        return self.allmodules.lookup(name)

    async def invoke(
        self, command: str, args: str = "", peer: Any = None, message: Any = None, edit: bool = False
    ) -> Any:
        if message is not None and not edit:
            message = await message.respond(f"{self.get_prefix()}{command} {args or ''}".strip())
        if self._bridge.account.loader.registry.resolve(command)[0] is None:
            command = RENAMED.get(command, command)
        return await self._bridge.invoke(command, args or "", message=message, peer=peer)

    async def request_join(self, peer: Any, reason: str = "", assure_joined: bool = False) -> bool:
        joined = await self._bridge.ask_join(peer, reason)
        if assure_joined and not joined:
            raise real("ataraxia.api").LoadError(f"You need to join {peer} in order to use this module")
        return joined

    async def animate(self, message: Any, frames: list[str], interval: float = 0.5, *, inline: bool = False) -> Any:
        for index, frame in enumerate(frames):
            if inline and not index:
                message = await self.inline.form(frame, message=message, reply_markup={"text": " ", "data": "empty"})
            else:
                message = await real("ataraxia.utils").answer(message, frame)
            await asyncio.sleep(max(interval, 0.1))
        return message

    async def import_lib(self, url: str, *, suspend_on_error: bool = False, _did_requirements: bool = False) -> Any:
        try:
            return await import_library(self, url)
        except Exception as error:
            if suspend_on_error:
                raise real("ataraxia.api").Suspend(f"{url}: {error}") from error
            raise


class Library(Legacy):
    developer = ""
    version = (0, 0, 0)

    async def init(self) -> None:
        return None


async def import_library(owner: Any, url: str) -> Any:
    if not url.startswith("https://"):
        raise ValueError("Only https libraries are allowed")
    data = await real("ataraxia.utils").fetch_bytes(url)
    tree = ast.parse(text := data.decode())
    name = f"{type(owner._bridge).__module__}.lib_{identifier(url.rsplit('/', 1)[-1])}"
    module = types.ModuleType(name)
    module.__file__ = url
    sys.modules[name] = module
    code = compile(Rewriter(text, tree, "hikka").run(), url, "exec", dont_inherit=True)
    types.FunctionType(code, module.__dict__)()
    found = [
        item
        for item in vars(module).values()
        if isinstance(item, type) and issubclass(item, Library) and item.__module__ == name
    ]
    if not found:
        raise ImportError(f"No library in {url}")
    library = found[0].__new__(found[0])
    tables = texts_of(found[0])
    furnish(library, owner._bridge, tables)
    found[0].__init__(library)
    declared = vars(library).get("config")
    furnish(library, owner._bridge, tables)
    if isinstance(declared, ModuleConfig):
        for key, value in (library.get("__config__") or {}).items():
            if key in declared:
                declared[key] = value
        library.config = declared
    library.allmodules = owner.allmodules
    await flexible(library.init)
    return library


def texts_of(cls: type) -> dict[str, dict[str, Any]]:
    tables: dict[str, dict[str, Any]] = {"en": {}}
    for base in reversed(cls.__mro__):
        for name, value in vars(base).items():
            if not isinstance(value, dict):
                continue
            if name == "strings":
                tables["en"].update(value)
            elif name.startswith("strings_"):
                tables.setdefault(name.removeprefix("strings_").lower(), {}).update(value)
    return tables


def furnish(legacy: Any, bridge: Any, tables: dict[str, dict[str, Any]]) -> None:
    client, database = bridge.client, bridge.account.db
    for name, source in (("me", "ataraxia_me"), ("db", "ataraxia_db"), ("inline", "ataraxia_inline")):
        for prefix in ("hikka", "heroku"):
            with contextlib.suppress(Exception):
                if not hasattr(client, f"{prefix}_{name}"):
                    setattr(client, f"{prefix}_{name}", getattr(client, source, None))
    values = {
        "_bridge": bridge,
        "tg_id": bridge.account.id,
        "_tg_id": bridge.account.id,
        "client": client,
        "_client": client,
        "db": database,
        "_db": database,
        "inline": Inline(bridge.inline),
        "allmodules": AllModules(bridge),
        "allclients": bridge.allclients,
        "lookup": lambda name, *_: legacy.allmodules.lookup(name),
        "get_prefix": lambda *_: bridge.account.prefix,
        "strings": Strings(lambda: bridge.account.languages, tables, tables["en"]),
    }
    if "name" not in vars(type(legacy)):
        values["name"] = tables["en"].get("name") or type(legacy).__name__
    for name, value in values.items():
        with contextlib.suppress(AttributeError):
            setattr(legacy, name, value)


def extend(bridge: Any, spec: Any, call: Any) -> None:
    from ataraxia.runtime.registry import Handler

    loader = bridge.account.loader
    loaded = loader.modules[bridge.meta.id]
    name = getattr(spec, "name", None) or getattr(call, "__name__", "handler")
    handler = Handler(bridge.account, loaded, spec, call, f"{bridge.meta.id}.{name}")
    loaded.handlers.append(handler)
    if loaded.status.name == "ACTIVE":
        loader.registry._handlers.append(handler)
        loader.registry._index()


def mentions(cls: type, word: str) -> bool:
    found = []
    for base in cls.__mro__:
        method = vars(base).get("__init__")
        if inspect.isfunction(method) and method.__module__ != __name__:
            found.append(method.__code__)
    while found:
        code = found.pop()
        if word in code.co_names:
            return True
        found += [item for item in code.co_consts if isinstance(item, types.CodeType)]
    return False


class Blank:
    languages = ["en"]
    id = 0
    prefix = "."

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__"):
            raise AttributeError(name)
        return Blank()

    def __call__(self, *_: Any, **__: Any) -> Any:
        return Blank()

    def __iter__(self) -> Any:
        return iter(())

    def get(self, *args: Any) -> Any:
        return args[-1] if len(args) > 2 else None


def probe(cls: type, tables: dict[str, dict[str, Any]]) -> ModuleConfig | None:
    declared = vars(cls).get("config")
    if isinstance(declared, ModuleConfig):
        return declared
    if not mentions(cls, "ModuleConfig"):
        return None
    trial = cls.__new__(cls)
    blank = Blank()
    values = dict.fromkeys(("_bridge", "client", "_client", "db", "_db", "inline", "allmodules"), blank)
    for name, value in {**values, "strings": Strings(lambda: ["en"], tables, tables["en"])}.items():
        with contextlib.suppress(AttributeError):
            setattr(trial, name, value)
    with contextlib.suppress(Exception):
        cls.__init__(trial)
    declared = vars(trial).get("config")
    return declared if isinstance(declared, ModuleConfig) else None


def settings(declared: ModuleConfig | None) -> tuple[Any, dict[str, str], dict[str, str]]:
    from ataraxia.api import Config, Option, validators

    names: dict[str, str] = {}
    hooks: dict[str, str] = {}
    options: dict[str, Any] = {}
    for key, item in (declared._config if declared else {}).items():
        name = re.sub(r"\W", "_", str(key), flags=re.ASCII).strip("_") or "option"
        name = f"option_{name}" if not name[0].isalpha() or hasattr(Config, name) else name
        while name in options:
            name += "_"
        names[key] = name
        hook = f"changed_{name}"
        if item.on_change:
            hooks[hook] = key

        def document(module: Any, key: str = key) -> str:
            own = module.declared._config.get(key) if module.declared else None
            return own.describe() if own else ""

        options[name] = Option(
            item.default,
            document,
            item.validator if isinstance(item.validator, validators.Validator) else None,
            on_change=hook if item.on_change else None,
            folder=item.folder,
        )
    return type("Settings", (Config,), options), names, hooks


def declarations(obj: Any, tables: dict[str, dict[str, Any]]) -> dict[str, Any]:
    from ataraxia import api

    found: dict[str, Any] = {}
    texts = tables["en"]

    def describe(method: Any, name: str, prefix: str) -> str:
        tags = getattr(method, "_tags", {})
        for key, value in tags.items():
            match = re.fullmatch(r"([a-z]{2})_docs?|doc_([a-z]{2})", key)
            if match and isinstance(value, str):
                tables.setdefault(match[1] or match[2], {}).setdefault(f"{prefix}{name}", value)
        doc = tags.get("en_doc") or tags.get("doc") or inspect.getdoc(method) or ""
        doc = doc if isinstance(doc, str) else ""
        texts.setdefault(f"{prefix}{name}", doc)
        return doc

    def add(name: str, decorator: Any, call: Any, doc: str = "") -> None:
        call.__doc__ = doc
        found[f"handle_{len(found)}_{re.sub(r'\W', '_', name)}"] = decorator(call)

    for name, method in get_commands(obj).items():
        tags = getattr(method, "_tags", {})
        if not WORD.fullmatch(name) or not inspect.iscoroutinefunction(method):
            continue
        aliases = [tags.get("alias"), *(tags.get("aliases") or ())]
        aliases = [
            item.lower() for item in aliases if isinstance(item, str) and WORD.fullmatch(item) and item.lower() != name
        ]

        async def command(self: Any, message: Any, args: str, attribute: str = method.__name__) -> Any:
            return await getattr(self.legacy, attribute)(message)

        attribute = next(
            (key for key in dir(obj) if callable(getattr(obj, key, None)) and getattr(obj, key) == method), None
        )
        command.__defaults__ = (attribute or method.__name__,)
        access = [api.Role(role) for role in roles_of(getattr(method, "security", 0))]
        decorator = api.command(name, aliases=aliases, access=access, filter=sieve(tags))
        add(name, decorator, command, describe(method, name, "_cmd_doc_"))

    for name, method in get_inline_handlers(obj).items():
        if not WORD.fullmatch(name) or not inspect.iscoroutinefunction(method):
            continue

        async def inline(self: Any, query: Any, attribute: str = method.__name__) -> Any:
            return articles(await getattr(self.legacy, attribute)(query))

        inline.__defaults__ = (method.__name__,)
        access = [api.Role(role) for role in roles_of(getattr(method, "security", 0))]
        add(name, api.inline_query(name, access=access), inline, describe(method, name, "_ihandle_doc_"))

    if inspect.iscoroutinefunction(getattr(obj, "aiogram_watcher", None)):

        async def incoming(self: Any, message: Any) -> Any:
            return await self.legacy.aiogram_watcher(message)

        add("bot", api.bot_event("message"), incoming)

    for method in get_watchers(obj):
        if not inspect.iscoroutinefunction(method):
            continue

        async def watch(self: Any, message: Any, attribute: str = method.__name__) -> Any:
            return await getattr(self.legacy, attribute)(message)

        watch.__defaults__ = (method.__name__,)
        add(method.__name__, api.watcher(sieve(getattr(method, "_tags", {}))), watch)

    for name, method in handlers(obj, "\0", "is_raw_handler").items():
        updates = [item for item in getattr(method, "updates", ()) if isinstance(item, type)]
        if not updates:
            continue

        async def update(self: Any, event: Any, attribute: str = method.__name__) -> Any:
            return await getattr(self.legacy, attribute)(event)

        update.__defaults__ = (method.__name__,)
        add(name, api.raw(*updates), update)
    return found


def articles(result: Any) -> Any:
    if isinstance(result, dict):
        result = [result]
    if not isinstance(result, list) or not all(isinstance(item, dict) for item in result):
        return result
    return [
        {**item, **({"reply_markup": buttons(item["reply_markup"])} if item.get("reply_markup") else {})}
        for item in result
    ]


def hikka(name: str, file: str) -> Any:
    from ataraxia.api import Module

    cls = importlib.import_module(f"{name}.source").__fheta_main__
    tables = texts_of(cls)
    config, names, hooks = settings(probe(cls, tables))
    blank = cls.__new__(cls)
    with contextlib.suppress(AttributeError):
        blank.strings = tables["en"]
    found = declarations(blank, tables)
    tables["en"].setdefault("_cls_doc", inspect.getdoc(cls) or "")

    class Bridge(Module):
        def __init__(self) -> None:
            self.declared = None
            self.legacy = legacy = cls.__new__(cls)
            furnish(legacy, self, tables)
            cls.__init__(legacy)
            declared = vars(legacy).get("config", vars(cls).get("config"))
            self.declared = declared if isinstance(declared, ModuleConfig) else None
            furnish(legacy, self, tables)
            if self.declared is not None:
                legacy.config = BoundConfig(self.config, names, self.declared)

        async def listen(self) -> None:
            kinds = real("ataraxiatl.tl.types")
            while not getattr(self.inline, "init_complete", False):
                await asyncio.sleep(3)
            client = self.inline._bot_client

            async def pressed(update: Any) -> None:
                call = await self.inline._callback_query_from_tl(update, getattr(update, "_entities", None) or {})
                if call.data is None or call.data in self.inline._custom_map:
                    return
                for method in get_callback_handlers(self.legacy).values():
                    guard = self.account.guard
                    trusted = call.from_user.id == self.account.id or call.from_user.id in guard.owners
                    if trusted or "everyone" in roles_of(getattr(method, "security", 0)):
                        await settle(method(patched(self.inline._bot_call(call, None))))

            event = real("ataraxiatl").events.Raw(
                types=(kinds.UpdateBotCallbackQuery, kinds.UpdateInlineBotCallbackQuery)
            )
            client.add_event_handler(pressed, event)
            try:
                await asyncio.Event().wait()
            finally:
                client.remove_event_handler(pressed)

        async def on_install(self) -> None:
            old = self.account.db.get(cls.__name__, "__config__")
            for key, value in (old if isinstance(old, dict) else {}).items():
                if key in names:
                    with contextlib.suppress(Exception):
                        self.legacy.config[key] = value
            await flexible(self.legacy.on_dlmod, self.client, self.account.db)

        async def on_load(self) -> None:
            self.legacy.config_complete()
            await flexible(self.legacy.client_ready, self.client, self.account.db)
            for key in dir(cls):
                runner = inspect.getattr_static(cls, key, None)
                if isinstance(runner, InfiniteLoop) and runner.autostart:
                    getattr(self.legacy, key).start()
            if self.inline is not None and get_callback_handlers(self.legacy):
                self.spawn(self.listen())

        async def on_unload(self) -> None:
            await flexible(self.legacy.on_unload)

    def change(key: str) -> Any:
        async def changed(self: Any) -> None:
            item = self.declared._config.get(key) if self.declared else None
            if item and item.on_change:
                await settle(item.on_change())

        return changed

    body = {
        "__module__": name,
        "__qualname__": cls.__name__,
        "__annotations__": {"config": config},
        "config": config,
        "strings": {lang: {k: v for k, v in table.items() if isinstance(v, str)} for lang, table in tables.items()},
        **{hook: change(key) for hook, key in hooks.items()},
        **found,
    }
    Bridge.__module__ = ROOT
    del body["config"]
    return type(cls.__name__, (Bridge,), body)


def hikka_shims() -> dict[str, Any]:
    from ataraxia import _internal, database, pointers, utils, validators
    from ataraxia.api import LoadError, Suspend
    from ataraxia.inline import types as inline_types
    from ataraxia.inline import utils as inline_utils

    loader = Shim(
        f"{ROOT}.loader",
        Module=Legacy,
        Library=Library,
        ModuleConfig=ModuleConfig,
        ConfigValue=ConfigValue,
        LibraryConfig=ModuleConfig,
        ConfigCategory=ConfigCategory,
        LoadError=LoadError,
        SelfUnload=LoadError,
        SelfSuspend=Suspend,
        StopLoop=StopLoop,
        CoreUnloadError=CoreUnloadError,
        CoreOverwriteError=CoreOverwriteError,
        InfiniteLoop=InfiniteLoop,
        Strings=Strings,
        validators=validators,
        loop=loop,
        logger=log,
        command=mark("is_command"),
        watcher=mark("is_watcher"),
        inline_handler=mark("is_inline_handler"),
        callback_handler=mark("is_callback_handler"),
        debug_method=mark("is_debug_method"),
        tag=mark(None),
        raw_handler=raw_handler,
        get_commands=get_commands,
        get_inline_handlers=get_inline_handlers,
        get_callback_handlers=get_callback_handlers,
        get_watchers=get_watchers,
        tds=keep,
        translatable_docstring=keep,
        ratelimit=keep,
        owner=secure(BITS["OWNER"]),
        sudo=secure(BITS["SUDO"]),
        support=secure(BITS["SUPPORT"]),
        group_owner=secure(BITS["GROUP_OWNER"]),
        group_admin=secure(ADMIN),
        group_member=secure(BITS["GROUP_MEMBER"]),
        pm=secure(BITS["PM"]),
        unrestricted=secure(BITS["EVERYONE"]),
        everyone=secure(BITS["EVERYONE"]),
        inline_everyone=secure(BITS["EVERYONE"]),
        security=secure,
        **{name.lower(): secure(bit) for name, bit in BITS.items() if name.startswith("GROUP_ADMIN_")},
    )
    security = Shim(
        f"{ROOT}.security",
        **BITS,
        GROUP_ADMIN=ADMIN,
        ALL=sum(BITS.values()),
        DEFAULT_PERMISSIONS=DEFAULT,
        PUBLIC_PERMISSIONS=BITS["GROUP_OWNER"] | ADMIN | BITS["GROUP_MEMBER"] | BITS["PM"],
        **{
            name: getattr(loader, name)
            for name in ("owner", "sudo", "support", "pm", "unrestricted", "inline_everyone")
        },
    )

    async def answer(message: Any, response: Any = "", *, reply_markup: Any = None, **kwargs: Any) -> Any:
        permission(kwargs)
        if reply_markup is None:
            kwargs.pop("allow", None)
        else:
            kwargs["reply_markup"] = buttons(reply_markup)
        return patched(await utils.answer(message, response, **kwargs))

    def register_placeholder(name: str, callback: Any, description: str = "") -> bool:
        bridge = getattr(getattr(callback, "__self__", None), "_bridge", None)
        if bridge is None or not WORD.fullmatch(name):
            return False

        async def value(data: Any) -> Any:
            return await flexible(callback, data)

        extend(bridge, real("ataraxia.runtime.specs").Placeholder(name.lower(), description or ""), value)
        return True

    def unregister_placeholders(*_: Any) -> bool:
        return True

    helpers = Shim(
        f"{ROOT}.utils",
        **{name: getattr(utils, name) for name in dir(utils) if not name.startswith("__")},
    )
    helpers.__dict__.update(
        answer=answer,
        respond=answer,
        register_placeholder=register_placeholder,
        unregister_placeholders=unregister_placeholders,
        get_display_name=real("ataraxiatl.utils").get_display_name,
        get_peer_id=real("ataraxiatl.utils").get_peer_id,
    )
    kinds = {name: getattr(inline_types, name) for name in dir(inline_types) if not name.startswith("__")}
    kinds.update(HikkaReplyMarkup=Any, HerokuReplyMarkup=Any, GeekInlineQuery=inline_types.InlineQuery, rand=utils.rand)
    own = {
        "Module": Legacy,
        "Library": Library,
        "LoadError": LoadError,
        "SelfUnload": LoadError,
        "SelfSuspend": Suspend,
        "JSONSerializable": Any,
        "ConfigValue": ConfigValue,
        "ModuleConfig": ModuleConfig,
        "StringLoader": Strings,
        "PointerList": pointers.PointerList,
        "PointerDict": pointers.PointerDict,
    }
    client = real("ataraxia.client").CustomTelegramClient
    internal = Shim(f"{ROOT}._internal", normalize_rich_html=str)
    internal.__dict__.update({name: value for name, value in vars(_internal).items() if not name.startswith("__")})
    version = Shim(f"{ROOT}.version", __version__=(2, 0, 0), branch="main")
    main = Shim(f"{ROOT}.main", __version__=(2, 0, 0), heroku=Blank(), hikka=Blank())
    main.__dict__.update(
        {name: value for name, value in vars(real("ataraxia.main")).items() if not name.startswith("__")}
    )
    return {
        "loader": loader,
        "utils": helpers,
        "security": security,
        "validators": validators,
        "types": Shim(f"{ROOT}.types", **kinds, **own),
        "inline": Shim(f"{ROOT}.inline", **kinds),
        "inline.types": Shim(f"{ROOT}.inline.types", **kinds),
        "inline.utils": inline_utils,
        "version": version,
        "main": main,
        "log": Shim(f"{ROOT}.log", HikkaException=HikkaException, HerokuException=HikkaException, logging=logging),
        "tl_cache": Shim(f"{ROOT}.tl_cache", CustomTelegramClient=client),
        "database": database,
        "pointers": pointers,
        "_internal": internal,
        "heroku": Blank(),
        "hikka": Blank(),
        "lost": lost_shim(),
    }


def lost_shim() -> Shim:
    from ataraxiatl import TelegramClient, functions
    from ataraxiatl import types as kinds

    def topic(name: str) -> Any:
        def build(*args: Any, channel: Any = None, **kwargs: Any) -> Any:
            if channel is not None:
                kwargs["peer"] = channel
            return getattr(functions.messages, name)(*args, **kwargs)

        return build

    def url(text: str, url: str, **_: Any) -> Any:
        return kinds.KeyboardInlineButton(text, kinds.InlineButtonTypeUrl(url))

    def data(text: str, data: bytes, **_: Any) -> Any:
        return kinds.KeyboardInlineButton(text, kinds.InlineButtonTypeCallback(data))

    def web(text: str, url: str, **_: Any) -> Any:
        return kinds.KeyboardInlineButton(text, kinds.InlineButtonTypeWebView(url))

    names = ("GetForumTopicsRequest", "CreateForumTopicRequest", "EditForumTopicRequest", "DeleteTopicHistoryRequest")
    return Shim(
        f"{ROOT}.lost",
        KeyboardButtonUrl=url,
        KeyboardButtonCallback=data,
        KeyboardButtonWebView=web,
        sync=TelegramClient,
        **{name: topic(name) for name in names if hasattr(functions.messages, name)},
    )


def aiogram_shims() -> dict[str, Any]:
    from ataraxia.inline import botapi
    from ataraxiatl import errors

    class Errors(Lenient):
        def fallback(self, name: str) -> Any:
            return getattr(errors, f"{name}Error", None) or getattr(errors, name, None) or type(name, (Exception,), {})

    class Types(Lenient):
        def fallback(self, name: str) -> Any:
            return type(name, (botapi.BotApiObject,), {})

    class InputFile:
        def __new__(cls, path: Any, filename: str | None = None) -> Any:
            if isinstance(path, (str, Path)):
                return botapi.FSInputFile(path, filename)
            data = path if isinstance(path, bytes) else path.read()
            return botapi.BufferedInputFile(data, filename or getattr(path, "name", None) or "file")

    def positional(base: type) -> type:
        def __init__(self: Any, *args: Any, **kwargs: Any) -> None:
            base.__init__(self, **dict(zip(base._fields, args, strict=False)), **kwargs)

        return type(base.__name__, (base,), {"__init__": __init__})

    kinds = {
        name: positional(value)
        if name.startswith(("Inline", "Input", "Keyboard")) and hasattr(value, "_fields")
        else value
        for name, value in vars(botapi).items()
        if isinstance(value, type)
    }

    class InlineKeyboardMarkup(botapi.InlineKeyboardMarkup):
        def __init__(self, row_width: int = 3, inline_keyboard: Any = None, **_: Any) -> None:
            super().__init__(inline_keyboard=[list(row) for row in inline_keyboard or []])
            self.row_width = row_width

        def add(self, *items: Any) -> Any:
            for start in range(0, len(items), self.row_width):
                self.inline_keyboard.append(list(items[start : start + self.row_width]))
            return self

        def row(self, *items: Any) -> Any:
            self.inline_keyboard.append(list(items))
            return self

        def insert(self, item: Any) -> Any:
            if self.inline_keyboard and len(self.inline_keyboard[-1]) < self.row_width:
                self.inline_keyboard[-1].append(item)
                return self
            return self.row(item)

    kinds["InlineKeyboardMarkup"] = InlineKeyboardMarkup
    offered = Types(f"{ROOT}.aiogram.types", **kinds)
    offered.InputFile = offered.InputMediaFile = InputFile
    offered.ParseMode = types.SimpleNamespace(HTML="HTML", MARKDOWN="Markdown", MARKDOWN_V2="MarkdownV2")
    failures = Errors(
        f"{ROOT}.aiogram.exceptions", TelegramBadRequest=errors.BadRequestError, TelegramAPIError=errors.RPCError
    )
    failures.TelegramForbiddenError = errors.ForbiddenError
    failures.TelegramRetryAfter = failures.RetryAfter = errors.FloodWaitError

    def escape(value: Any) -> str:
        return real("ataraxia.utils").escape_html(str(value))

    markdown = Shim(
        f"{ROOT}.aiogram.utils.markdown",
        quote_html=escape,
        hlink=lambda title, url: f'<a href="{url}">{escape(title)}</a>',
    )
    for name, tag in (("hbold", "b"), ("hitalic", "i"), ("hcode", "code"), ("hpre", "pre"), ("hunderline", "u")):
        setattr(markdown, name, lambda *items, tag=tag, sep=" ": f"<{tag}>{escape(sep.join(map(str, items)))}</{tag}>")
    enums = Shim(f"{ROOT}.aiogram.enums", ParseMode=offered.ParseMode)
    return {
        "aiogram": Shim(
            f"{ROOT}.aiogram", Bot=real("ataraxia.inline.bot").InlineBot, types=offered, __version__="3.0.0"
        ),
        "aiogram.types": offered,
        "aiogram.types.inline_keyboard": offered,
        "aiogram.types.message": offered,
        "aiogram.exceptions": failures,
        "aiogram.enums": enums,
        "aiogram.utils": Shim(f"{ROOT}.aiogram.utils"),
        "aiogram.utils.exceptions": failures,
        "aiogram.utils.markdown": markdown,
    }


def is_mcub(text: str, tree: ast.Module) -> bool:
    def begins(name: str | None) -> bool:
        return (name or "").split(".")[0] in ("core", "core_inline", "mcub_utils", "cubkit")

    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(begins(item.name) for item in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and not node.level and begins(node.module):
            return True
    return any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "register"
        and [item.arg for item in node.args.args][:1] in (["kernel"], ["k"], ["client"])
        for node in tree.body
    )


def wrap_mcub(text: str, tree: ast.Module) -> dict[str, bytes]:
    cls = main_class(tree)
    body = cls.body if cls else []
    name = literal(assigned(body, "name")) or header(text, "name") or (cls.name if cls else "module")
    description = literal(assigned(body, "description"))
    if isinstance(description, dict):
        description = description.get("en") or next(iter(description.values()), "")
    needs = literal(assigned(body, "dependencies")) or []
    meta = {
        "id": identifier(str(name), cls.name if cls else "module"),
        "name": name,
        "version": literal(assigned(body, "version")) or header(text, "version"),
        "author": literal(assigned(body, "author")) or header(text, "author", "developer"),
        "description": description or header(text, "description"),
        "banner": literal(assigned(body, "banner_url")) or header(text, "banner_url", "banner"),
        "dependencies": wanted([*listed(text, "requires", r"[A-Za-z0-9].*"), *(str(item) for item in needs if item)]),
    }
    code = Rewriter(text, tree, "mcub").run() + f"\n\n__fheta_main__ = {cls.name if cls else None}\n"
    return package(meta, "mcub", {"source.py": code.encode()})


class Forward:
    def __init__(self, inner: Any) -> None:
        self._inner = inner

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__"):
            raise AttributeError(name)
        return getattr(self._inner, name)


def to_dicts(markup: Any, kernel: Any) -> Any:
    if markup is None:
        return None
    if hasattr(markup, "rows"):
        markup = [row.buttons for row in markup.rows]
    if not isinstance(markup, (list, tuple)):
        markup = [[markup]]
    elif not any(isinstance(row, (list, tuple)) or hasattr(row, "buttons") for row in markup):
        markup = [markup]
    return [
        [
            made
            for item in (getattr(row, "buttons", row) if not isinstance(row, dict) else [row])
            if (made := to_dict(item, kernel))
        ]
        for row in markup
    ]


def to_dict(button: Any, kernel: Any) -> dict[str, Any] | None:
    if isinstance(button, dict):
        button = dict(button)
        for key in ("callback", "handler"):
            if callable(button.get(key)):
                button[key] = kernel.pressable(button[key])
        if button.get("type") == "url" or "url" in button:
            return {"text": button["text"], "url": button["url"]}
        if isinstance(button.get("data"), bytes):
            button["data"] = button["data"].decode(errors="replace")
        return button
    button = getattr(button, "button", button)
    kind = getattr(button, "type", None)
    text = getattr(button, "text", "")
    for name, key in (("url", "url"), ("data", "data"), ("query", "switch"), ("copy_text", "copy")):
        value = getattr(kind, name, None)
        if value is None:
            value = getattr(button, name, None)
        if value is None:
            continue
        if key == "data":
            return {"text": text, "data": value.decode(errors="replace") if isinstance(value, bytes) else str(value)}
        if key == "switch":
            same = getattr(kind, "same_peer", getattr(button, "same_peer", False))
            return {"text": text, "switch_inline_query_current_chat" if same else "switch_inline_query": value}
        return {"text": text, key: value}
    return None


def cleaned(kwargs: dict[str, Any]) -> dict[str, Any]:
    if kwargs.pop("as_html", False):
        kwargs["parse_mode"] = "html"
    for key in ("reply_markup", "buttons"):
        if kwargs.get(key) is None:
            kwargs.pop(key, None)
    return kwargs


class Event(Forward):
    def __init__(self, message: Any, kernel: Any) -> None:
        super().__init__(message)
        self._kernel = kernel
        self.message = self.original_update = message
        self.pattern_match = None

    @property
    def text(self) -> str:
        return getattr(self._inner, "raw_text", None) or getattr(self._inner, "text", None) or ""

    raw_text = text

    def _wrap(self, result: Any) -> Any:
        return Event(result, self._kernel) if hasattr(result, "peer_id") else result

    async def edit(self, text: Any = "", *args: Any, **kwargs: Any) -> Any:
        kwargs = cleaned(kwargs)
        markup = kwargs.pop("buttons", None) or kwargs.pop("reply_markup", None)
        file = kwargs.pop("file", None)
        utils = real("ataraxia.utils")
        if markup:
            return await self._kernel.show(self._inner, str(text or ""), markup, file, kwargs)
        if file is not None:
            return self._wrap(await utils.answer_file(self._inner, file, str(text or ""), **kwargs))
        return self._wrap(await utils.answer(self._inner, str(text or ""), **kwargs))

    async def reply(self, text: Any = "", *args: Any, **kwargs: Any) -> Any:
        return await self._send(self._inner.reply, text, args, kwargs)

    async def respond(self, text: Any = "", *args: Any, **kwargs: Any) -> Any:
        return await self._send(self._inner.respond, text, args, kwargs)

    async def _send(self, method: Any, text: Any, args: Any, kwargs: dict[str, Any]) -> Any:
        kwargs = cleaned(kwargs)
        markup = kwargs.pop("buttons", None) or kwargs.pop("reply_markup", None)
        if markup:
            return await self._kernel.show(
                self._inner.chat_id, str(text or ""), markup, kwargs.pop("file", None), kwargs
            )
        return self._wrap(await method(text, *args, **kwargs))

    async def reply_rich(self, text: str = "", **kwargs: Any) -> Any:
        return self._wrap(await real("ataraxia.utils").answer(self._inner, text))

    edit_rich = answer = reply_rich

    def no_owner(self) -> bool:
        return self._inner.sender_id != self._kernel.ADMIN_ID


class Press(Forward):
    def __init__(self, call: Any, kernel: Any) -> None:
        super().__init__(call)
        self._kernel = kernel
        data = getattr(call, "data", None)
        self.data = data.encode() if isinstance(data, str) else data or b""
        user = getattr(call, "from_user", None)
        self.sender_id = getattr(user, "id", None)
        self.sender = user
        message = getattr(call, "message", None)
        self.chat_id = getattr(getattr(message, "chat", None), "id", None) or getattr(call, "chat_id", None)
        self.message_id = self.id = getattr(message, "message_id", None) or getattr(call, "inline_message_id", None)

    @property
    def query(self) -> Any:
        return self

    async def answer(self, text: Any = None, *, alert: bool = False, **_: Any) -> Any:
        if hasattr(self._inner, "answer"):
            return await self._inner.answer(str(text or ""), show_alert=alert)
        return None

    async def edit(self, text: Any = None, *_: Any, **kwargs: Any) -> Any:
        markup = kwargs.pop("buttons", None) or kwargs.pop("reply_markup", None)
        media = {key: kwargs[key] for key in ("photo", "gif", "video", "audio") if isinstance(kwargs.get(key), str)}
        if isinstance(kwargs.get("file"), str) and kwargs["file"].startswith("http"):
            media["photo"] = kwargs["file"]
        await self._inner.edit(str(text or ""), reply_markup=to_dicts(markup, self._kernel) or [], **media)
        return self

    async def delete(self, *_: Any, **__: Any) -> Any:
        return await self._inner.delete()

    async def get_sender(self) -> Any:
        return await self._kernel.client.get_entity(self.sender_id)

    async def respond(self, text: str, **kwargs: Any) -> Any:
        return await self._kernel.client.send_message(self.chat_id, text, **cleaned(kwargs))

    reply = respond


class Builder:
    def __init__(self, kernel: Any) -> None:
        self._kernel = kernel

    async def article(self, title: str, description: str | None = None, *, text: Any = None, **kwargs: Any) -> Any:
        from ataraxia.inline import botapi

        return botapi.InlineQueryResultArticle(
            id=str(kwargs.get("id") or real("ataraxia.utils").rand(10)),
            title=title,
            description=description,
            thumbnail_url=getattr(kwargs.get("thumb"), "url", kwargs.get("thumb")),
            input_message_content=botapi.InputTextMessageContent(
                message_text=str(text or title),
                parse_mode="HTML",
                disable_web_page_preview=not kwargs.get("link_preview", True),
            ),
            reply_markup=self._markup(kwargs.get("buttons")),
        )

    async def photo(self, file: Any, *, text: str = "", **kwargs: Any) -> Any:
        from ataraxia.inline import botapi

        return botapi.InlineQueryResultPhoto(
            id=str(kwargs.get("id") or real("ataraxia.utils").rand(10)),
            photo_url=str(file),
            thumbnail_url=str(file),
            caption=text,
            parse_mode="HTML",
            reply_markup=self._markup(kwargs.get("buttons")),
        )

    def _markup(self, markup: Any) -> Any:
        made = to_dicts(markup, self._kernel)
        return self._kernel.manager.generate_markup(buttons(made)) if made else None


class Query(Forward):
    def __init__(self, query: Any, kernel: Any) -> None:
        super().__init__(query)
        self.text = self.query_text = getattr(query, "query", "") or ""
        self.args = getattr(query, "args", "") or ""
        self.sender_id = getattr(getattr(query, "from_user", None), "id", None)
        self.query = types.SimpleNamespace(user_id=self.sender_id, query=self.text, query_id=getattr(query, "id", None))
        self.builder = Builder(kernel)
        self.pattern_match = None

    async def answer(self, results: Any = None, cache_time: int = 0, **_: Any) -> Any:
        ready = [await settle(item) for item in results or []]
        return await self._inner.answer(ready, cache_time=cache_time)


class Translations(dict):
    def __init__(self, source: Any = None, table: dict[str, Any] | None = None, *_: Any) -> None:
        table = table if isinstance(table, dict) else source if isinstance(source, dict) else {}
        nested = bool(table) and all(isinstance(value, dict) for value in table.values())
        self._tables = table if nested else {"en": table}
        config = getattr(source, "config", None)
        self._kernel = source if config is not None else None
        super().__init__(
            self._tables.get(self.locale) or self._tables.get("en") or next(iter(self._tables.values()), {})
        )

    @property
    def locale(self) -> str:
        return str(self._kernel.config.get("language", "en")) if self._kernel else "en"

    def _find(self, key: str) -> Any:
        for language in (self.locale, "en", "ru", *self._tables):
            if key in (self._tables.get(language) or {}):
                return self._tables[language][key]
        raise KeyError(key)

    def __getitem__(self, key: str) -> Any:
        try:
            return self._find(key)
        except KeyError:
            return f"[{key}]"

    def get(self, key: str, default: Any = None) -> Any:
        try:
            return self._find(key)
        except KeyError:
            return default

    def __call__(self, key: str, default: Any = None, **values: Any) -> Any:
        text = self.get(key, default if default is not None else f"[{key}]")
        if not values or not isinstance(text, str):
            return text
        return re.sub(r"\{(\w+)\}", lambda found: str(values.get(found[1], found[0])), text)

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        return self[name]


class Cache:
    def __init__(self) -> None:
        self._items: dict[Any, tuple[float, Any]] = {}

    def set(self, key: Any, value: Any, ttl: float | None = None) -> None:
        self._items[key] = (time.monotonic() + ttl if ttl else float("inf"), value)

    def get(self, key: Any, default: Any = None) -> Any:
        until, value = self._items.get(key, (0.0, default))
        if until > time.monotonic():
            return value
        self._items.pop(key, None)
        return default

    def delete(self, key: Any) -> None:
        self._items.pop(key, None)

    def clear(self) -> None:
        self._items.clear()


class KernelConfig(dict):
    def __init__(self, bridge: Any) -> None:
        super().__init__(bridge.account.db.get("mcub", "config") or {})
        self._bridge = bridge

    def get(self, key: str, default: Any = None) -> Any:
        if key in ("language", "lang"):
            return self._bridge.account.languages[0]
        if key in ("command_prefix", "prefix"):
            return self._bridge.account.prefix
        return super().get(key, default)

    def __missing__(self, key: str) -> Any:
        value = self.get(key)
        if value is None:
            raise KeyError(key)
        return value

    def save(self) -> None:
        self._bridge.account.db.set("mcub", "config", json.loads(json.dumps(dict(self), default=str)))


class Loop:
    def __init__(self, kernel: Any, func: Any, interval: float, autostart: bool, wait_before: bool) -> None:
        self.func = func
        self.interval = interval
        self.autostart = autostart
        self.wait_before = wait_before
        self._kernel = kernel
        self._task: Any = None

    @property
    def status(self) -> bool:
        return self._task is not None and not self._task.done()

    is_running = running = status

    def start(self) -> None:
        if not self.status:
            self._task = self._kernel.bridge.spawn(self._run())

    def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
        self._task = None

    def restart(self) -> None:
        self.stop()
        self.start()

    async def _run(self) -> None:
        if self.wait_before:
            await asyncio.sleep(self.interval)
        while True:
            try:
                await flexible(self.func, self._kernel)
            except Exception:
                log.exception("Loop %s failed", getattr(self.func, "__name__", "loop"))
            await asyncio.sleep(max(self.interval, 0.1))


class Register:
    def __init__(self, kernel: Any) -> None:
        self._kernel = kernel
        self.installs: list[Any] = []
        self.loads: list[Any] = []
        self.removals: list[Any] = []
        self.loops: list[Loop] = []

    def command(self, pattern: str, **kwargs: Any) -> Any:
        prefix = re.escape(self._kernel.custom_prefix)
        name = (
            re.sub(rf"^(\^|\\)?({prefix}|\\?\.)?", "", pattern)
            .removesuffix("$")
            .split("(")[0]
            .split("\\")[0]
            .strip()
            .lower()
        )

        def decorate(func: Any) -> Any:
            if not WORD.fullmatch(name):
                return func
            given = kwargs.get("alias") or kwargs.get("aliases") or ()
            given = [given] if isinstance(given, str) else given
            aliases = tuple(item.lower() for item in given if WORD.fullmatch(str(item)) and item.lower() != name)

            async def call(message: Any, _: str = "") -> Any:
                return await settle(func(Event(message, self._kernel)))

            spec = real("ataraxia.runtime.specs").Command(
                name, aliases, (), False, None, self._kernel.describe(kwargs, func)
            )
            extend(self._kernel.bridge, spec, call)
            return func

        return decorate

    def watcher(self, func: Any = None, bot_client: bool = False, module: Any = None, **tags: Any) -> Any:
        def decorate(target: Any) -> Any:
            if bot_client:
                return target

            async def watch(message: Any) -> Any:
                return await settle(target(Event(message, self._kernel)))

            extend(self._kernel.bridge, real("ataraxia.runtime.specs").Watcher(sieve(tags)), watch)
            return target

        if isinstance(func, str):
            tags.setdefault("regex", func)
        return decorate(func) if callable(func) else decorate

    def event(self, kind: str, *args: Any, bot_client: bool = False, module: Any = None, **kwargs: Any) -> Any:
        events = real("ataraxiatl").events
        names = {
            "newmessage": "NewMessage",
            "message": "NewMessage",
            "messageedited": "MessageEdited",
            "edited": "MessageEdited",
            "messagedeleted": "MessageDeleted",
            "deleted": "MessageDeleted",
            "userupdate": "UserUpdate",
            "chataction": "ChatAction",
            "action": "ChatAction",
            "callbackquery": "CallbackQuery",
            "inlinequery": "InlineQuery",
            "raw": "Raw",
        }
        builder = getattr(events, names.get(str(kind).lower().replace("_", ""), "NewMessage"))

        def decorate(func: Any) -> Any:
            self._kernel.attach(func, builder(*args, **kwargs), bot_client)
            return func

        return decorate

    def loop(self, interval: float = 60, autostart: bool = True, wait_before: bool = False, module: Any = None) -> Any:
        def decorate(func: Any) -> Loop:
            made = Loop(self._kernel, func, interval, autostart, wait_before)
            self.loops.append(made)
            return made

        return decorate

    def _note(self, store: list[Any], func: Any) -> Any:
        if callable(func):
            store.append(func)
            return func
        return lambda target: self._note(store, target)

    def on_load(self, func: Any = None) -> Any:
        return self._note(self.loads, func)

    method = on_load

    def on_install(self, func: Any = None) -> Any:
        return self._note(self.installs, func)

    def uninstall(self, func: Any = None) -> Any:
        return self._note(self.removals, func)

    on_uninstall = uninstall

    def owner(self, func: Any = None, only_admin: bool = False) -> Any:
        return func if callable(func) else lambda target: target

    def bot_command(self, pattern: str, **kwargs: Any) -> Any:
        name = pattern.lstrip("/^\\").split()[0].lower()

        def decorate(func: Any) -> Any:
            async def call(message: Any) -> Any:
                words = str(getattr(message, "text", "") or "").split()
                if words and words[0].lower().split("@")[0] == f"/{name}":
                    await settle(func(Event(message, self._kernel)))

            extend(self._kernel.bridge, real("ataraxia.runtime.specs").BotEvent("message"), call)
            return func

        return decorate

    def guest_command(self, pattern: str, **kwargs: Any) -> Any:
        return lambda func: func

    def message_proxy(self, message: Any, original_event: Any = None) -> Event:
        return Event(message, self._kernel)

    async def invoke(self, command: str, args: str | None = None, chat_id: Any = None, **_: Any) -> Any:
        return await self._kernel.bridge.invoke(command, args or "", peer=chat_id)

    def get_commands(self) -> dict[str, Any]:
        found = self._kernel.bridge.account.loader.registry.all(real("ataraxia.runtime.specs").Command)
        return {handler.spec.name: handler.call for handler in found}


class Palette:
    def __getattr__(self, name: str) -> str:
        return ""


class Kernel:
    Colors = Palette()
    VERSION = "1.5.0"

    def __init__(self, bridge: Any, name: str) -> None:
        self.bridge = bridge
        self.name = name
        self.client = bridge.client
        self.ADMIN_ID = bridge.account.id
        self.logger = logging.getLogger(f"fheta_compat.{bridge.meta.id}")
        self.config = KernelConfig(bridge)
        self.cache = Cache()
        self.register = Register(self)
        self.db_manager = self
        self.db_conn = None
        self.log_chat_id = None
        self.current_loading_module = name
        self.loaded_modules: dict[str, Any] = {}
        self.system_modules: dict[str, Any] = {}
        self.command_handlers: dict[str, Any] = {}
        self.MODULES_LOADED_DIR = str(bridge.data_dir())
        self.silent_tags_blocked: dict[Any, Any] = {}
        self.silent_tags_ratelimit: dict[Any, Any] = {}
        self.silent_tags_fw_protect: dict[Any, Any] = {}
        self.silent_tags_fw_protect_limit = 30
        self.scheduler = types.SimpleNamespace(add_daily_task=self.daily, add_interval_task=self.every)
        self.inline = Forms(self)
        self._clicks: list[tuple[bytes, Any]] = []
        self._events: list[tuple[Any, Any, Any]] = []
        self._answer: Any = None

    @property
    def custom_prefix(self) -> str:
        return self.bridge.account.prefix

    @property
    def aliases(self) -> dict[str, str]:
        return self.bridge.account.loader.registry.aliases

    @property
    def manager(self) -> Any:
        return self.bridge.inline

    @property
    def bot_client(self) -> Any:
        return getattr(self.manager, "_bot_client", None)

    def get_prefix_for_sender(self, sender: Any) -> str:
        return self.bridge.account.prefix_of(sender)

    def describe(self, kwargs: dict[str, Any], func: Any) -> str:
        docs = dict(kwargs["doc"]) if isinstance(kwargs.get("doc"), dict) else {}
        docs.update({key.removeprefix("doc_"): value for key, value in kwargs.items() if key.startswith("doc_")})
        for language in (*self.bridge.account.languages, "en", *docs):
            language = {"ua": "uk"}.get(language, language)
            if isinstance(docs.get(language), str):
                return docs[language]
        return inspect.getdoc(getattr(func, "__original__", func)) or ""

    def pressable(self, func: Any) -> Any:
        if getattr(func, "_mcub", False):
            return func

        async def call(event: Any, *args: Any, **kwargs: Any) -> Any:
            return await settle(func(Press(event, self), *args, **kwargs))

        call._mcub = call._fheta = True
        return call

    async def show(self, target: Any, text: str, markup: Any, file: Any = None, extra: Any = None) -> Any:
        made = to_dicts(markup, self) or []
        media = {"photo": file} if isinstance(file, str) and file.startswith("http") else {}
        if self.manager is None or not getattr(self.manager, "init_complete", False):
            return await real("ataraxia.utils").answer(target, text) if hasattr(target, "edit") else None
        form = await Inline(self.manager).form(text, target, made, **media)
        return Press(form, self) if form else form

    def attach(self, func: Any, event: Any, bot: bool) -> None:
        async def deliver(update: Any) -> None:
            await settle(func(update))

        async def connect() -> None:
            while bot and not getattr(self.manager, "init_complete", False):
                await asyncio.sleep(3)
            client = self.bot_client if bot else self.client
            client.add_event_handler(deliver, event)
            self._events.append((client, deliver, event))

        self.bridge.spawn(connect())

    def register_callback_handler(self, pattern: Any, handler: Any) -> None:
        self._clicks.append((pattern.encode() if isinstance(pattern, str) else pattern, handler))
        if len(self._clicks) == 1:
            kinds = real("ataraxiatl.tl.types")
            event = real("ataraxiatl").events.Raw(
                types=(kinds.UpdateBotCallbackQuery, kinds.UpdateInlineBotCallbackQuery)
            )
            self.attach(self._clicked, event, True)

    async def _clicked(self, update: Any) -> None:
        call = await self.manager._callback_query_from_tl(update, getattr(update, "_entities", None) or {})
        data = call.data.encode() if isinstance(call.data, str) else call.data or b""
        if call.data in self.manager._custom_map:
            return
        if call.from_user.id != self.ADMIN_ID and call.from_user.id not in self.bridge.account.guard.owners:
            return
        for pattern, handler in self._clicks:
            if re.match(pattern, data):
                await settle(handler(Press(patched(self.manager._bot_call(call, None)), self)))

    def register_inline_handler(self, pattern: str, handler: Any) -> None:
        name = str(pattern).strip("^$ ").split()[0].lower()
        if not WORD.fullmatch(name):
            return

        async def call(query: Any) -> Any:
            return await settle(handler(Query(query, self)))

        extend(self.bridge, real("ataraxia.runtime.specs").InlineQuery(name, (), ""), call)

    def register_command(self, pattern: str, func: Any = None, **kwargs: Any) -> Any:
        decorate = self.register.command(pattern, **kwargs)
        return decorate(func) if callable(func) else decorate

    def unregister_module_commands(self, *_: Any) -> None:
        return None

    def add_middleware(self, *_: Any) -> None:
        return None

    async def inline_form(
        self,
        chat_id: Any,
        title: str = "",
        fields: Any = None,
        buttons: Any = None,
        auto_send: bool = True,
        ttl: int = 200,
        **kwargs: Any,
    ) -> Any:
        lines = [str(kwargs.pop("rich_text", None) or title)]
        if isinstance(fields, dict):
            lines += [f"{key}: {value}" for key, value in fields.items()]
        elif isinstance(fields, list):
            lines += [f"Field {index}: {value}" for index, value in enumerate(fields, 1)]
        target = getattr(chat_id, "_inner", chat_id)
        file = next((kwargs[key] for key in ("media", "photo", "gif", "file") if kwargs.get(key)), None)
        form = await self.show(target, "\n".join(lines), buttons, file)
        return bool(form), form

    async def inline_query_and_click(
        self, chat_id: Any, query: str, bot_username: str | None = None, result_index: int = 0, **_: Any
    ) -> Any:
        found = await self.client.inline_query(bot_username or self.manager.bot_username, query)
        return (True, await found[result_index].click(chat_id)) if found else (False, None)

    def is_bot_available(self) -> bool:
        return bool(self.manager is not None and getattr(self.manager, "init_complete", False))

    def is_admin(self, user: Any) -> bool:
        return user == self.ADMIN_ID or user in self.bridge.account.guard.owners

    def should_deliver_module_event(self, *_: Any, **__: Any) -> bool:
        return True

    def lookup_module(self, name: str, **_: Any) -> Any:
        found = getattr(self.bridge.modules.find(name), "instance", None)
        return getattr(found, "legacy", found)

    async def db_get(self, section: str, key: str, default: Any = None) -> Any:
        return self.bridge.account.db.get(f"mcub.{section}", key, default)

    async def db_set(self, section: str, key: str, value: Any) -> Any:
        return self.bridge.account.db.set(f"mcub.{section}", key, value)

    async def db_delete(self, section: str, key: str) -> Any:
        return self.bridge.account.db.unset(f"mcub.{section}", key)

    async def db_get_module_keys(self, section: str) -> list[str]:
        return list(dict.get(self.bridge.account.db, f"mcub.{section}", {}))

    async def get_module_config(self, name: str, default: Any = None) -> Any:
        value = await self.db_get("module_configs", name)
        return value if value is not None else {} if default is None else default

    async def save_module_config(self, name: str, values: Any) -> bool:
        await self.db_set("module_configs", name, json.loads(json.dumps(dict(values), default=str)))
        return True

    async def set_module_config_key(self, name: str, key: str, value: Any) -> bool:
        return await self.save_module_config(name, {**await self.get_module_config(name), key: value})

    def store_module_config_schema(self, *_: Any) -> None:
        return None

    def save_config(self, *_: Any) -> None:
        self.config.save()

    async def handle_error(self, error: BaseException, *_: Any, **kwargs: Any) -> None:
        self.logger.error("%s", kwargs.get("message") or kwargs.get("source") or "Error", exc_info=error)

    async def log_error(self, text: Any, *_: Any) -> None:
        self.logger.error("%s", text)

    async def send_log_message(self, text: Any, *_: Any) -> bool:
        self.logger.info("%s", text)
        return False

    log_info = log_module = log_network = log_warning = send_log_message

    def cprint(self, text: Any, *_: Any) -> None:
        self.logger.info("%s", text)

    async def edit_with_html(self, event: Any, text: str, **kwargs: Any) -> Any:
        return await Event(getattr(event, "_inner", event), self).edit(text, parse_mode="html", **kwargs)

    reply_with_html = edit_with_html

    async def daily(self, func: Any, hour: int = 0, minute: int = 0, *_: Any) -> None:
        async def run() -> None:
            while True:
                now = time.localtime()
                await asyncio.sleep(
                    ((hour - now.tm_hour) * 3600 + (minute - now.tm_min) * 60 - now.tm_sec) % 86400 or 86400
                )
                await settle(func())

        self.bridge.spawn(run())

    async def every(self, func: Any, seconds: float, *_: Any) -> None:
        async def run() -> None:
            while True:
                await asyncio.sleep(seconds)
                await settle(func())

        self.bridge.spawn(run())

    def close(self) -> None:
        for client, func, event in self._events:
            with contextlib.suppress(Exception):
                client.remove_event_handler(func, event)
        self._events.clear()

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__") or name in ("bridge", "logger"):
            raise AttributeError(name)
        raise AttributeError(f"Kernel has no {name} here")


class Forms:
    def __init__(self, kernel: Any) -> None:
        self._kernel = kernel

    @property
    def bot(self) -> Any:
        return self._kernel.bot_client

    async def form(self, text: Any = "", message: Any = None, reply_markup: Any = None, **kwargs: Any) -> Any:
        if hasattr(text, "_inner") or isinstance(text, int):
            text, message = message, text
        markup = reply_markup or kwargs.pop("buttons", None)
        return await self._kernel.inline_form(message, text, buttons=markup, **kwargs)

    rich_form = form


class ButtonFactory:
    def __init__(self, kernel: Any) -> None:
        self._kernel = kernel
        self.rich = self

    def inline(
        self,
        text: str,
        callback_func: Any = None,
        *,
        args: Any = (),
        kwargs: Any = None,
        data: Any = None,
        pass_event: bool = True,
        **_: Any,
    ) -> dict[str, Any]:
        if not callable(callback_func):
            return {"text": text, "data": callback_func or data or text}
        given = (*args, *((data,) if data is not None else ()))

        async def call(event: Any, *more: Any, **named: Any) -> Any:
            press = Press(event, self._kernel)
            return await settle(callback_func(*((press,) if pass_event else ()), *more, **named))

        call._mcub = call._fheta = True
        return {"text": text, "callback": call, "args": given, "kwargs": kwargs or {}}

    def input(self, text: str, handler: Any, *, placeholder: str = "", data: Any = None, **_: Any) -> dict[str, Any]:
        async def call(event: Any, query: str, *more: Any) -> Any:
            press = Press(event, self._kernel)
            return await settle(handler(press, query, data) if data is not None else handler(press, query, *more))

        call._mcub = call._fheta = True
        return {"text": text, "input": placeholder or text, "handler": call}

    def url(self, text: str, url: str, **_: Any) -> dict[str, Any]:
        return {"text": text, "url": url}

    def switch(self, text: str, query: str = "", *, same_peer: bool = True, **_: Any) -> dict[str, Any]:
        return {"text": text, "switch_inline_query_current_chat" if same_peer else "switch_inline_query": query}

    def copy(self, text: str, value: str, **_: Any) -> dict[str, Any]:
        return {"text": text, "copy": value}

    def row(self, *items: Any) -> list[Any]:
        return list(items)


def noted(kind: str) -> Any:
    def declare(*args: Any, **kwargs: Any) -> Any:
        def decorate(func: Any) -> Any:
            func._mcub_marks = [*getattr(func, "_mcub_marks", []), (kind, args, kwargs)]
            return func

        if len(args) == 1 and callable(args[0]) and not kwargs:
            func, args = args[0], ()
            return decorate(func)
        return decorate

    return declare


class ModuleBase:
    name: str = "Unnamed"
    version: str = "1.0.0"
    author: str = "unknown"
    description: Any = {}
    dependencies: Any = []
    banner_url: Any = None
    strings: Any = {}
    config: Any = None

    def __init__(self, *_: Any, **__: Any) -> None:
        return None

    def _attach(self, kernel: Kernel) -> None:
        self.kernel = kernel
        self.client = kernel.client
        self.log = kernel.logger
        self.db = kernel
        self.cache = kernel.cache
        self.subinline = kernel.inline
        self._register = kernel.register
        self.Button = ButtonFactory(kernel)
        self._loops: list[Loop] = []
        self.strings = (
            Translations(kernel, type(self).strings) if isinstance(type(self).strings, dict) else type(self).strings
        )
        if isinstance(self.strings, Translations) and not isinstance(type(self).strings, Translations):
            self.strings._kernel = kernel
        if hasattr(type(self).config, "bind_owner"):
            self.config = type(self).config
            self.config.bind_owner(self)

    def get_prefix(self, event: Any = None) -> str:
        return self.kernel.custom_prefix

    def get_lang(self) -> str:
        return self.kernel.config.get("language", "en")

    def args(self, event: Any) -> Any:
        return Arguments(event.text, self.get_prefix())

    def args_raw(self, event: Any) -> str:
        return (event.text.split(maxsplit=1) + [""])[1] if event.text else ""

    def args_html(self, event: Any) -> str:
        return real("ataraxia.utils").get_args_html(getattr(event, "_inner", event))

    async def edit(self, event: Any, text: str, **kwargs: Any) -> Any:
        if hasattr(event, "peer_id") and not isinstance(event, Forward):
            event = Event(event, self.kernel)
        return await event.edit(text, **kwargs)

    answer = edit

    async def reply(self, event: Any, text: str, **kwargs: Any) -> Any:
        return await event.reply(text, **kwargs)

    async def inline(self, chat_id: Any, title: str, fields: Any = None, buttons: Any = None, **kwargs: Any) -> Any:
        return await self.kernel.inline_form(chat_id, title, fields, buttons, **kwargs)

    async def invoke(self, command: str, args: str | None = None, chat_id: Any = None, **_: Any) -> Any:
        return await self.kernel.register.invoke(command, args, chat_id)

    def lookup_module(self, name: str, **_: Any) -> Any:
        return self.kernel.lookup_module(name)

    def require_module(self, name: str, **_: Any) -> Any:
        found = self.lookup_module(name)
        if found is None:
            raise LookupError(f"Required module '{name}' is not loaded")
        return found

    async def save_config(self) -> None:
        if self.config is not None:
            await self.kernel.save_module_config(self.name, self.config.to_dict())

    async def on_load(self) -> None:
        return None

    async def on_unload(self) -> None:
        return None

    async def on_install(self) -> None:
        return None

    async def on_config_update(self, key: str, old_value: Any, new_value: Any) -> None:
        return None


class Check:
    def __init__(self, default: Any = None, **_: Any) -> None:
        self.default = default

    def validate(self, value: Any) -> Any:
        return value


class CubConfig(dict):
    def __init__(self, *items: Any, **_: Any) -> None:
        super().__init__()
        self._config = {item.key: item for item in items if isinstance(item, CubValue)}
        self._owner: Any = None
        for key, item in self._config.items():
            super().__setitem__(key, item.default)

    def bind_owner(self, owner: Any) -> None:
        self._owner = owner

    def __setitem__(self, key: str, value: Any) -> None:
        super().__setitem__(key, value)
        if self._owner is not None:
            self._owner.kernel.bridge.keep(self)

    def to_dict(self) -> dict[str, Any]:
        return dict(self)

    def from_dict(self, values: Any) -> None:
        for key, value in (values or {}).items():
            if key in self._config:
                super().__setitem__(key, value)

    def update(self, *args: Any, **kwargs: Any) -> None:
        for key, value in dict(*args, **kwargs).items():
            self[key] = value

    def reset_to_defaults(self, *keys: str, **_: Any) -> None:
        for key in keys or self._config:
            self[key] = self._config[key].default

    @property
    def schema(self) -> dict[str, Any]:
        return {key: {"default": item.default} for key, item in self._config.items()}


class CubValue:
    def __init__(
        self,
        key: str,
        default: Any = None,
        description: Any = None,
        validator: Any = None,
        hidden: bool = False,
        on_change: Any = None,
        **_: Any,
    ) -> None:
        if isinstance(description, Check):
            description, validator = None, description
        self.key = key
        self.default = default
        self.description = description
        self.validator = validator
        self.hidden = hidden or type(validator).__name__ in ("Secret", "Hidden")
        self.on_change = on_change


class Arguments:
    def __init__(self, text: str, prefix: str = ".") -> None:
        words = str(text or "").split()
        self.command = words[0].removeprefix(prefix) if words else ""
        self.raw = self.raw_args = (str(text or "").split(maxsplit=1) + [""])[1] if words else ""
        self.args = [word for word in words[1:] if not word.startswith("-")]
        self.flags = [word.lstrip("-") for word in words[1:] if word.startswith("-")]
        self.kwargs = dict(
            word.lstrip("-").split("=", 1) for word in words[1:] if word.startswith("--") and "=" in word
        )

    def get(self, key: Any, default: Any = None) -> Any:
        if isinstance(key, int):
            return self.args[key] if key < len(self.args) else default
        return self.kwargs.get(key, default)

    def has(self, flag: str) -> bool:
        return flag in self.flags or flag in self.kwargs

    get_flag = has_flag = has

    def __getitem__(self, index: Any) -> Any:
        return self.args[index]

    def __len__(self) -> int:
        return len(self.args)

    def __iter__(self) -> Any:
        return iter(self.args)


def mcub(name: str, file: str) -> Any:
    from ataraxia.api import Config, Module, Option, validators

    source = importlib.import_module(f"{name}.source")
    cls = source.__fheta_main__
    declared = vars(cls).get("config") if cls else None
    declared = declared if isinstance(declared, CubConfig) else None
    options: dict[str, Any] = {}
    names: dict[str, str] = {}
    for key, item in (declared._config if declared else {}).items():
        option = re.sub(r"\W", "_", key, flags=re.ASCII).strip("_")
        option = f"option_{option}" if not option[:1].isalpha() or hasattr(Config, option) else option
        names[key] = option

        def document(module: Any, text: Any = item.description) -> str:
            if isinstance(text, dict):
                text = text.get(module.account.languages[0]) or text.get("en") or next(iter(text.values()), "")
            with contextlib.suppress(Exception):
                return str((text() if callable(text) else text) or "")
            return ""

        check = getattr(item.validator, "native", None)
        check = check(item) if check else None
        options[option] = Option(
            item.default,
            document,
            validators.Hidden(check) if item.hidden and check else validators.Hidden() if item.hidden else check,
            on_change="changed",
        )

    class Bridge(Module):
        def __init__(self) -> None:
            self.kernel = Kernel(self, str(getattr(cls, "name", None) or self.meta.name))
            self.quiet = False
            self.legacy = None
            if cls:
                self.legacy = cls.__new__(cls)
                ModuleBase._attach(self.legacy, self.kernel)
                self.pull()
                if cls.__init__ is not object.__init__:
                    arguments = (self.kernel, self.kernel.client, self.kernel.register)
                    count = len(inspect.signature(cls.__init__).parameters) - 1
                    cls.__init__(self.legacy, *arguments[:count])

        def pull(self) -> None:
            if declared is not None:
                for key, option in names.items():
                    dict.__setitem__(declared, key, getattr(self.config, option))

        def keep(self, values: Any) -> None:
            if self.quiet or values is not declared:
                return
            self.quiet = True
            try:
                for key, option in names.items():
                    if getattr(self.config, option) != values.get(key):
                        with contextlib.suppress(Exception):
                            setattr(self.config, option, values[key])
            finally:
                self.quiet = False

        async def changed(self) -> None:
            if self.quiet or declared is None:
                return
            old = dict(declared)
            self.pull()
            for key, value in declared.items():
                if old.get(key) != value:
                    await settle(self.legacy.on_config_update(key, old.get(key), value))

        async def on_install(self) -> None:
            self.fresh = True

        async def on_load(self) -> None:
            register = self.kernel.register
            if self.legacy is None:
                await flexible(source.register, self.kernel)
            else:
                self.collect(self.legacy)
            if getattr(self, "fresh", False):
                for hook in register.installs:
                    await flexible(hook, self.kernel)
                if self.legacy is not None:
                    await flexible(self.legacy.on_install)
            if self.legacy is not None:
                await flexible(self.legacy.on_load)
            for hook in register.loads:
                await flexible(hook, self.kernel)
            for loop in register.loops:
                if loop.autostart:
                    loop.start()

        def collect(self, legacy: Any) -> None:
            kernel, register = self.kernel, self.kernel.register
            for key in dir(type(legacy)):
                func = inspect.getattr_static(type(legacy), key, None)
                for kind, args, kwargs in getattr(func, "_mcub_marks", ()):
                    method = getattr(legacy, key)
                    if kind == "command":
                        register.command(*args, **kwargs)(method)
                    elif kind == "inline":
                        kernel.register_inline_handler(args[0], method)
                    elif kind == "watcher":
                        register.watcher(**kwargs)(method)
                    elif kind == "event":
                        register.event(*args, **kwargs)(method)
                    elif kind == "bot_command":
                        register.bot_command(*args, **kwargs)(method)
                    elif kind == "loop":
                        made = register.loop(*args, **kwargs)(method)
                        legacy._loops.append(made)
                        setattr(legacy, key, made)
                    elif kind == "on_install":
                        register.installs.append(method)
                    elif kind == "on_uninstall":
                        register.removals.append(method)
                    elif kind == "method":
                        register.loads.append(method)
                    elif kind == "placeholder" and WORD.fullmatch(str(args[0])):

                        async def value(data: Any, method: Any = method) -> Any:
                            return await flexible(method, data)

                        spec = real("ataraxia.runtime.specs").Placeholder(
                            args[0].lower(), str(kwargs.get("description") or "")
                        )
                        extend(self, spec, value)

        async def on_unload(self) -> None:
            if self.legacy is not None:
                await flexible(self.legacy.on_unload)
            for hook in self.kernel.register.removals:
                await flexible(hook, self.kernel)
            self.kernel.close()

    Bridge.__module__ = ROOT
    title = (
        cls.__name__ if cls else re.sub(r"\W", "", str(source.__name__.split(".")[-2].split("__")[0]).title()) or "Mcub"
    )
    texts = getattr(cls, "description", None) if cls else None
    texts = texts if isinstance(texts, dict) else {"en": str(texts or inspect.getdoc(source) or "")}
    body = {
        "__module__": name,
        "__annotations__": {"config": type("Settings", (Config,), options)},
        "strings": {{"uk": "ua"}.get(key, key): {"_cls_doc": str(value)} for key, value in {"en": "", **texts}.items()},
    }
    return type(title, (Bridge,), body)


def mcub_shims() -> dict[str, Any]:
    from ataraxia import utils, validators
    from ataraxiatl.tl.custom import Message

    def native(make: Any) -> Any:
        return lambda self, item: make(self)

    def check(name: str, make: Any = None, order: str = "default") -> type:
        names = order.split()

        def __init__(self: Any, *args: Any, **kwargs: Any) -> None:
            self.__dict__.update(dict.fromkeys(names))
            self.__dict__.update(zip(names, args, strict=False))
            self.__dict__.update(kwargs)

        body = {"__init__": __init__}
        if make:
            body["native"] = native(make)
        return type(name, (Check,), body)

    def span(kind: Any) -> Any:
        return lambda own: kind(
            **{key: value for key, value in (("minimum", own.min), ("maximum", own.max)) if value is not None}
        )

    checks = {
        "Validator": Check,
        "Boolean": check("Boolean", lambda _: validators.Boolean()),
        "Integer": check("Integer", span(validators.Integer), "default min max"),
        "Float": check("Float", span(validators.Float), "default min max"),
        "String": check("String", lambda _: validators.String(), "default min_len max_len"),
        "Placeholders": check("Placeholders", lambda _: validators.String(), "default min_len max_len"),
        "Link": check("Link", None, "default"),
        "RegExp": check("RegExp", None, "pattern default"),
        "TelegramID": check("TelegramID", lambda _: validators.Integer(), "default min max"),
        "Choice": check("Choice", lambda own: validators.Choice(list(own.choices)), "choices default"),
        "MultiChoice": check("MultiChoice", lambda own: validators.MultiChoice(list(own.choices)), "choices default"),
        "List": check("List", lambda _: validators.Series(), "default item_type"),
        **{name: check(name) for name in ("Secret", "DictType", "NoneType", "Emoji", "EntityLike")},
        "Hidden": check("Hidden", None, "validator default"),
        "Union": check("Union"),
    }
    widgets = {
        name: check(name)
        for name in ("Buttons", "Row", "Divider", "Url", "Callback", "Status", "Notice", "Answer", "Group")
    }
    configs = Shim(
        f"{ROOT}.mcub.core.lib.loader.module_config", ModuleConfig=CubConfig, ConfigValue=CubValue, **checks, **widgets
    )
    configs.ValidationError = validators.ValidationError
    marks = {
        name: noted(name)
        for name in (
            "command",
            "inline",
            "watcher",
            "loop",
            "event",
            "method",
            "on_install",
            "on_uninstall",
            "bot_command",
            "guest_command",
            "inline_temp",
        )
    }
    for name in ("callback", "owner_only", "permissions", "permission", "error_handler"):
        marks[name] = noted(name)
    base = Shim(f"{ROOT}.mcub.core.lib.loader.module_base", ModuleBase=ModuleBase, **marks)
    kinds = Shim(
        f"{ROOT}.mcub.core.lib.types",
        Event=Event,
        Message=Message,
        InlineMessage=Press,
        Kernel=Kernel,
        Client=Any,
        Register=Register,
    )

    class CallInsecure(Exception):
        pass

    faults = Shim(
        f"{ROOT}.mcub.core.lib.utils.exceptions", CallInsecure=CallInsecure, CommandConflictError=CallInsecure
    )

    def raw_args(event: Any) -> str:
        text = event if isinstance(event, str) else getattr(event, "text", "") or ""
        return (text.split(maxsplit=1) + [""])[1] if text.strip() else ""

    async def answer(event: Any, text: str = "", **kwargs: Any) -> Any:
        return await event.edit(text, **kwargs)

    async def resolve(*args: Any, **_: Any) -> str:
        text = next((item for item in reversed(args) if isinstance(item, str)), "")
        data = await utils.get_placeholders({}, text)
        return re.sub(r"\{(\w+)\}", lambda found: str(data.get(found[1], found[0])), text)

    def format_time(seconds: float, detailed: bool = False) -> str:
        minutes, rest = divmod(int(seconds), 60)
        hours, minutes = divmod(minutes, 60)
        return " ".join(
            f"{value}{unit}" for value, unit in ((hours, "h"), (minutes, "m"), (rest, "s")) if value or unit == "s"
        )

    async def restart_kernel(kernel: Any, *_: Any) -> Any:
        return await kernel.bridge.invoke("restart", "-f", peer="me")

    helpers = Shim(
        f"{ROOT}.mcub.utils", **{name: getattr(utils, name) for name in dir(utils) if not name.startswith("__")}
    )
    helpers.__dict__.update(
        answer=answer,
        get_args_raw=raw_args,
        get_args=lambda event: raw_args(event).split(),
        parse_arguments=Arguments,
        ArgumentParser=Arguments,
        Strings=Translations,
        format_time=format_time,
        restart_kernel=restart_kernel,
        placeholders=noted("placeholder"),
        resolve_placeholders=resolve,
        format_placeholders=lambda *_: utils.config_placeholders() or "",
        register_placeholder=lambda *_, **__: None,
        register_decorated_placeholders=lambda *_: None,
        unregister_scope=lambda *_: None,
        get_prefix=lambda kernel: kernel.custom_prefix,
    )

    def emoji_link(text: str) -> str:
        return re.sub(
            r'<(?:tg-)?emoji (?:emoji-id|document_id)="?(\d+)"?>(.*?)</(?:tg-)?emoji>',
            r'<a href="tg://emoji?id=\1">\2</a>',
            text,
        )

    loader = Shim(f"{ROOT}.mcub.core.lib.loader", module_base=base, module_config=configs)
    parts = {
        "mcub": Shim(f"{ROOT}.mcub"),
        "mcub.utils": helpers,
        "mcub.utils.strings": Shim(f"{ROOT}.mcub.utils.strings", Strings=Translations),
        "mcub.utils.arg_parser": Shim(
            f"{ROOT}.mcub.utils.arg_parser", parse_arguments=Arguments, ArgumentParser=Arguments
        ),
        "mcub.utils.tg_emoji": Shim(f"{ROOT}.mcub.utils.tg_emoji", tg_emoji_to_link=emoji_link),
        "mcub.core": Shim(f"{ROOT}.mcub.core"),
        "mcub.core.lib": Shim(f"{ROOT}.mcub.core.lib"),
        "mcub.core.lib.loader": loader,
        "mcub.core.lib.loader.module_base": base,
        "mcub.core.lib.loader.module_config": configs,
        "mcub.core.lib.types": kinds,
        "mcub.core.lib.utils": Shim(f"{ROOT}.mcub.core.lib.utils"),
        "mcub.core.lib.utils.exceptions": faults,
        "mcub.core_inline": Shim(f"{ROOT}.mcub.core_inline"),
        "mcub.mcub_utils": Shim(f"{ROOT}.mcub.mcub_utils", utils=helpers),
        "mcub.mcub_utils.utils": helpers,
    }
    return parts


def wrap_hmod(text: str, tree: ast.Module) -> dict[str, bytes] | None:
    data = literal(assigned(tree.body, "HOTARU"))
    if not isinstance(data, dict):
        return None
    lexicon = data.get("lexicon") if isinstance(data.get("lexicon"), dict) else {}
    name = str(data.get("name") or data.get("id") or "module")
    meta = {
        "id": identifier(str(data.get("id") or name), name),
        "name": name,
        "version": data.get("version"),
        "author": data.get("developer") or header(text, "developer", "author"),
        "description": (lexicon.get("en") or {}).get("description") or "",
        "banner": data.get("banner"),
        "dependencies": wanted([item for item in data.get("requires") or () if isinstance(item, str)]),
    }
    return package(meta, "hmod", {"source.py": Rewriter(text, tree, "hotaru").run().encode()})


def wrap_hotaru(data: bytes) -> dict[str, bytes] | None:
    import io
    import tarfile
    import tomllib

    zstd = real("compression.zstd")
    limit = 20 * 1024 * 1024
    files: dict[str, bytes] = {}
    try:
        with zstd.ZstdFile(io.BytesIO(data)) as source:
            blob = source.read(limit + 1)
        if len(blob) > limit:
            return None
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:") as archive:
            for item in archive:
                parts = item.name.split("/")
                if not item.isfile() or len(files) > 400 or {"", ".", ".."} & set(parts) or "\\" in item.name:
                    return None
                files[item.name] = archive.extractfile(item).read()
        project = tomllib.loads(files["hotaru.toml"].decode())
    except (OSError, EOFError, ValueError, KeyError, zstd.ZstdError, tarfile.TarError):
        return None
    about = project.get("package") or {}
    needs = project.get("dependencies") or {}
    wheels = {re.split(r"[-_]\d", Path(name).name)[0].lower() for name in files if name.startswith("wheels/")}
    meta = {
        "id": identifier(str(about.get("id") or about.get("name"))),
        "name": about.get("name") or about.get("id"),
        "version": about.get("version"),
        "author": about.get("author"),
        "description": about.get("description") or "",
        "banner": about.get("banner"),
        "dependencies": wanted([name if spec in ("*", "") else f"{name}{spec}" for name, spec in requirements(needs)]),
    }
    if wheels - {item.lower().replace("-", "_") for item in needs}:
        return None
    ready = {"app/project.json": json.dumps(project, default=str).encode()}
    for name, content in files.items():
        if name.startswith("wheels/"):
            continue
        if name.endswith(".py"):
            try:
                text = content.decode("utf-8-sig")
                content = Rewriter(text, ast.parse(text), "hotaru").run().encode()
            except (UnicodeDecodeError, SyntaxError):
                return None
        ready[f"app/{name}"] = content
    return package(meta, "hotaru", ready)


def requirements(needs: Any) -> list[tuple[str, str]]:
    found = []
    for name, value in needs.items() if isinstance(needs, dict) else ():
        spec = value.get("version", "*") if isinstance(value, dict) else value if isinstance(value, str) else "*"
        if spec and not re.match(r"[\d^~<>=!*]", spec):
            name, spec = spec, "*"
        if match := re.fullmatch(r"[\^~](\d[\w.]*)", spec):
            spec = f">={match[1]}"
        elif re.match(r"\d", spec):
            spec = f"=={spec}"
        found.append((name, spec))
    return found


class Obj(dict):
    origin: Any = None

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__") or name not in self:
            raise AttributeError(name)
        return self[name]


def unpacked(value: Any) -> Any:
    if isinstance(value, (list, tuple)):
        return [unpacked(item) for item in value]
    if isinstance(value, dict):
        return Obj({key: unpacked(item) for key, item in value.items()})
    if hasattr(value, "to_dict") and hasattr(value, "CONSTRUCTOR_ID"):
        made = Obj()
        for key, item in value.to_dict().items():
            made[key] = item[0].lower() + item[1:] if key == "_" and item else unpacked(getattr(value, key, item))
        made.origin = value
        return made
    return value


def message_dict(message: Any) -> Any:
    if message is None:
        return None
    made = unpacked(message) if hasattr(message, "CONSTRUCTOR_ID") else Obj()
    made.origin = message
    text = getattr(message, "raw_text", None) or getattr(message, "text", None) or ""
    made.update(
        id=getattr(message, "id", None),
        text=text,
        message=text,
        chat_id=getattr(message, "chat_id", None),
        from_id=getattr(message, "sender_id", None),
        out=bool(getattr(message, "out", False)),
        reply_to_msg_id=getattr(message, "reply_to_msg_id", None),
    )
    return made


def packed(value: Any) -> Any:
    if isinstance(value, (list, tuple)):
        return [packed(item) for item in value]
    if isinstance(value, dict) and isinstance(value.get("_"), str):
        name = value["_"].rpartition(".")
        space = real("ataraxiatl.tl.types")
        space = getattr(space, name[0], space) if name[0] else space
        cls = getattr(space, name[2][0].upper() + name[2][1:], None)
        if cls is not None:
            return built(cls, {key: packed(item) for key, item in value.items() if key != "_"})
    return value


def built(cls: Any, values: dict[str, Any]) -> Any:
    empty = {"int": 0, "str": "", "bytes": b"", "bool": False, "float": 0.0}
    ready = {}
    for key, item in inspect.signature(cls).parameters.items():
        if key in values:
            ready[key] = values[key]
        elif item.default is item.empty and item.kind is not item.VAR_KEYWORD:
            note = str(item.annotation).strip("'\"")
            ready[key] = [] if "List" in note or "list" in note else empty.get(note)
    return cls(**ready)


class Screen(dict):
    def __init__(self, text: str = "", rows: Any = None, **options: Any) -> None:
        super().__init__(text=str(text), rows=rows or options.pop("buttons", None) or [], **options)

    @property
    def text(self) -> str:
        return self["text"]

    @property
    def rows(self) -> Any:
        return self["rows"]

    def with_notice(self, text: str) -> Any:
        self["text"] = f"{text}\n\n{self['text']}"
        return self


class Nav:
    def __init__(self, call: Any, args: dict[str, Any], value: str | None = None) -> None:
        self.call = call
        self.args = args
        self.value = value
        self.actor = getattr(getattr(call, "from_user", None), "id", None)

    def arg(self, name: str, default: Any = None) -> Any:
        return self.args.get(name, default)

    def int(self, name: str, default: int = 0) -> int:
        try:
            return int(self.args.get(name, default))
        except (TypeError, ValueError):
            return default

    def is_input(self) -> bool:
        return self.value is not None

    async def answer(self, text: str | None = None, *, alert: bool = False) -> None:
        if hasattr(self.call, "answer"):
            await self.call.answer(text or "", show_alert=alert)

    toast = answer


class Kit:
    def __init__(self, ctx: Any, plain: bool = False) -> None:
        self._ctx = ctx
        self._plain = plain

    screen = staticmethod(Screen)
    form = screen

    def button(
        self, text: str, fn: Any = None, payload: Any = None, *, style: str | None = None, icon: Any = None, **args: Any
    ) -> Any:
        return {
            "text": text,
            "callback": self._ctx._pressed(fn, payload, args, self._plain),
            **({"style": style} if style in STYLES else {}),
        }

    def primary(self, text: str, fn: Any, payload: Any = None, **args: Any) -> Any:
        return self.button(text, fn, payload, **{**args, "style": "primary"})

    def success(self, text: str, fn: Any, payload: Any = None, **args: Any) -> Any:
        return self.button(text, fn, payload, **{**args, "style": "success"})

    def danger(self, text: str, fn: Any, payload: Any = None, **args: Any) -> Any:
        return self.button(text, fn, payload, **{**args, "style": "danger"})

    callback = back = confirm = cancel = button

    def input(self, text: str, fn: Any, payload: Any = None, *, placeholder: str = "", **args: Any) -> Any:
        placeholder = payload if isinstance(payload, str) and not placeholder else placeholder
        args = {key: value for key, value in args.items() if key not in ("style", "icon", "secret")}
        return {
            "text": text,
            "input": placeholder or text,
            "handler": self._ctx._pressed(fn, payload, args, self._plain),
        }

    @staticmethod
    def url(text: str, link: str, **_: Any) -> Any:
        return {"text": text, "url": link}

    button_url = url

    @staticmethod
    def copy(text: str, value: str, **_: Any) -> Any:
        return {"text": text, "copy": value}

    @staticmethod
    def close(text: str | None = None) -> Any:
        return {"text": text or "✖️", "action": "close"}

    def footer(self, back: Any = None, **args: Any) -> list[Any]:
        return [*([self.button("⬅️", back, **args)] if back else []), self.close()]

    @staticmethod
    def grid(*items: Any, columns: int = 2) -> list[Any]:
        items = items[0] if len(items) == 1 and isinstance(items[0], list) else items
        return [list(items[start : start + columns]) for start in range(0, len(items), columns)]

    @staticmethod
    def row(*items: Any) -> list[Any]:
        return list(items)

    rows = keyboard = row

    @staticmethod
    def label(text: str) -> Any:
        return {"text": text, "data": "fheta"}

    @staticmethod
    def banner(name: str = "") -> str:
        return ""

    @staticmethod
    def wordmark() -> str:
        return ""

    @staticmethod
    def page(items: list[Any], page: int, size: int) -> tuple[list[Any], int, int]:
        pages = max(1, -(-len(items) // size))
        page = min(max(page, 0), pages - 1)
        return items[page * size : (page + 1) * size], page, pages

    def pager(self, fn: Any, page: int, pages: int, **args: Any) -> list[Any]:
        return [
            self.button("⬅️", fn, **args, page=(page - 1) % pages),
            self.label(f"{page + 1}/{pages}"),
            self.button("➡️", fn, **args, page=(page + 1) % pages),
        ]

    async def show(self, screen: Any, **options: Any) -> Any:
        screen = screen if isinstance(screen, dict) else Screen(str(screen))
        return await self._ctx.respond(
            screen.get("text", ""), buttons=screen.get("rows") or screen.get("buttons"), **options
        )


STYLES = ("primary", "success", "danger")


class State:
    def __init__(self, store: Any) -> None:
        self._store = store

    def get(self, key: str, default: Any = None) -> Any:
        return self._store.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._store[key] = value

    def delete(self, key: str) -> bool:
        found = key in self._store
        if found:
            del self._store[key]
        return found

    unset = delete
    __getitem__ = get
    __setitem__ = set
    __delitem__ = delete

    def __contains__(self, key: str) -> bool:
        return key in self._store

    def pop(self, key: str, default: Any = None) -> Any:
        value = self.get(key, default)
        self.delete(key)
        return value

    def keys(self) -> tuple[str, ...]:
        return tuple(dict.get(self._store._db, self._store._owner, {}))

    def all(self) -> dict[str, Any]:
        return {key: self.get(key) for key in self.keys()}

    def pointer(self, key: str, default: Any = None) -> Any:
        own = self

        class Pointer:
            value = property(lambda _: own.get(key, default), lambda _, item: own.set(key, item))

            def get(self) -> Any:
                return own.get(key, default)

            def set(self, item: Any) -> None:
                own.set(key, item)

        return Pointer()


class Values(dict):
    def __init__(self, config: Any, names: dict[str, str]) -> None:
        self._own = config
        self._names = names
        super().__init__({key: getattr(config, name) for key, name in names.items()})

    def __setitem__(self, key: str, value: Any) -> None:
        if key in self._names:
            setattr(self._own, self._names[key], value)
        super().__setitem__(key, value)

    set = __setitem__


class Prefix(str):
    def __call__(self) -> str:
        return str(self)


class Jobs:
    def __init__(self, bridge: Any) -> None:
        self._bridge = bridge
        self._jobs: dict[str, dict[str, Any]] = {}

    async def call(self, payload: dict[str, Any]) -> Any:
        kind = payload.get("op")
        if kind is None:
            return await self._once(payload)
        if kind == "start":
            key = real("ataraxia.utils").rand(24)
            process = await self._open(payload, asyncio.subprocess.PIPE)
            job = {"process": process, "events": asyncio.Queue(), "out": {"stdout": "", "stderr": ""}}
            job["task"] = self._bridge.spawn(self._watch(job, payload.get("timeout")))
            self._jobs[key] = job
            return {"id": key}
        job = self._jobs.get(str(payload.get("id", "")))
        if job is None:
            raise PermissionError("request unavailable")
        if kind == "send":
            data = payload.get("data") or ""
            job["process"].stdin.write(data.encode() if isinstance(data, str) else data)
            await job["process"].stdin.drain()
            return {"ok": True}
        if kind in ("cancel", "forget", "close"):
            self._jobs.pop(str(payload["id"]))
            with contextlib.suppress(ProcessLookupError):
                job["process"].kill()
            job["task"].cancel()
            return {"ok": True}
        events = []
        while not job["events"].empty():
            events.append(job["events"].get_nowait())
        if not events and not job["task"].done() and payload.get("wait"):
            with contextlib.suppress(TimeoutError):
                events.append(await asyncio.wait_for(job["events"].get(), min(float(payload["wait"]), 30)))
        done = job["task"].done()
        code = job["process"].returncode
        result = {"returncode": code, **job["out"]} if done else None
        return {"done": done, "result": result, "error": None, "events": events, **job["out"]}

    async def _open(self, payload: dict[str, Any], stdin: Any = None) -> Any:
        return await asyncio.create_subprocess_shell(
            str(payload["command"]), stdin=stdin, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )

    async def _once(self, payload: dict[str, Any]) -> dict[str, Any]:
        process = await self._open(payload)
        try:
            out, err = await asyncio.wait_for(process.communicate(), payload.get("timeout"))
        except TimeoutError:
            process.kill()
            raise PermissionError("shell command timed out") from None
        out, err = out.decode(errors="replace"), err.decode(errors="replace")
        output = out + (f"\n{err}" if err else "")
        return {
            "returncode": process.returncode,
            "output": output,
            "stdout": out,
            "stderr": err,
            "cwd": "",
            "truncated": False,
        }

    async def _watch(self, job: dict[str, Any], timeout: float | None) -> None:
        async def pump(name: str) -> None:
            while line := await getattr(job["process"], name).read(4096):
                text = line.decode(errors="replace")
                job["out"][name] += text
                job["events"].put_nowait({"event": name, "data": text})

        await asyncio.wait_for(asyncio.gather(pump("stdout"), pump("stderr"), job["process"].wait()), timeout)


async def fetched(payload: dict[str, Any]) -> dict[str, Any]:
    import base64

    import aiohttp

    body, data = payload.get("body"), payload.get("data")
    headers = {str(key): str(value) for key, value in (payload.get("headers") or {}).items()}
    options: dict[str, Any] = {}
    if body is not None:
        options["data"] = body
    elif isinstance(data, (str, bytes)):
        options["data"] = data
    elif data is not None:
        form = any("form-urlencoded" in value for key, value in headers.items() if key.lower() == "content-type")
        options["data" if form else "json"] = data
    method = str(payload.get("method") or ("POST" if options else "GET")).upper()
    limit = int(payload.get("max_bytes") or 8 * 1024 * 1024)
    timeout = aiohttp.ClientTimeout(total=float(payload.get("timeout") or 30))
    async with (
        aiohttp.ClientSession(timeout=timeout) as session,
        session.request(method, payload["url"], headers=headers, params=payload.get("params"), **options) as response,
    ):
        raw = bytearray()
        async for chunk in response.content.iter_chunked(65536):
            raw += chunk
            if len(raw) > limit:
                break
        result = {
            "status": response.status,
            "headers": {key.lower(): value for key, value in response.headers.items()},
            "url": str(response.url),
            "method": method,
            "size": min(len(raw), limit),
            "truncated": len(raw) > limit,
        }
    content = bytes(raw[:limit])
    if payload.get("binary"):
        return {**result, "encoding": "base64", "body": base64.b64encode(content).decode()}
    return {**result, "body": content.decode("utf-8", "replace")}


class ModulesOf:
    def __init__(self, bridge: Any) -> None:
        self._bridge = bridge

    def _brief(self, item: Any) -> dict[str, Any]:
        return {
            "id": item.meta.id,
            "name": item.meta.name,
            "version": item.meta.version,
            "digest": str(item.record.get("hash") or ""),
            "installed": True,
        }

    async def list(self) -> list[Any]:
        return [self._brief(item) for item in self._bridge.modules.all() if not item.core]

    async def info(self, name: str) -> Any:
        item = self._bridge.modules.find(name)
        return self._brief(item) if item else {"id": name, "digest": "", "installed": False}

    async def hashes(self) -> dict[str, str]:
        return {item["id"]: item["digest"] for item in await self.list()}

    async def unload(self, name: str, purge: bool = False) -> dict[str, Any]:
        await self._bridge.account.loader.uninstall(name, data=purge)
        return {"ok": True, "id": name}

    async def load(
        self, source: str | None = None, *, url: str | None = None, text: str | None = None, **_: Any
    ) -> dict[str, Any]:
        url = url or (source if str(source).startswith("https://") else None)
        data = await real("ataraxia.utils").fetch_bytes(url) if url else str(text or source).encode()
        reader = real("ataraxia.runtime.source")
        files = wrap(data)
        ready = reader.read(reader.pack(files)) if files else reader.read(data)
        loaded = await self._bridge.account.loader.install(ready, url)
        return {"ok": True, "status": "ok", "id": loaded.meta.id, "name": loaded.meta.name}

    async def load_many(self, urls: list[str], **_: Any) -> list[Any]:
        found = []
        for url in urls:
            try:
                found.append(await self.load(url=url))
            except Exception as error:
                found.append({"ok": False, "status": "error", "url": url, "error": str(error)})
        return found


class Handle:
    def __init__(self, ctx: Any, form: Any) -> None:
        self._ctx = ctx
        self.form = form

    def __bool__(self) -> bool:
        return bool(self.form)

    async def edit(self, text: str, buttons: Any = None, **_: Any) -> Any:
        return await self.form.edit(str(text), reply_markup=self._ctx._rows(buttons))

    async def delete(self) -> Any:
        return await self.form.delete()

    def __getattr__(self, name: str) -> Any:
        return getattr(self.form, name)


class Ctx:
    def __init__(self, bridge: Any, message: Any = None, call: Any = None) -> None:
        self._bridge = bridge
        self._source = message
        self._call = call
        self._replied: Any = None
        self._msg = message_dict(message) if message is not None else Obj()
        self._msg.update(sdk_owner=True, language=bridge.language(), prefix=bridge.account.prefix)
        self.client = bridge.client
        self.runtime = bridge
        self.module_id = bridge.meta.id
        self.version = bridge.meta.version
        self.config = bridge.values
        self.state = State(bridge.store)
        self.screens = Kit(self)
        self.ui = Kit(self, True)
        self.modules = ModulesOf(bridge)
        self.invocation: Any = None
        self.is_owner = True
        self.ext = self.extensions = types.SimpleNamespace(has=lambda *_: False)
        self.i18n = types.SimpleNamespace(language=bridge.language(), get=self.t, t=self.t)
        self.html = types.SimpleNamespace(
            escape=self.escape,
            **{
                name: lambda value, tag=tag: f"<{tag}>{self.escape(value)}</{tag}>"
                for name, tag in (
                    ("bold", "b"),
                    ("italic", "i"),
                    ("code", "code"),
                    ("underline", "u"),
                    ("quote", "blockquote"),
                    ("pre", "pre"),
                )
            },
            link=lambda label, url: f'<a href="{self.escape(url)}">{self.escape(label)}</a>',
        )
        self.tools = self.toolkit = types.SimpleNamespace(
            escape=self.escape,
            message_text=lambda item: (
                item if isinstance(item, str) else (item or {}).get("text") or (item or {}).get("message") or ""
            ),
            duration=lambda seconds, *_: real("ataraxia.utils").duration(seconds),
        )
        self.tg = self.mt = types.SimpleNamespace(call=self._mt, send=self._send_mt, get=self._send_mt)

    async def prepare(self) -> Any:
        if self._source is not None and getattr(self._source, "reply_to_msg_id", None):
            with contextlib.suppress(Exception):
                self._replied = await self._source.get_reply_message()
        return self

    @staticmethod
    def escape(value: Any) -> str:
        return real("ataraxia.utils").escape_html(str(value))

    @property
    def message(self) -> Any:
        return self._msg if self._source is not None else None

    @property
    def chat_id(self) -> Any:
        return self._msg.get("chat_id")

    @property
    def message_id(self) -> Any:
        return self._msg.get("id")

    @property
    def sender_id(self) -> Any:
        return self._msg.get("from_id")

    @property
    def language(self) -> str:
        return self._bridge.language()

    @property
    def prefix(self) -> Prefix:
        return Prefix(self._bridge.account.prefix)

    def get_prefix(self) -> str:
        return self._bridge.account.prefix

    @property
    def topic_id(self) -> Any:
        return real("ataraxia.utils").get_topic(self._source) if self._source is not None else None

    @property
    def is_premium(self) -> bool:
        return bool(getattr(getattr(self.client, "ataraxia_me", None), "premium", False))

    async def premium(self) -> bool:
        return self.is_premium

    @property
    def uptime(self) -> int:
        return real("ataraxia.utils").uptime()

    def t(self, key: str, default: str | None = None, **params: Any) -> str:
        for language in dict.fromkeys((self.language, {"ua": "uk", "jp": "ja"}.get(self.language, "en"), "en")):
            for path in (key, f"strings.{key}"):
                phrase: Any = self._bridge.phrases.get(language, {})
                for part in path.split("."):
                    phrase = phrase.get(part) if isinstance(phrase, dict) else None
                if isinstance(phrase, str):
                    with contextlib.suppress(KeyError, IndexError, ValueError):
                        return phrase.format(**params) if params else phrase
                    return phrase
        return key if default is None else default

    def render_template(self, key: str, **values: Any) -> str:
        text = str(self.config.get(key) or "")
        return re.sub(r"\{(\w+)\}", lambda found: str(values.get(found[1], found[0])), text)

    def _pressed(self, fn: Any, payload: Any, args: dict[str, Any], plain: bool = True) -> Any:
        target = self._bridge.screen(fn)

        async def call(event: Any, *more: Any) -> None:
            ctx = type(self)(self._bridge, self._source, event)
            ctx.invocation = self.invocation
            given = {**args, **(payload if isinstance(payload, dict) else {})}
            value = more[0] if more else None
            given = given if payload is None or isinstance(payload, dict) else payload
            given = {"value": value, **given} if value is not None and isinstance(given, dict) else given
            result = await flexible(target, ctx, given if plain else Nav(event, given, value))
            if isinstance(result, dict) and "text" in result:
                await event.edit(result["text"], reply_markup=self._rows(result.get("rows") or result.get("buttons")))

        return call

    def _rows(self, rows: Any) -> Any:
        rows = [rows] if isinstance(rows, dict) else list(rows or [])
        if rows and all(isinstance(item, dict) for item in rows):
            rows = [rows]
        ready = []
        for row in rows:
            line = []
            for item in [row] if isinstance(row, dict) else row:
                item = dict(item)
                for key in ("callback_data", "action"):
                    if callable(item.get(key)):
                        item["callback"] = self._pressed(item.pop(key), item.pop("payload", None), {})
                if "callback_data" in item:
                    item["data"] = item.pop("callback_data")
                line.append(item)
            ready.append(line)
        return buttons(ready)

    async def respond(
        self, text: Any = "", *, buttons: Any = None, parse_mode: Any = "html", output: str = "auto", **kwargs: Any
    ) -> Any:
        text = (
            text.get("html") or text.get("text") or ""
            if isinstance(text, dict)
            else str(text if text is not None else "")
        )
        text = text if parse_mode else self.escape(text)
        view = kwargs.pop("view", None)
        rows = self._rows(view.bind(self) if hasattr(view, "bind") else buttons)
        if self._call is not None:
            await self._call.edit(text, reply_markup=rows)
            return Handle(self, self._call)
        peer = kwargs.get("peer") or kwargs.get("chat_id")
        if peer is not None and peer != self.chat_id:
            return message_dict(await self.client.send_message(packed(peer), text))
        if self._source is None:
            return None
        if kwargs.get("message_id") not in (None, self.message_id):
            return message_dict(await self.client.edit_message(self._source.chat_id, kwargs["message_id"], text))
        if rows:
            return Handle(self, await Inline(self._bridge.inline).form(text, self._source, rows))
        if output in ("reply", "new"):
            return message_dict(await self._source.reply(text))
        sent = await real("ataraxia.utils").answer(self._source, text)
        if hasattr(sent, "peer_id"):
            self._source = sent
        return message_dict(sent)

    smart_respond = form = respond

    async def send(self, text: Any, **kwargs: Any) -> Any:
        return await self.respond(text, **{"output": "reply", **kwargs})

    reply_html = send_html = send_rich = send

    async def edit(self, text: Any, **kwargs: Any) -> Any:
        return await self.respond(text, **{"output": "edit", **kwargs})

    edit_html = edit_rich = edit

    async def send_text(
        self,
        text: str,
        *,
        peer: Any = None,
        chat_id: Any = None,
        reply_to: Any = None,
        parse_mode: Any = "html",
        **_: Any,
    ) -> Any:
        target = next((item for item in (peer, chat_id, self.chat_id) if item is not None), None)
        return message_dict(
            await self.client.send_message(packed(target), str(text), reply_to=reply_to, parse_mode=parse_mode or None)
        )

    async def inline_form(self, text: str, buttons: Any = None, *rows: Any, **_: Any) -> Any:
        return await self.respond(text, buttons=[buttons, *rows] if rows else buttons)

    async def edit_form(self, form: Any, text: str, buttons: Any = None, **_: Any) -> Any:
        return await form.edit(text, buttons=buttons)

    async def answer(self, text: str = "", *, alert: bool = False) -> None:
        if self._call is not None and hasattr(self._call, "answer"):
            await self._call.answer(text, show_alert=alert)

    async def delete(self, message_id: Any = None, **_: Any) -> Any:
        if self._call is not None and message_id is None:
            return await self._call.delete()
        if self._source is None:
            return None
        ids = message_id if isinstance(message_id, list) else [message_id or self._source.id]
        return await self.client.delete_messages(self._source.chat_id, ids)

    async def paginate(self, content: Any, *, limit: int = 4000, **_: Any) -> Any:
        pages = (
            [content[start : start + limit] for start in range(0, len(content), limit)]
            if isinstance(content, str)
            else content
        )
        if len(pages) < 2:
            return await self.respond(pages[0] if pages else "")
        return await Inline(self._bridge.inline).list(self._source, [str(page) for page in pages])

    def _original(self, item: Any) -> Any:
        item = getattr(item, "raw", item)
        return item.origin if isinstance(item, Obj) and item.origin is not None else packed(item)

    async def _file(self, file: Any, caption: Any = None, kind: str = "", **kwargs: Any) -> Any:
        import io

        name = kwargs.get("file_name")
        if isinstance(file, (bytes, bytearray)):
            file = io.BytesIO(file)
            file.name = name or {
                "photo": "photo.jpg",
                "audio": "audio.mp3",
                "video": "video.mp4",
                "voice": "voice.ogg",
            }.get(kind, "file")
        options: dict[str, Any] = (
            {"voice_note": True} if kind == "voice" else {"force_document": True} if kind in ("", "document") else {}
        )
        if name and isinstance(file, (str, Path)):
            from ataraxiatl.tl.types import DocumentAttributeFilename

            options["attributes"] = [DocumentAttributeFilename(name)]
        target = next((kwargs[key] for key in ("peer", "chat_id") if kwargs.get(key) is not None), self.chat_id)
        reply_to = kwargs.get("reply_to") or (self._replied.id if self._replied is not None else None)
        sent = await self.client.send_file(
            packed(target), self._original(file), caption=caption, reply_to=reply_to, parse_mode="html", **options
        )
        return message_dict(sent[0] if isinstance(sent, list) else sent)

    def __getattr__(self, name: str) -> Any:
        prefix, _, kind = name.partition("_")
        if prefix in ("send", "reply", "respond") and kind in (
            "file",
            "photo",
            "video",
            "audio",
            "voice",
            "document",
            "animation",
            "media",
            "sticker",
        ):
            kind = "" if kind == "file" else kind
            return lambda file, caption=None, **kwargs: self._file(file, caption, **{**kwargs, "kind": kind})
        raise AttributeError(name)

    async def reply(self, message: Any = None) -> Any:
        return message_dict(self._replied)

    async def get_reply_message(self, message: Any = None) -> Any:
        return message_dict(self._replied)

    @property
    def reply_message(self) -> Any:
        return message_dict(self._replied)

    async def reply_text(self, message: Any = None) -> str:
        return (message_dict(self._replied) or {}).get("text") or ""

    def _attachment(self, message: Any) -> Any:
        if message is None or not getattr(message, "media", None):
            return None
        kinds = ("photo", "voice", "video_note", "sticker", "gif", "audio", "video", "document")
        file = getattr(message, "file", None)
        return types.SimpleNamespace(
            kind=next((kind for kind in kinds if getattr(message, kind, None)), "document"),
            file_name=getattr(file, "name", None),
            mime_type=getattr(file, "mime_type", None),
            size=getattr(file, "size", None),
            raw=message,
        )

    @property
    def attachment(self) -> Any:
        return self._attachment(self._source)

    @property
    def reply_attachment(self) -> Any:
        return self._attachment(self._replied)

    @property
    def has_media(self) -> bool:
        return self.attachment is not None

    async def download_file(self, source: Any = None, destination: Any = None, **_: Any) -> Any:
        source = source if source is not None else self._replied or self._source
        if isinstance(source, dict) and getattr(source, "origin", None) is None and {"chat_id", "id"} <= set(source):
            source = await self.client.get_messages(source["chat_id"], ids=int(source["id"]))
        if destination is None:
            import tempfile

            destination = str(Path(tempfile.mkdtemp(prefix="fheta-")) / "file")
        return await self.client.download_media(
            self._original(source), file=bytes if destination is bytes else str(destination)
        )

    async def download(self, source: Any = None, destination: Any = None) -> Any:
        return await self.download_file(source or self._source, destination)

    async def upload_file(self, source: Any, **kwargs: Any) -> Any:
        return unpacked(await self.client.upload_file(source, file_name=kwargs.get("file_name")))

    def file_media(
        self, up: Any, *, mime: str = "application/octet-stream", file_name: str | None = None, force_file: bool = True
    ) -> Any:
        attributes = [Obj({"_": "documentAttributeFilename", "file_name": file_name})] if file_name else []
        return Obj(
            {
                "_": "inputMediaUploadedDocument",
                "file": up,
                "mime_type": mime,
                "attributes": attributes,
                "force_file": force_file,
            }
        )

    async def resolve(self, value: Any) -> Any:
        try:
            return unpacked(await self.client.get_entity(packed(value)))
        except ValueError:
            return None

    async def get_chat(self, peer: Any = None) -> Any:
        return await self.resolve(peer or self.chat_id)

    async def msg(self, chat_id: Any, message_id: Any) -> Any:
        return (
            message_dict(await self.client.get_messages(packed(chat_id), ids=int(message_id))) if message_id else None
        )

    async def _send_mt(self, method: str, **kwargs: Any) -> Any:
        return await self._mt(method, kwargs)

    async def _mt(self, method: str, kwargs: Any = None, **more: Any) -> Any:
        space, _, name = method.rpartition(".")
        functions = real("ataraxiatl.tl.functions")
        request = getattr(
            getattr(functions, space) if space else functions, f"{name[0].upper()}{name[1:]}Request", None
        )
        if request is None:
            raise AttributeError(f"Unknown method {method}")
        values = {key: packed(item) for key, item in {**(kwargs or {}), **more}.items()}
        for key in ("peer", "channel", "user_id", "from_peer", "to_peer", "bot", "participant"):
            if isinstance(values.get(key), (int, str)):
                values[key] = await self.client.get_input_entity(values[key])
        return unpacked(await self.client(built(request, values)))

    async def net(self, url: str, *, json: Any = None, data: Any = None, **kwargs: Any) -> Any:
        return await fetched({"url": url, "data": data if data is not None else json, **kwargs})

    async def cap(self, capability: str, payload: dict[str, Any] | None = None) -> Any:
        payload = payload or {}
        if capability == "net":
            return await fetched(payload)
        if capability == "shell":
            return await self._bridge.jobs.call(payload)
        if capability == "mt":
            return await self._mt(payload["method"], payload.get("kwargs"))
        if capability == "modules":
            kind = payload.get("op", "list")
            return await getattr(self.modules, kind)(**{key: value for key, value in payload.items() if key != "op"})
        if capability == "fetch":
            kind = payload.get("op")
            if kind == "entity":
                return await self.resolve(payload.get("value"))
            if kind == "message":
                return await self.msg(payload.get("peer"), payload.get("id"))
            if kind == "messages":
                options = {"limit": int(payload.get("limit") or 20), "offset_id": int(payload.get("offset_id") or 0)}
                return [
                    message_dict(item)
                    for item in await self.client.get_messages(packed(payload.get("peer")), **options)
                ]
        raise PermissionError(f"{capability} is not available")


class SdkContext:
    def __init__(self, raw: Ctx, invocation: Any, app: Any) -> None:
        self.raw = raw
        self.invocation = raw.invocation = invocation
        self.module = app
        self.root = raw._bridge.folder
        self.args = tuple(getattr(invocation, "args", ()))
        self.raw_args = getattr(invocation, "raw_args", "")

    def __getattr__(self, name: str) -> Any:
        return getattr(self.raw, name)

    def asset(self, name: str) -> Path:
        path = (self.root / "assets" / name).resolve()
        if not path.is_relative_to(self.root / "assets") or not path.is_file():
            raise FileNotFoundError(name)
        return path

    async def reply(self, text: str, **kwargs: Any) -> Any:
        return await self.raw.respond(text, **{"output": "reply", **kwargs})


def tagged(kind: str) -> Any:
    def declare(*args: Any, **options: Any) -> Any:
        def decorate(func: Any) -> Any:
            func.__sdk__ = (kind, args, options)
            return func

        return decorate

    return declare


class SdkError(Exception):
    pass


class Cog:
    _app: Any = None

    @property
    def module(self) -> Any:
        return self._app

    async def cog_load(self) -> None:
        return None

    async def cog_unload(self) -> None:
        return None


class App:
    def __init__(self) -> None:
        self.cogs: dict[str, Any] = {}
        self.services: dict[str, Any] = {}

    async def add_cog(self, cog: Any) -> None:
        cog._app = self
        await cog.cog_load()
        self.cogs[type(cog).__name__] = cog

    def get_cog(self, name: str) -> Any:
        return self.cogs[name]

    async def setup(self) -> None:
        return None

    async def teardown(self) -> None:
        return None


def checked(kind: str) -> Any:
    def declare(*args: Any, **options: Any) -> Any:
        def decorate(func: Any) -> Any:
            func.__rules__ = [*getattr(func, "__rules__", []), (kind, args, options)]
            return func

        return decorate

    return declare


def hotaru_shims() -> dict[str, Any]:
    marks = {
        name: tagged(name)
        for name in (
            "command",
            "group",
            "subcommand",
            "screen",
            "task",
            "inline",
            "bot_command",
            "service",
            "subscribe",
        )
    }
    hooks = {name: tagged(name) for name in ("error", "before_invoke", "after_invoke")}
    rules = {
        name: checked(name) for name in ("cooldown", "concurrency", "check", "owner_only", "private_only", "group_only")
    }
    sdk = Shim(
        f"{ROOT}.hotaru_sdk",
        **marks,
        **hooks,
        **rules,
        listener=tagged("watcher"),
        watcher=tagged("watcher"),
        schedule=tagged("task"),
        field=lambda *, default=None, **_: default,
        Cog=Cog,
        Module=App,
        Context=SdkContext,
        SDKError=SdkError,
        ArgumentError=SdkError,
        CheckFailed=SdkError,
        __version__="1.0.0",
    )
    return {"hotaru_sdk": sdk}


def hotaru_bridge(name: str, file: str, schema: dict[str, Any], phrases: dict[str, Any], start: Any, title: str) -> Any:
    from ataraxia.api import Config, Module, Option, validators

    options: dict[str, Any] = {}
    names: dict[str, str] = {}
    for key, item in schema.items():
        item = item if isinstance(item, dict) else {"default": item}
        option = re.sub(r"\W", "_", str(key), flags=re.ASCII).strip("_")
        option = f"option_{option}" if not option[:1].isalpha() or hasattr(Config, option) else option
        names[key] = option
        kind, limits = item.get("type"), {"minimum": item.get("min"), "maximum": item.get("max")}
        limits = {name: value for name, value in limits.items() if value is not None}
        check: Any = None
        with contextlib.suppress(Exception):
            if kind in ("int", "integer"):
                check = validators.Integer(**limits)
            elif kind in ("float", "number"):
                check = validators.Float(**limits)
            elif kind in ("bool", "boolean"):
                check = validators.Boolean()
            elif kind in ("select", "choice", "enum") and item.get("options"):
                check = validators.Choice(
                    [entry.get("value") if isinstance(entry, dict) else entry for entry in item["options"]]
                )
            elif kind in ("str", "string", "text"):
                check = validators.String()
        if item.get("secret"):
            check = validators.Hidden(check) if check else validators.Hidden()
        text = item.get("description")
        options[option] = Option(item.get("default"), text if isinstance(text, str) else "", check, on_change="reload")

    class Bridge(Module):
        def __init__(self) -> None:
            self.phrases = phrases
            self.folder = Path(file).parent / "app"
            self.values = Values(self.config, names)
            self.jobs = Jobs(self)
            self.screens: dict[str, Any] = {}
            self.closing: list[Any] = []

        def reload(self) -> None:
            dict.update(self.values, {key: getattr(self.config, option) for key, option in names.items()})

        def language(self) -> str:
            return self.account.languages[0]

        def screen(self, fn: Any) -> Any:
            key = fn if isinstance(fn, str) else getattr(fn, "__name__", "").removeprefix("screen_")
            return self.screens.get(key) or (fn if callable(fn) else flexible)

        def about(self, command: str) -> str:
            for language in (self.language(), "en"):
                found = ((phrases.get(language) or {}).get("commands") or {}).get(command)
                if isinstance(found, (str, dict)):
                    return found if isinstance(found, str) else str(found.get("description") or "")
            return ""

        def command(self, word: str, aliases: Any, call: Any) -> None:
            if not WORD.fullmatch(word):
                return

            async def run(message: Any, args: str = "") -> None:
                invocation = types.SimpleNamespace(
                    name=word,
                    args=tuple(args.split()),
                    raw_args=args,
                    source="command",
                    message_id=getattr(message, "id", None),
                    chat_id=getattr(message, "chat_id", None),
                    module_id=self.meta.id,
                )
                ctx = await Ctx(self, message).prepare()
                ctx.invocation = invocation
                await flexible(call, ctx, invocation)

            spec = real("ataraxia.runtime.specs").Command(
                word.lower(), tuple(aliases), (), False, None, self.about(word)
            )
            extend(self, spec, run)

        def watcher(self, call: Any) -> None:
            async def run(message: Any) -> None:
                ctx = await Ctx(self, message).prepare()
                ctx.invocation = types.SimpleNamespace(source="message", args=(), raw_args="")
                await flexible(call, ctx, ctx.invocation)

            extend(self, real("ataraxia.runtime.specs").Watcher(None), run)

        def inlined(self, word: str, call: Any) -> None:
            async def run(query: Any) -> None:
                result = await flexible(call, query, getattr(query, "args", ""))
                if isinstance(result, (list, tuple)):
                    await query.answer(list(result), cache_time=0)

            if WORD.fullmatch(word):
                extend(self, real("ataraxia.runtime.specs").InlineQuery(word.lower(), (), ""), run)

        def task(self, call: Any, every: float) -> None:
            async def run() -> None:
                while True:
                    try:
                        await flexible(call, Ctx(self), None)
                    except Exception:
                        log.exception("Task of %s failed", self.meta.id)
                    await asyncio.sleep(max(float(every), 0.1))

            self.spawn(run())

        async def on_load(self) -> None:
            await start(self)

        async def on_unload(self) -> None:
            for hook in self.closing:
                await flexible(hook, Ctx(self))

    Bridge.__module__ = ROOT
    docs = {
        {"uk": "ua", "ja": "jp"}.get(language, language): {"_cls_doc": str(table.get("description") or "")}
        for language, table in {"en": {}, **phrases}.items()
        if isinstance(table, dict)
    }
    body = {"__module__": name, "__annotations__": {"config": type("Settings", (Config,), options)}, "strings": docs}
    return type(re.sub(r"\W", "", title) or "Hotaru", (Bridge,), body)


def hmod(name: str, file: str) -> Any:
    source = importlib.import_module(f"{name}.source")
    data = source.HOTARU

    async def start(bridge: Any) -> None:
        aliases: dict[str, list[str]] = {}
        for alias, target in (data.get("aliases") or {}).items():
            aliases.setdefault(target, []).append(alias.lower())
        for key, value in vars(source).items():
            if key.startswith("screen_") and callable(value):
                bridge.screens[key.removeprefix("screen_")] = value
        for word in data.get("commands") or ():
            if call := getattr(source, f"command_{word}", None):
                bridge.command(word, aliases.get(word, ()), call)
        for word in data.get("inline_commands") or ():
            if call := getattr(source, f"inline_{word}", None):
                bridge.inlined(word, call)
        for word in data.get("watchers") or ():
            if call := getattr(source, f"watcher_{word}", None):
                bridge.watcher(call)
        if callable(hook := getattr(source, str(data.get("rise")), None)):
            await flexible(hook, Ctx(bridge))
        if callable(hook := getattr(source, str(data.get("fade")), None)):
            bridge.closing.append(hook)
        for word, item in (data.get("tasks") or {}).items():
            item = item if isinstance(item, dict) else {"interval": item}
            if item.get("autostart", True) and (call := getattr(source, f"task_{word}", None)):
                bridge.task(call, item.get("interval") or item.get("seconds") or 60)

    return hotaru_bridge(
        name, file, data.get("config_schema") or {}, data.get("lexicon") or {}, start, str(data.get("id"))
    )


def hotaru(name: str, file: str) -> Any:
    folder = Path(file).parent / "app"
    project = json.loads((folder / "project.json").read_text())
    path, _, title = str(project["package"]["entrypoint"]).partition(":")
    source = importlib.import_module(f"{name}.app.src.{path}")
    phrases = {item.stem: json.loads(item.read_text("utf-8")) for item in sorted((folder / "locales").glob("*.json"))}

    async def start(bridge: Any) -> None:
        app = getattr(source, title)()
        app.raw = bridge
        await app.setup()

        def guarded(func: Any, kind: str) -> Any:
            async def run(raw: Any, invocation: Any = None) -> Any:
                ctx = SdkContext(raw, invocation, app)
                for rule, args, _ in getattr(func, "__rules__", ()):
                    if (
                        rule == "private_only"
                        and (ctx.chat_id or 0) < 0
                        or rule == "group_only"
                        and (ctx.chat_id or 0) > 0
                    ):
                        return None
                    if rule == "check" and not await settle(args[0](ctx)):
                        return None
                if kind == "screen":
                    return await func(ctx, invocation)
                if kind in ("command", "group"):
                    return await called(func, ctx)
                return await flexible(func, ctx)

            return run

        for holder in (app, *app.cogs.values()):
            for key, func in inspect.getmembers(holder, inspect.ismethod):
                if not hasattr(func, "__sdk__"):
                    continue
                kind, args, options = func.__sdk__
                word = options.get("name") or (
                    args[0] if args and isinstance(args[0], str) and kind != "watcher" else key
                )
                if kind in ("command", "group"):
                    bridge.command(word, [item.lower() for item in options.get("aliases") or ()], guarded(func, kind))
                elif kind == "screen":
                    bridge.screens[word] = guarded(func, kind)
                elif kind == "watcher":
                    bridge.watcher(guarded(func, kind))
                elif kind == "inline":
                    bridge.inlined(word, func)
                elif kind == "task":
                    bridge.task(guarded(func, kind), options.get("seconds") or 60)
        bridge.closing.append(app.teardown)
        for cog in app.cogs.values():
            bridge.closing.append(cog.cog_unload)

    return hotaru_bridge(name, file, project.get("config") or {}, phrases, start, str(project["package"].get("id")))


async def called(func: Any, ctx: Any) -> Any:
    import shlex

    try:
        words = shlex.split(ctx.raw_args)
    except ValueError:
        words = ctx.raw_args.split()
    given: list[Any] = []
    named: dict[str, Any] = {}
    for item in list(inspect.signature(func).parameters.values())[1:]:
        cast = {"int": int, "float": float}.get(str(getattr(item.annotation, "__name__", item.annotation)), str)
        try:
            if item.kind is item.VAR_POSITIONAL:
                given += [cast(word) for word in words]
                words = []
            elif not words:
                if item.default is item.empty:
                    raise ValueError(item.name)
            elif item.kind is item.KEYWORD_ONLY:
                named[item.name] = cast(" ".join(words))
                words = []
            else:
                given.append(cast(words.pop(0)))
        except ValueError as error:
            await ctx.reply(f"✘ {ctx.raw.escape(error)}")
            return None
    return await func(ctx, *given, **named)
