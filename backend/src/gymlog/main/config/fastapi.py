"""Set up fastapi app context."""

from dishka import AsyncContainer
from fastapi import FastAPI
from personal_core.fastapi_setup import setup_fastapi_app

from gymlog.presentation.errors import register_error_handlers


def setup_context_fastapi(
    app: FastAPI,
    container: AsyncContainer,
) -> None:
    """Initialize app context for FastAPI app."""
    # why no CORS: the browser only talks to the Next.js origin, and the
    # package default (any origin with credentials) would undo the CSRF checks.
    setup_fastapi_app(app=app, container=container, enable_cors=False)
    register_error_handlers(app)
