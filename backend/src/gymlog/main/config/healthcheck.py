"""Prepare health check probes.

Probe boilerplate lives in ``personal_core.infrastructure.health``; this module
only says which checks the app depends on.
"""

from fastapi import FastAPI
from personal_core.infrastructure.health import mount_health_probes

from gymlog.main.config.context import ProcessContext


def setup_healthcheck(app: FastAPI, context: ProcessContext) -> FastAPI:
    """Mount liveness/readiness probes for the API process."""
    return mount_health_probes(
        app=app,
        engine=context.alchemy_engine,
    )
