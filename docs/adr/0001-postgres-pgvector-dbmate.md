# 0001 — PostgreSQL + pgvector as the single store; dbmate owns the schema

- Status: accepted
- Date: 2026-12-04

## Context

OpsPilot stores two kinds of data:

- **Relational state**: alarms (with an idempotency key), incidents, investigation
  steps, remediation plans, approval records.
- **Vectors**: embeddings of runbook chunks for RAG retrieval.

Two services touch the database: `services/agent` (Python) and `services/api`
(NestJS). Both ecosystems have their own migration tooling (Alembic, Prisma/TypeORM).

The corpus is small (tens to hundreds of runbooks, i.e. thousands of chunks), and
retrieval often needs to join with relational data (e.g. "runbooks for this alarm's
service").

## Decision

1. Use **PostgreSQL with the pgvector extension** for both relational data and
   embeddings. Locally via the `pgvector/pgvector` image; in AWS via RDS/Aurora
   PostgreSQL, which ships pgvector.
2. The schema is defined **only** by plain SQL migrations in `db/migrations/`,
   applied with **dbmate**. Neither service runs migrations or uses ORM auto-sync.
3. `db/schema.sql` (dumped by dbmate after each migration) is committed so every
   schema change shows up as a reviewable diff.

## Alternatives considered

- **Dedicated vector store** (OpenSearch, Pinecone, Qdrant): better at very large
  scale and hybrid search, but adds a system to run, secure and keep consistent, and
  loses transactional joins with incident data. Not justified at this corpus size.
- **ORM-driven migrations in one service**: couples the schema to one language and
  makes the other service a second-class citizen; two ORMs would compete for
  ownership.
- **Flyway / Liquibase / sqitch**: comparable, but dbmate is a single static binary,
  language-agnostic, plain SQL with up/down in one file, and has an official Docker
  image.

## Consequences

- One database to operate, back up and secure; vectors and relational rows can be
  written in the same transaction.
- Each service maps tables with its own query layer, without migration features.
- Vector search tuning (HNSW / IVFFlat indexes) is our responsibility. If the corpus
  or latency needs outgrow pgvector, retrieval sits behind a port and can move to a
  dedicated store with a new ADR.
