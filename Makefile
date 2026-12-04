.DEFAULT_GOAL := help
SHELL := /bin/bash

COMPOSE := docker compose
DBMATE  := $(COMPOSE) run --rm dbmate

# dbmate runs as the host user so files it writes (schema.sql) aren't root-owned.
export HOST_UID := $(shell id -u)
export HOST_GID := $(shell id -g)

# Services read config from the process env only; this exports the root .env first.
LOAD_ENV := set -a && . ./.env && set +a &&

AGENT := services/agent
API   := services/api

.PHONY: help up down logs psql migrate migrate-new rollback db-status db-reset env-check \
	install agent-dev api-dev test test-agent test-api lint lint-agent lint-api fmt

help: ## List available targets
	@grep -hE '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

env-check:
	@test -f .env || { echo ".env missing: cp .env.example .env"; exit 1; }

up: env-check ## Start postgres+pgvector and wait until healthy
	$(COMPOSE) up -d --wait db

down: ## Stop containers (keeps data)
	$(COMPOSE) down

logs: ## Tail database logs
	$(COMPOSE) logs -f db

psql: env-check ## Open psql in the db container (extra args: ARGS="-c 'select 1'")
	$(COMPOSE) exec db sh -c 'exec psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" "$$@"' -- $(ARGS)

migrate: env-check ## Apply pending migrations (dbmate up)
	$(DBMATE) up

migrate-new: env-check ## Create a migration: make migrate-new name=add_incidents
	@test -n "$(name)" || { echo "usage: make migrate-new name=<snake_case>"; exit 1; }
	$(DBMATE) new $(name)

rollback: env-check ## Roll back the latest migration (dbmate down)
	$(DBMATE) down

db-status: env-check ## Show applied/pending migrations
	$(DBMATE) status

db-reset: env-check ## Destroy the local volume, recreate the db and migrate
	$(COMPOSE) down -v
	$(MAKE) up migrate

install: ## Install agent (uv) and api (pnpm) dependencies
	cd $(AGENT) && uv sync
	cd $(API) && pnpm install --frozen-lockfile

agent-dev: env-check ## Run the agent with reload on :8000
	$(LOAD_ENV) cd $(AGENT) && uv run uvicorn --factory opspilot_agent.app:create_app --reload --port 8000

api-dev: env-check ## Run the api in watch mode on :3000
	$(LOAD_ENV) cd $(API) && pnpm start:dev

test: test-agent test-api ## Run all tests (needs `make up migrate`)

test-agent: env-check ## Agent: pytest (unit + integration)
	$(LOAD_ENV) cd $(AGENT) && uv run pytest

test-api: env-check ## Api: jest unit + e2e
	$(LOAD_ENV) cd $(API) && pnpm test && pnpm test:e2e

lint: lint-agent lint-api ## Lint and typecheck everything

lint-agent: ## Agent: ruff + mypy --strict
	cd $(AGENT) && uv run ruff check && uv run ruff format --check && uv run mypy

lint-api: ## Api: eslint + tsc
	cd $(API) && pnpm lint && pnpm typecheck

fmt: ## Auto-format both services
	cd $(AGENT) && uv run ruff check --fix && uv run ruff format
	cd $(API) && pnpm lint:fix && pnpm format
