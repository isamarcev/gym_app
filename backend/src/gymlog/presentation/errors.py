"""Error handlers on top of the shared ones."""

import logging

from advanced_alchemy.exceptions import AdvancedAlchemyError
from fastapi import FastAPI
from fastapi import Request
from fastapi import status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger(__name__)


async def database_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Hide SQL and values from the client; log only the error's type.

    A database error's text carries statement parameters, that is, the diary.
    """
    logger.error("database error on %s: %s", request.url.path, type(exc).__name__)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "error": {"code": "database.error", "message": "Помилка збереження"},
        },
    )


def register_error_handlers(app: FastAPI) -> None:
    """Replace the shared database handler, which echoes the exception."""
    app.add_exception_handler(AdvancedAlchemyError, database_error_handler)
    app.add_exception_handler(SQLAlchemyError, database_error_handler)
