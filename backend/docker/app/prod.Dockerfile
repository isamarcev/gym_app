# syntax=docker/dockerfile:1
# Production image: FastAPI backend.
# Build context: backend/  →  docker build --ssh default -f docker/app/prod.Dockerfile .

#------------------------------------------------------------------------------
# Builder: resolve prod dependencies with uv into an isolated venv
#------------------------------------------------------------------------------
FROM python:3.12.11-slim AS builder

WORKDIR /code

# git + openssh-client: personal-core is a private git+ssh dependency
# (see [tool.uv.sources] in pyproject.toml), resolved below via BuildKit
# SSH agent forwarding (--mount=type=ssh).
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    openssh-client \
    && rm -rf /var/lib/apt/lists/*

# Host alias must match [tool.uv.sources] personal-core git URL
RUN mkdir -p -m 0700 ~/.ssh \
    && ssh-keyscan github.com >> ~/.ssh/known_hosts \
    && printf 'Host github.com-isamarcev\n  HostName github.com\n  User git\n' >> ~/.ssh/config

# Pinned uv binary
COPY --from=ghcr.io/astral-sh/uv:0.7 /uv /bin/uv

COPY pyproject.toml uv.lock README.md ./

# Prod deps only (no dev group), locked versions from uv.lock
RUN --mount=type=ssh uv export --frozen --no-dev --no-hashes --no-emit-project --format requirements-txt > requirements.txt \
    && uv venv /venv \
    && VIRTUAL_ENV=/venv uv pip install -r requirements.txt

#------------------------------------------------------------------------------
# Runtime: slim image, non-root user, no build tools
#------------------------------------------------------------------------------
FROM python:3.12.11-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/code/src \
    PATH="/venv/bin:$PATH"

WORKDIR /code

RUN groupadd -r app && useradd -r -g app app

COPY --from=builder /venv /venv
COPY alembic.ini ./
COPY src ./src
COPY docker/app/commands/prod/app.sh ./docker/app/commands/prod/app.sh

# COPY preserves host permissions — 600-files would be unreadable for app user
RUN chmod -R a+rX /code

USER app

EXPOSE 8000

CMD ["/bin/sh", "/code/docker/app/commands/prod/app.sh"]
