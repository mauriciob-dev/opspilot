.DEFAULT_GOAL := help
SHELL := /bin/bash

COMPOSE := docker compose
DBMATE  := $(COMPOSE) run --rm dbmate

# dbmate runs as the host user so files it writes (schema.sql) aren't root-owned.
export HOST_UID := $(shell id -u)
export HOST_GID := $(shell id -g)

.PHONY: help up down logs psql migrate migrate-new rollback db-status db-reset env-check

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
