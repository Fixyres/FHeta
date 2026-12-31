import base64
import hashlib
import io
import re
import tarfile
from collections.abc import Iterator
from dataclasses import dataclass

import zstandard

from src.catalog.models import clean_source, source_sha
from src.config import get_settings


@dataclass(frozen=True, slots=True)
class Artifact:
    source: str
    sha256: str
    package: bytes | None = None

    @property
    def content(self) -> str | bytes:
        return self.package or self.source

    def stored(self) -> str | dict[str, str]:
        return {"package": base64.b64encode(self.package).decode()} if self.package else self.source


def is_module_file(path: str) -> bool:
    return path.endswith((".py", ".hmod", ".atx"))


def is_listing(source: str) -> bool:
    return source.startswith(("# ===== hotaru.toml, ", "# ===== module.toml, "))


def _unpack(raw: bytes) -> bytes | None:
    reader = zstandard.ZstdDecompressor(max_window_size=64 * 1024 * 1024).decompressobj()
    limit = get_settings().package_max_bytes
    out = bytearray()
    try:
        for start in range(0, len(raw), 1024):
            if reader.eof:
                return None
            out += reader.decompress(raw[start : start + 1024])
            if len(out) > limit:
                return None
    except zstandard.ZstdError:
        return None
    return bytes(out) if reader.eof and not reader.unused_data else None


def _files(blob: bytes) -> dict[str, bytes] | None:
    files: dict[str, bytes] = {}
    names: set[str] = set()
    offset = 0
    while (block := blob[offset : offset + 512]) != bytes(512):
        if block[257:263] != b"ustar\0":
            return None
        try:
            entry = tarfile.TarInfo.frombuf(block, "utf-8", "strict")
        except (tarfile.TarError, UnicodeDecodeError):
            return None
        root, *rest = entry.name.split("/")
        roots = ("src", "locales", "assets", "migrations", "wheels") if rest else ("hotaru.toml", "hotaru.lock")
        data = blob[offset + 512 : offset + 512 + entry.size]
        if (
            not entry.isreg()
            or entry.linkname
            or len(data) != entry.size
            or entry.name.casefold() in names
            or root not in roots
            or any(not part or part[0] == "." or not part.isprintable() or {"\\", ":"} & set(part) for part in rest)
        ):
            return None
        names.add(entry.name.casefold())
        files[entry.name] = data
        offset += 512 + entry.size + -entry.size % 512
    return None if any(blob[offset:]) else files


def _atx(blob: bytes) -> dict[str, bytes] | None:
    files: dict[str, bytes] = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:", encoding="utf-8") as archive:
            for entry in archive:
                parts = [part for part in entry.name.split("/") if part not in ("", ".")]
                path = "/".join(parts)
                junk = {"__pycache__", ".git", "__MACOSX", ".DS_Store"} & set(parts) or path.endswith(".pyc")
                if entry.isdir() or junk or (parts and parts[-1].startswith("._")):
                    continue
                if (
                    not path
                    or not entry.isreg()
                    or entry.issparse()
                    or entry.size < 0
                    or entry.name.startswith("/")
                    or path in files
                    or len(files) == 500
                    or any(not part.isprintable() or part == ".." or "\\" in part for part in parts)
                ):
                    return None
                files[path] = archive.extractfile(entry).read()
            if blob[archive.offset :].strip(b"\0"):
                return None
    except (tarfile.TarError, EOFError, ValueError, IndexError, RecursionError):
        return None
    if "module.toml" not in files and len(tops := {path.split("/")[0] for path in files}) == 1:
        top = f"{tops.pop()}/"
        files = {path.removeprefix(top): data for path, data in files.items()}
    return files if {"module.toml", "__init__.py"} <= files.keys() else None


def _order(path: str) -> tuple[int, str]:
    order = ("module.toml", "__init__.py", "hotaru.toml", "src", "migrations", "locales", "assets", "wheels")
    root = path.split("/")[0]
    return order.index(root) if root in order else len(order), path


def _listing(files: dict[str, bytes]) -> str:
    blocks = []
    for path in sorted(files, key=_order):
        data = files[path]
        try:
            text = clean_source(data.decode("utf-8"))
        except UnicodeDecodeError:
            text = "\0"
        if "\0" in text:
            blocks.append(f"# ===== {path}, {len(data)} bytes, sha256 {hashlib.sha256(data).hexdigest()} =====\n")
            continue
        body = text if not text or text.endswith("\n") else text + "\n"
        blocks.append(f"# ===== {path}, {body.count(chr(10))} lines =====\n{body}")
    return "".join(blocks)


def sections(source: str) -> Iterator[tuple[str, str, str | None]]:
    lines = source.removesuffix("\n").split("\n")
    index = 0
    while index < len(lines):
        head = re.fullmatch(r"# ===== (.+), (\d+) (lines|bytes, sha256 [0-9a-f]{64}) =====", lines[index])
        text = bool(head) and head.group(3) == "lines"
        end = index + 1 + (int(head.group(2)) if text else 0)
        body = "".join(f"{line}\n" for line in lines[index + 1 : end]) if text else None
        yield lines[index], head.group(1) if head else "", body
        index = end


def listed(source: str) -> dict[str, str]:
    return {path: body for _, path, body in sections(source) if body is not None}


def read_text(source: str) -> Artifact | None:
    source = clean_source(source)
    return None if is_listing(source) else Artifact(source, source_sha(source))


def restore(stored: str | dict[str, str]) -> Artifact | None:
    return read_text(stored) if isinstance(stored, str) else read_artifact(base64.b64decode(stored["package"]))


def read_artifact(raw: bytes) -> Artifact | None:
    if not raw.startswith(b"\x28\xb5\x2f\xfd"):
        try:
            return read_text(raw.decode("utf-8"))
        except UnicodeDecodeError:
            return None
    blob = _unpack(raw)
    if blob is None:
        return None
    files = _files(blob)
    if not files or "hotaru.toml" not in files:
        files = _atx(blob)
    if not files:
        return None
    source = _listing(files)
    return Artifact(source, hashlib.sha256(raw).hexdigest(), raw) if is_listing(source) else None
