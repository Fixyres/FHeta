import time
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, Header, HTTPException, Request, status

from src.api.services import Services
from src.security import verify_init_data


def services(request: Request) -> Services:
    return request.app.state.services


ServicesDep = Annotated[Services, Depends(services)]


def _banned(user: dict[str, Any]) -> HTTPException:
    return HTTPException(
        status.HTTP_403_FORBIDDEN,
        {"code": "banned", "reason": user["ban_reason"], "at": user["banned_at"].isoformat()},
    )


@dataclass(slots=True)
class _Identity:
    telegram: dict[str, Any] | None = None
    row: dict[str, Any] | None = None
    token_user: dict[str, Any] | None = None
    error: str | None = None


async def block_banned(svc: ServicesDep, authorization: Annotated[str | None, Header()] = None) -> _Identity:
    if not authorization:
        return _Identity()
    scheme, _, credentials = authorization.partition(" ")
    match scheme.lower():
        case "tma" if credentials:
            telegram = verify_init_data(
                credentials.strip(), svc.settings.bot_token.get_secret_value(), svc.settings.init_data_ttl, time.time()
            )
            if not telegram:
                return _Identity(error="invalid init data")
            row = await svc.users.profile_row(int(telegram["id"]))
            if row and row["banned_at"] is not None:
                raise _banned(svc.users.decode(row))
            return _Identity(telegram=telegram, row=row)
        case "bearer" if credentials:
            user = await svc.auth.user(credentials.strip()) if credentials.strip() else None
            if user is None:
                return _Identity(error="invalid token")
            if user["banned"]:
                raise _banned(user)
            return _Identity(token_user=user)
    return _Identity(error="unsupported authorization")


async def optional_user(
    svc: ServicesDep, identity: Annotated[_Identity, Depends(block_banned)]
) -> dict[str, Any] | None:
    if identity.error:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, identity.error, headers={"WWW-Authenticate": "Bearer"})
    if identity.token_user is not None:
        return identity.token_user | {"via": "token"}
    if identity.telegram is None:
        return None
    user = await svc.users.sync(identity.telegram, identity.row)
    if user["banned"]:
        raise _banned(user)
    return user | {"via": "app"}


async def current_user(user: Annotated[dict[str, Any] | None, Depends(optional_user)]) -> dict[str, Any]:
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "authorization required", headers={"WWW-Authenticate": "Bearer"}
        )
    return user


OptionalUser = Annotated[dict[str, Any] | None, Depends(optional_user)]
CurrentUser = Annotated[dict[str, Any], Depends(current_user)]


async def admin_user(svc: ServicesDep, user: CurrentUser) -> dict[str, Any]:
    if user["tg_id"] not in svc.settings.admin_ids:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "admins only")
    return user


async def admin_app(user: Annotated[dict[str, Any], Depends(admin_user)]) -> dict[str, Any]:
    if user["via"] != "app":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "app only")
    return user


AdminUser = Annotated[dict[str, Any], Depends(admin_user)]
AdminApp = Annotated[dict[str, Any], Depends(admin_app)]
