import time
from typing import Annotated, Any

from fastapi import Depends, Header, HTTPException, Request, status

from src.api.services import Services
from src.security import verify_init_data


def services(request: Request) -> Services:
    return request.app.state.services


ServicesDep = Annotated[Services, Depends(services)]


def _init_user(svc: Services, init_data: str) -> dict[str, Any] | None:
    return verify_init_data(
        init_data, svc.settings.bot_token.get_secret_value(), svc.settings.init_data_ttl, time.time()
    )


def _banned(user: dict[str, Any]) -> HTTPException:
    return HTTPException(
        status.HTTP_403_FORBIDDEN,
        {"code": "banned", "reason": user["ban_reason"], "at": user["banned_at"].isoformat()},
    )


async def _mini_app_user(svc: Services, init_data: str) -> dict[str, Any]:
    tg_user = _init_user(svc, init_data)
    if not tg_user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid init data", headers={"WWW-Authenticate": "Bearer"})
    user = await svc.users.sync(tg_user)
    if user["banned"]:
        raise _banned(user)
    return user


async def block_banned(svc: ServicesDep, authorization: Annotated[str | None, Header()] = None) -> None:
    scheme, _, credentials = (authorization or "").partition(" ")
    credentials = credentials.strip()
    match scheme.lower():
        case "tma" if credentials:
            tg_user = _init_user(svc, credentials)
            user = await svc.users.get(int(tg_user["id"])) if tg_user else None
        case "bearer" if credentials:
            user = await svc.auth.user(credentials)
        case _:
            user = None
    if user and user["banned"]:
        raise _banned(user)


async def optional_user(
    svc: ServicesDep, authorization: Annotated[str | None, Header()] = None
) -> dict[str, Any] | None:
    if not authorization:
        return None
    scheme, _, credentials = authorization.partition(" ")
    match scheme.lower():
        case "bearer" if credentials:
            user = await svc.auth.user(credentials.strip())
            if user is None:
                raise HTTPException(
                    status.HTTP_401_UNAUTHORIZED, "invalid token", headers={"WWW-Authenticate": "Bearer"}
                )
            if user["banned"]:
                raise _banned(user)
            return user | {"via": "token"}
        case "tma" if credentials:
            return await _mini_app_user(svc, credentials.strip()) | {"via": "app"}
    raise HTTPException(
        status.HTTP_401_UNAUTHORIZED, "unsupported authorization", headers={"WWW-Authenticate": "Bearer"}
    )


async def current_user(user: Annotated[dict[str, Any] | None, Depends(optional_user)]) -> dict[str, Any]:
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "authorization required", headers={"WWW-Authenticate": "Bearer"}
        )
    return user


OptionalUser = Annotated[dict[str, Any] | None, Depends(optional_user)]
CurrentUser = Annotated[dict[str, Any], Depends(current_user)]
