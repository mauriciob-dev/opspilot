# OpsPilot

Agent that investigates CloudWatch alarms, retrieves runbooks via RAG, and proposes
remediations that execute **only after explicit human approval**.

This is a portfolio project AND a learning project. The owner is a senior backend
engineer (Rails, NestJS, AWS) studying AI. Optimize for code he can defend line by
line in an interview, not for speed of generation.

## How to work with me

- Before any non-trivial change: state the plan in a few bullets and the main
  trade-off, then wait for my OK. Trivial changes (typos, renames, lint) don't need it.
- Keep diffs small and focused. One concern per PR. No drive-by refactors.
- When you pick a library or pattern, say in one line why and what the alternative was.
- If a decision is architectural (affects >1 service, data model, security boundary,
  or infra), propose an ADR in `docs/adr/` instead of just implementing it.
- Don't explain basic programming concepts. Do explain AI/agent-specific choices.
- If something is unclear, ask one question rather than guessing.

## Architecture invariants (never violate)

1. **Human-in-the-loop is enforced by infrastructure, not by the prompt.** Remediation
   runs only from a Step Functions state that waits on a task token, released by the
   approval API. The agent has no IAM permission to mutate resources.
2. **Agent tools are read-only.** Any tool that changes state lives in the remediation
   executor, which validates an approval record (who, when, which plan hash) first.
3. **The approved plan is immutable.** Execution uses the exact plan that was approved
   (stored + hashed). If the plan changes, approval is void.
4. **LLM access goes through a port** (`LLMClient` interface). Adapters: Bedrock
   Converse (prod) and a deterministic fake (tests). Unit tests never hit the network.
5. **Alarm ingestion is idempotent.** Dedup key: alarm ARN + state-change timestamp.
6. **Every agent step is traced** (OpenTelemetry span per step/tool call, with token
   usage, model id, latency). No prompts or secrets in logs by default.
7. **Bounded agent loop:** max steps, max tokens, and a wall-clock timeout per
   investigation. On limit, stop and report partial findings — never loop silently.

## Repo layout

```
services/agent/    Python 3.12 · FastAPI + agent worker (investigation, RAG, tools)
services/api/      TypeScript · NestJS (incidents, approvals, task-token callback)
db/migrations/     Plain SQL migrations (dbmate). Single owner of the schema.
runbooks/          Markdown runbooks = RAG corpus (ingested into pgvector)
infra/terraform/   modules/ + envs/dev. Remote state, no local applies to prod.
docs/adr/          Architecture Decision Records (MADR-lite)
docs/              architecture.md, diagrams
.github/workflows/ CI (lint, typecheck, test). Deploy via OIDC, no static AWS keys.
```

Schema is owned by `db/migrations` only. Neither service runs its own migrations or
uses ORM auto-sync.

## Commands

```
make up            # docker compose: postgres+pgvector (and later localstack)
make migrate       # dbmate up
make test          # all services
make lint          # ruff + mypy (agent), eslint + tsc (api), terraform fmt/validate
make agent-dev     # uvicorn with reload
make api-dev       # nest start --watch
```

Python: `uv` for deps, `ruff` (lint+format), `mypy --strict` on `src/`, `pytest`.
Node: `pnpm`, strict `tsconfig`, `eslint`, `jest`.

## Conventions

- Conventional Commits (`feat(agent): ...`, `fix(api): ...`, `chore(infra): ...`).
- Python: typed everywhere, Pydantic models at boundaries, no bare `dict` across modules.
- Config via env vars validated at startup (pydantic-settings / @nestjs/config + zod).
  Fail fast on missing config.
- Errors: domain errors are explicit types; never swallow exceptions in the agent loop.
- Tests: unit tests next to the domain; integration tests use the compose Postgres.
  Agent tests use the fake LLM with scripted responses.
- No secrets in the repo, ever. `.env.example` documents every variable.

## Current phase

Day 1 — skeleton only. Out of scope until later: Bedrock calls, Step Functions,
EventBridge, real AWS resources, the RAG pipeline itself.