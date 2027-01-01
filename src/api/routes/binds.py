from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from src.api.deps import CurrentUser, ServicesDep
from src.hosts import normalize_repo
from src.users.bindings import BindError

router = APIRouter(prefix="/v1", tags=["binds"])


class BindBody(BaseModel):
    repo: str = Field(min_length=1, max_length=300)


@router.get("/me/bind")
async def my_bind(svc: ServicesDep, user: CurrentUser) -> dict:
    return await svc.bindings.mine(user["uid"])


@router.post("/me/bind", status_code=status.HTTP_201_CREATED)
async def request_bind(svc: ServicesDep, user: CurrentUser, body: BindBody) -> dict:
    repo = normalize_repo(body.repo)
    if not repo:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "invalid_repo")
    if not svc.writes.allow(f"bind:{user['uid'].hex()}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "bind_rate_limited")
    known = await svc.bindings.canonical(repo)
    if not known:
        found = await svc.github.repo(repo)
        if found and not found["exists"]:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "repo_not_found")
        known = (found or {}).get("full_name") or repo
    try:
        return await svc.bindings.request(user["uid"], known)
    except BindError as exc:
        code = {"repo_already_yours": status.HTTP_409_CONFLICT}.get(exc.code, status.HTTP_429_TOO_MANY_REQUESTS)
        raise HTTPException(code, exc.code) from None


@router.delete("/me/bind", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_bind(svc: ServicesDep, user: CurrentUser) -> None:
    if not await svc.bindings.cancel(user["uid"]):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "bind_not_found")


@router.delete("/me/bind/team/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(svc: ServicesDep, user: CurrentUser, member_id: int) -> None:
    if user["via"] != "app":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "app only")
    if not await svc.bindings.remove_member(user["uid"], member_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "bind_not_found")
