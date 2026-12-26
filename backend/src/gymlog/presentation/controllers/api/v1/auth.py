"""Login routes."""

import ipaddress
from typing import Annotated

from dishka.integrations.fastapi import FromDishka
from fastapi import Request
from fastapi import Response
from personal_core.presentation.responses import ResponseDTO
from personal_core.presentation.responses import ResponseStruct
from personal_core.presentation.router import AppRouter
from pydantic import Field

from gymlog.application.exception import ForbiddenError
from gymlog.application.exception import NotFoundError
from gymlog.application.exception import TooManyAttemptsError
from gymlog.application.exception import UnauthorizedError
from gymlog.application.interactors.api.commands.login import DevLoginCommand
from gymlog.application.interactors.api.commands.login import DevLoginInput
from gymlog.application.interactors.api.commands.login import LogoutCommand
from gymlog.application.interactors.api.commands.login import TelegramLoginCommand
from gymlog.application.interactors.api.commands.login import TelegramLoginInput
from gymlog.application.interactors.api.commands.save_settings import (
    SaveSettingsCommand,
)
from gymlog.application.interactors.api.commands.save_settings import SaveSettingsInput
from gymlog.application.interactors.api.queries.get_me import GetMeQuery
from gymlog.application.services.access import Actor
from gymlog.presentation.auth import COOKIE_NAME
from gymlog.presentation.auth import IdempotencyKey
from gymlog.presentation.auth import LoginLimiter
from gymlog.presentation.auth import WebConfig
from gymlog.presentation.auth import check_origin
from gymlog.presentation.auth import set_session_cookie
from gymlog.presentation.controllers.api.v1.fields import MeDTO
from gymlog.presentation.controllers.api.v1.fields import RequestDTO

auth_router = AppRouter(tags=["Auth"])


class TelegramLoginRequest(RequestDTO):
    """Raw ``Telegram.WebApp.initData``."""

    init_data: Annotated[str, Field(min_length=1, max_length=8192)]


class SettingsRequest(RequestDTO):
    """Changed settings."""

    timer_enabled: bool | None = None
    default_rest_s: Annotated[int | None, Field(ge=0, le=900)] = None


def _address(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@auth_router.post(
    "/auth/telegram",
    summary="Exchange init data for a session cookie",
    response_model=ResponseDTO[dict[str, bool]],
    exceptions=[UnauthorizedError, ForbiddenError, TooManyAttemptsError],
)
async def login(
    request: Request,
    response: Response,
    body: TelegramLoginRequest,
    command: FromDishka[TelegramLoginCommand],
    config: FromDishka[WebConfig],
    limiter: FromDishka[LoginLimiter],
) -> ResponseStruct:
    """Log in from the Mini App."""
    limiter.hit(_address(request))
    check_origin(request, config)
    issued = await command(TelegramLoginInput(body.init_data))
    set_session_cookie(response, issued, config)
    return ResponseStruct(data={"ok": True})


@auth_router.post(
    "/auth/dev",
    summary="Local login without Telegram",
    response_model=ResponseDTO[dict[str, bool]],
    exceptions=[NotFoundError],
)
async def dev_login(
    request: Request,
    response: Response,
    command: FromDishka[DevLoginCommand],
    config: FromDishka[WebConfig],
) -> ResponseStruct:
    """Log in as the local test owner; outside dev the route does not exist."""
    if not config.dev_login or not _is_loopback(_address(request)):
        raise NotFoundError
    check_origin(request, config)
    set_session_cookie(response, await command(DevLoginInput()), config)
    return ResponseStruct(data={"ok": True})


def _is_loopback(address: str) -> bool:
    try:
        return ipaddress.ip_address(address).is_loopback
    except ValueError:
        return False


@auth_router.post(
    "/logout", summary="Log out", response_model=ResponseDTO[dict[str, bool]]
)
async def logout(
    response: Response, actor: FromDishka[Actor], command: FromDishka[LogoutCommand]
) -> ResponseStruct:
    """Revoke the session and drop the cookie."""
    await command(actor)
    response.delete_cookie(COOKIE_NAME, path="/")
    return ResponseStruct(data={"ok": True})


@auth_router.get(
    "/me",
    summary="Profile",
    response_model=ResponseDTO[MeDTO],
    exceptions=[UnauthorizedError],
)
async def me(
    response: Response, actor: FromDishka[Actor], query: FromDishka[GetMeQuery]
) -> ResponseStruct:
    """Return the profile with the CSRF token."""
    response.headers["Cache-Control"] = "no-store"
    return ResponseStruct(data=await query(actor))


@auth_router.patch(
    "/me/settings", summary="Change settings", response_model=ResponseDTO[dict]
)
async def save_settings(
    body: SettingsRequest,
    key: IdempotencyKey,
    actor: FromDishka[Actor],
    command: FromDishka[SaveSettingsCommand],
) -> ResponseStruct:
    """Merge the given settings."""
    changes = body.model_dump(exclude_none=True)
    return ResponseStruct(
        data=await command(SaveSettingsInput(key.context(actor), changes))
    )
