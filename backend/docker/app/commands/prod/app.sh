#!/bin/sh
set -e

# Apply migrations, then start the app server (no reload in production).
alembic upgrade head

# --proxy-headers: the client address comes from Caddy through Next.js.
# --workers 1: the login limit is counted in the memory of the process (D-003).
exec uvicorn "gymlog.main.app:create_app" \
    --factory \
    --host "0.0.0.0" \
    --port "8000" \
    --workers 1 \
    --proxy-headers \
    --forwarded-allow-ips "*"
