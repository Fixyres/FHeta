import re
from typing import Any
from urllib.parse import quote, unquote

from src.config import get_settings


def is_gitea(repo: str) -> bool:
    return repo.count("/") == 2


def _gitea_hosts() -> str:
    return "|".join(re.escape(host.lower()) for host in get_settings().gitea_hosts) or r"(?!)"


def normalize_repo(value: str) -> str | None:
    value = value.strip()
    match = re.fullmatch(
        r"(?:(?:https?://)?(?:www\.)?github\.com/|git@github\.com:)?"
        r"([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9._-]{1,100}?)(?:\.git)?/?(?:[/?#].*)?",
        value,
        flags=re.IGNORECASE,
    )
    if match:
        prefix, owner, name = "", match.group(1), match.group(2)
    else:
        match = re.fullmatch(
            rf"(?:https?://)?({_gitea_hosts()})/"
            r"([A-Za-z0-9][A-Za-z0-9._-]{0,38})/([A-Za-z0-9._-]{1,100}?)(?:\.git)?/?(?:[/?#].*)?",
            value,
            flags=re.IGNORECASE,
        )
        if not match:
            return None
        prefix, owner, name = f"{match.group(1).lower()}/", match.group(2), match.group(3)
    return None if name in (".", "..") else f"{prefix}{owner}/{name}"


def full_name(repo: str, data: dict[str, Any]) -> str | None:
    name = str(data.get("full_name") or "")
    return normalize_repo(f"{repo.split('/')[0]}/{name}" if is_gitea(repo) else name)


def repo_url(repo: str) -> str:
    return f"https://{repo}" if is_gitea(repo) else f"{get_settings().github_url}/{repo}"


def file_url(repo: str, branch: str, path: str) -> str:
    if not is_gitea(repo):
        return f"{repo_url(repo)}/blob/{quote(branch)}/{quote(path)}"
    ref = branch if branch == "HEAD" else f"branch/{quote(branch)}"
    return f"{repo_url(repo)}/src/{ref}/{quote(path)}"


def parse_file_url(url: str) -> tuple[str, str, str] | None:
    match = re.fullmatch(
        r"https://github\.com/([A-Za-z0-9-]+/[A-Za-z0-9._-]+)/blob/([^/]+)/([^?#]+)", url.strip()
    ) or re.fullmatch(
        rf"https://((?:{_gitea_hosts()})/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+)/(?:src|raw)/branch/([^/]+)/([^?#]+)",
        url.strip(),
    )
    return (match.group(1), unquote(match.group(2)), unquote(match.group(3))) if match else None


def parse_origin(url: str) -> tuple[str, str] | None:
    match = re.match(
        r"https?://(?:raw\.githubusercontent\.com/([^/]+/[^/]+)/|github\.com/([^/]+/[^/]+)/(?:raw|blob)/"
        rf"|((?:{_gitea_hosts()})/[^/]+/[^/]+)/(?:raw|src|media)/)(.+)",
        url.split("?")[0],
    )
    return (next(filter(None, match.groups())).lower(), unquote(match.group(4))) if match else None


def raw_url(repo: str, branch: str, path: str) -> str:
    if is_gitea(repo):
        return f"{repo_url(repo)}/raw/branch/{quote(branch)}/{quote(path)}"
    return f"{get_settings().github_raw_url}/{repo}/{quote(branch)}/{quote(path)}"


def api_url(repo: str) -> str:
    if is_gitea(repo):
        host, name = repo.split("/", 1)
        return f"https://{host}/api/v1/repos/{name}"
    return f"{get_settings().github_api_url}/repos/{repo}"


def archive_url(repo: str, branch: str) -> str:
    if is_gitea(repo):
        return f"{repo_url(repo)}/archive/{quote(branch)}.zip"
    return f"{get_settings().github_codeload_url}/{repo}/zip/refs/heads/{quote(branch)}"


def request_options(repo: str) -> dict[str, Any]:
    if is_gitea(repo):
        return {"headers": {"Accept": "application/json"}, "follow_redirects": False}
    return {
        "headers": {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {get_settings().github_token.get_secret_value()}",
        },
        "follow_redirects": True,
    }
