-- migrate:up
-- pgvector: embedding storage and similarity search for the runbook corpus (ADR 0001).
-- gen_random_uuid() is built in since PG13, so pgcrypto is not needed.
CREATE EXTENSION IF NOT EXISTS vector;

-- migrate:down
DROP EXTENSION IF EXISTS vector;
