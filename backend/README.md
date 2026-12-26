# Gymlog

Щоденник тренувань: Telegram Mini App

FastAPI service built with Clean Architecture: `domain` → `application` → `infrastructure`/`presentation` → `main`.

## Stack

- Python 3.12, [uv](https://docs.astral.sh/uv/), [Taskfile](https://taskfile.dev/)
- FastAPI + Uvicorn, Dishka (DI), Pydantic v2
- SQLAlchemy 2 (async) + advanced-alchemy + Alembic, PostgreSQL 16
- pytest, ruff, mypy, pre-commit

## Requirements

- Python 3.12
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- [Task](https://taskfile.dev/installation/)
- Docker + Docker Compose

## Development

```bash
task docker:up-d        # start app + postgres (detached)
task docker:logs -- app # follow app logs
task run                # run the API locally without Docker
```

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- Health: http://localhost:8000/health/liveness, http://localhost:8000/health/readiness
- pgAdmin (optional): `docker compose --profile tools up pgadmin` → http://localhost:5050

## Tests & lint

```bash
task ci:test            # unit tests
task ci:test-full       # all tests
task ci:lint            # pre-commit checks (ruff, mypy, bandit, gitleaks, ...)
```

## Database migrations

```bash
task db:migrations -- "add_goals_table"   # autogenerate a migration
task db:migrate                            # apply migrations
task db:show                               # current revision
```

## Project structure

```
src/gymlog/
├── domain/          # Entities, enums, domain errors. No external dependencies.
├── application/     # Use-cases (commands/queries), interfaces (Protocol), services.
├── infrastructure/  # Repository implementations, tables, migrations.
├── presentation/    # HTTP controllers (thin: DTO → use-case → response).
└── main/            # App assembly: DI container, settings, factories.
tests/
├── unit/
└── integrational/
```

The framework layer (base entity, Command/Query, AppException, response envelopes, AppRouter, repository bases, DI providers) lives in `personal_core`, an external package pulled in as a git dependency — not part of this tree.

The `Exercise` slice is the canonical example — copy its structure when adding new features (see `CLAUDE.md`).

## GitHub setup

`git init` (Quickstart above) only creates a local repo — CI won't run until you push it to GitHub and add one secret:

1. Create a private GitHub repo and push:
   ```bash
   gh repo create <slug> --private --source=. --push
   # or manually: create on github.com, then
   #   git remote add origin git@github.com:<you>/<slug>.git && git push -u origin main
   ```
2. `personal-core` is a private git dependency — `uv sync` in CI needs read access to it. Add a repository secret named **`PERSONAL_CORE_DEPLOY_KEY`** (repo Settings → Secrets and variables → Actions → New repository secret) containing the shared read-only deploy key for `personal-core`. Ask whoever maintains `personal-core` for the private key value — it's the same key used by every consumer project, not generated per-project.
3. First push triggers `.github/workflows/ci.yml`. If it fails on `uv sync` with an SSH/host-resolution error, the secret above is missing or the key's public half isn't registered as a deploy key on `personal-core` yet.
