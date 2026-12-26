"""API v1 routes."""

from personal_core.presentation.router import AppRouter

from gymlog.presentation.controllers.api.v1.auth import auth_router
from gymlog.presentation.controllers.api.v1.exercises import exercises_router
from gymlog.presentation.controllers.api.v1.programs import programs_router
from gymlog.presentation.controllers.api.v1.progress import progress_router
from gymlog.presentation.controllers.api.v1.sessions import sessions_router

v1_router = AppRouter(prefix="/v1")

v1_router.include_router(auth_router)
v1_router.include_router(exercises_router)
v1_router.include_router(programs_router)
v1_router.include_router(sessions_router)
v1_router.include_router(progress_router)
