-- Postgres + pgvector schema for the semantic cache.
-- Run in Supabase SQL editor. Embedding dim 384 matches all-MiniLM-L6-v2.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS cached_answers (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id     TEXT NOT NULL,
    question      TEXT NOT NULL,
    normalized    TEXT NOT NULL,
    exact_key     TEXT NOT NULL UNIQUE,
    embedding     VECTOR(384),
    answer        TEXT NOT NULL,
    model_used    TEXT NOT NULL,
    tokens_saved  INT NOT NULL DEFAULT 0,
    expires_at    TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Tenant isolation: every semantic search MUST filter tenant_id = $1.
CREATE INDEX IF NOT EXISTS cached_answers_tenant_idx ON cached_answers (tenant_id);
CREATE INDEX IF NOT EXISTS cached_answers_embedding_idx
    ON cached_answers USING ivfflat (embedding vector_cosine_ops);

CREATE TABLE IF NOT EXISTS request_log (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id     TEXT NOT NULL,
    question      TEXT NOT NULL,
    source        TEXT NOT NULL,  -- exact_cache | semantic_cache | llm_cheap | llm_strong | llm_fresh
    model_used    TEXT,
    latency_ms    DOUBLE PRECISION NOT NULL,
    llm_tokens    INT NOT NULL DEFAULT 0,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
