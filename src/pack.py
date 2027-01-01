import ast
import io
import json
import tarfile
from pathlib import Path

import zstandard

from src.slim import slim


def pack(source: str) -> bytes:
    manifest = ast.literal_eval(ast.parse(source).body[0].value)
    meta = {
        "id": manifest["id"],
        "name": manifest["name"],
        "version": manifest["version"],
        "author": manifest["developer"],
        "banner": manifest["banner"],
        "icon": manifest["banner"].replace("fheta.png", "logo.png"),
        "dependencies": ["cryptography"],
        "replaces": manifest["name"],
    }
    files = {
        "__init__.py": slim(source),
        "compat.py": Path(__file__).with_name("compat.py").read_text(),
        "module.toml": "api = 1\n" + "".join(f"{key} = {json.dumps(value)}\n" for key, value in meta.items()),
    }
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for path, text in files.items():
            entry = tarfile.TarInfo(path)
            entry.size = len(data := text.encode())
            archive.addfile(entry, io.BytesIO(data))
    return zstandard.ZstdCompressor(level=19, write_checksum=True).compress(out.getvalue())


if __name__ == "__main__":
    Path("FHeta.atx").write_bytes(pack(Path("FHeta.py").read_text()))
