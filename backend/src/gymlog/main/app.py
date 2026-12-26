"""FastAPI application factory."""

from fastapi import FastAPI

from gymlog.main.config.context import ProcessContext
from gymlog.main.config.context import setup_context
from gymlog.main.config.fastapi import setup_context_fastapi
from gymlog.main.config.healthcheck import setup_healthcheck
from gymlog.main.config.settings import AppEnv
from gymlog.presentation.controllers.api.v1 import v1_router


def create_app() -> FastAPI:
    """Create a FastAPI app.

    Returns:
        A FastAPI app instance
    """
    # initialize context
    context: ProcessContext = setup_context()

    # initialize app
    app = FastAPI(
        debug=context.settings.app.DEBUG,
        title=context.settings.app.PROJECT_NAME,
        description=context.settings.app.PROJECT_DESCRIPTION,
        root_path=context.settings.app.ROOT_PATH,
        version=context.version,
        # why: the API map is for development, production has one client.
        openapi_url="/openapi.json" if context.settings.app.ENV is AppEnv.DEV else None,
    )

    # setup fastapi context (DI, exception handlers)
    setup_context_fastapi(app=app, container=context.container)

    # include health check
    setup_healthcheck(app=app, context=context)

    # include router
    app.include_router(v1_router)

    return app
