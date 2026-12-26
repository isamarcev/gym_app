#!/usr/bin/env bash

# Apply migrations
alembic upgrade head

# This script starts a development FastAPI application server using Uvicorn
# Parameters:
# --factory: Run FastAPI application as factory pattern
# --reload: Enable auto-reload on code changes
# --reload-dir: Directory to watch for code changes
# --host: Host address to bind the server
# --port: Port number to listen on

uvicorn "gymlog.main.app:create_app" \
    --factory \
    --reload \
    --reload-dir "/code/src" \
    --host "0.0.0.0" \
    --port "8000"
