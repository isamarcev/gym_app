# Gymlog — root Makefile: runs backend (FastAPI) and frontend (Next.js) locally.

.DEFAULT_GOAL := help

BACKEND := backend
FRONTEND := frontend
DEPLOY := deploy
PROD_COMPOSE := docker compose -f docker-compose.yml -f docker-compose.local.yml

# Local dev connection to dockerized Postgres/Redis (see backend/docker-compose.yml)
DB_ENV := POSTGRES_HOST=localhost POSTGRES_PORT=5433 POSTGRES_USER=postgres_admin POSTGRES_PASSWORD=postgres_password POSTGRES_DB=api

.PHONY: help tools init setup up down db-up db-reset migrate migrations lint pre-commit hooks fmt typecheck test test-full e2e build prod-preview prod-preview-down

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

tools: ## Install system tools via Homebrew (uv, node, task, docker)
	@command -v brew >/dev/null 2>&1 || { echo "Homebrew not found — install from https://brew.sh and retry"; exit 1; }
	@command -v uv >/dev/null 2>&1 || brew install uv
	@command -v node >/dev/null 2>&1 || brew install node
	@command -v task >/dev/null 2>&1 || brew install go-task
	@command -v docker >/dev/null 2>&1 || { brew install --cask docker && echo ">>> Open Docker.app once to finish the installation"; }
	@echo "All system tools are in place."

init: ## Replace cookie_* template tokens (interactive; idempotent — skips if already done)
	python3 scripts/init.py

setup: tools init ## Init tokens + install everything: backend (uv) + frontend (npm), .env files, git hooks
	cd $(BACKEND) && uv sync --all-extras --dev
	test -f $(BACKEND)/config/.env || cp $(BACKEND)/config/.env.example $(BACKEND)/config/.env
	cd $(FRONTEND) && npm install
	test -f $(FRONTEND)/.env.local || cp $(FRONTEND)/.env.example $(FRONTEND)/.env.local
	$(MAKE) hooks

db-up: ## Start Postgres in Docker (waits until healthy)
	cd $(BACKEND) && docker compose up -d --wait db-postgres

migrate: db-up ## Apply database migrations
	cd $(BACKEND) && $(DB_ENV) uv run alembic upgrade head

migrations: ## Create a new migration: make migrations msg="add_x_table"
	cd $(BACKEND) && $(DB_ENV) uv run alembic revision --autogenerate -m "$(msg)"

up: migrate ## Run everything locally: DB (Docker) + backend :8000 + frontend :3000
	@trap 'kill 0' EXIT INT TERM; \
	( cd $(BACKEND) && $(DB_ENV) uv run uvicorn gymlog.main.app:create_app --factory --reload --host 0.0.0.0 --port 8000 ) & \
	( cd $(FRONTEND) && npm run dev ) & \
	wait

down: ## Stop Docker services (Postgres) and any leftover backend/frontend dev servers on :8000/:3000
	@pkill -f "uvicorn gymlog.main.app:create_app" 2>/dev/null; sleep 2; pkill -9 -f "uvicorn gymlog.main.app:create_app" 2>/dev/null || true
	@pkill -f "next dev --port 3000" 2>/dev/null; sleep 1; pkill -9 -f "next dev --port 3000" 2>/dev/null || true
	cd $(BACKEND) && docker compose down

db-reset: ## Recreate the database from scratch (drops data!) and re-apply migrations
	cd $(BACKEND) && docker compose down -v
	$(MAKE) migrate

lint: ## Lint backend exactly like CI (ruff check + ruff format --check)
	cd $(BACKEND) && uv run ruff check --no-fix . && uv run ruff format --check .

pre-commit: ## Full pre-commit suite (ruff, mypy, bandit, gitleaks, codespell, ...)
	cd $(BACKEND) && uv run pre-commit run --all-files

hooks: ## Install git hooks (pre-commit config lives at the repo root)
	@if [ -d .git ]; then cd $(BACKEND) && uv run pre-commit install; \
	else echo "→ Skipping git hooks: not a git repository yet (git init first, then make hooks)"; fi

fmt: ## Format backend code
	cd $(BACKEND) && uv run ruff format src tests && uv run ruff check --fix src tests

typecheck: ## Static typing: backend (mypy) + frontend (tsc)
	cd $(BACKEND) && uv run mypy src
	cd $(FRONTEND) && npm run typecheck

test: ## Backend unit tests
	cd $(BACKEND) && uv run --frozen pytest tests/unit -vv

test-full: db-up ## All backend tests; the HTTP ones run on a separate gymlog_test database
	cd $(BACKEND) && (docker compose exec -T db-postgres createdb -U postgres_admin gymlog_test 2>/dev/null || true)
	cd $(BACKEND) && $(DB_ENV) POSTGRES_DB=gymlog_test uv run alembic upgrade head
	cd $(BACKEND) && $(DB_ENV) POSTGRES_DB=gymlog_test uv run --frozen pytest tests -q --timeout=60

e2e: ## Browser walkthrough against a running `make up` with an EMPTY database
	uv run --no-project --with playwright playwright install chromium
	uv run --no-project --with playwright python scripts/e2e/walkthrough.py

build: ## Production build of the frontend
	cd $(FRONTEND) && npm run build

prod-preview: ## Run the production images locally → http://localhost:3100 (needs deploy/.env)
	@test -f $(DEPLOY)/.env || { echo "Create $(DEPLOY)/.env from $(DEPLOY)/.env.example first"; exit 1; }
	docker network create edge 2>/dev/null || true
	cd $(DEPLOY) && $(PROD_COMPOSE) up -d --build

prod-preview-down: ## Stop the local production stack
	cd $(DEPLOY) && $(PROD_COMPOSE) down
