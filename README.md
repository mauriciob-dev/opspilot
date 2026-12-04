# OpsPilot

An agent that investigates CloudWatch alarms, retrieves runbooks via RAG, and proposes
remediations that execute **only after explicit human approval**.

> Status: Day 1 — repository skeleton. No AWS or LLM integration yet.

## Quick start

Requirements: Docker (with Compose v2) and `make`.

```bash
cp .env.example .env
make up        # start postgres + pgvector
make migrate   # apply db/migrations with dbmate
make help      # list all targets
```

## Layout

See [`CLAUDE.md`](CLAUDE.md) for architecture invariants and conventions, and
[`docs/adr/`](docs/adr/) for recorded decisions.
