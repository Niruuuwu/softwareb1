# Architecture & Design Decisions

## 1. Storage & Search Backend
- **Date:** 2026-12-20
- **Decision:** Use PostgreSQL with the `pgvector` extension as the single database for both relational data and vector similarity search.
- **Options Considered:**
  1. PostgreSQL + keyword/full-text search (`tsvector`) for v1, deferring semantic search.
  2. PostgreSQL with `pgvector` extension (single DB for relational + vector search).
  3. PostgreSQL + external Vector DB (e.g., Pinecone).
- **Reason:** Wants semantic/vector search as a core feature while keeping everything in one database.

## 2. Knowledge Base & Tracker Data Model
- **Date:** 2026-12-20
- **Decision:** Use separate tables (`projects`, `resources`, `topics`) with their own embeddings.
- **Options Considered:**
  1. One unified `items` table with `kind` and `status`.
  2. Separate tables (`projects`, `resources`, `topics`) with separate embeddings.
  3. One `items` table + a separate `item_embeddings` table.
- **Reason:** Wants flexibility and easier independent expansion per entity type.

## 3. Resource Enrichment & External API Failure Handling
- **Date:** 2026-12-20
- **Decision:** Save first, enrich synchronously with a short timeout and graceful fallback (`enrichment_status = "partial"` if YouTube or embedding fails), using `async def` non-blocking I/O inside FastAPI.
- **Options Considered:**
  1. Strict synchronous (fail whole request with `502` if YouTube or embedding fails).
  2. Save first, enrich synchronously with short timeout + graceful fallback.
  3. Save immediately, enrich asynchronously in background (`202 Accepted` + polling).
- **Reason:** Avoids background job complexity, polling, and silent failures while ensuring saved links are never lost when external APIs fail.

## 4. GitHub Sync Strategy
- **Date:** 2026-12-20
- **Decision:** Explicit manual sync (`POST /github/sync`) using a GitHub Token and idempotent SQL upserts (`ON CONFLICT DO UPDATE`); `GET` endpoints read only from PostgreSQL.
- **Options Considered:**
  1. Explicit sync endpoint (`POST /github/sync`) + Upsert + GitHub Token.
  2. Sync-on-read (every `GET` calls GitHub live).
  3. GitHub Webhooks (real-time push events to a public URL).
- **Reason:** Simpler, avoids constant state checking, and only syncs when explicitly triggered.

## 5. API Authentication & Public URL Security
- **Date:** 2026-12-20
- **Decision:** Require a static API key (`Authorization: Bearer <API_KEY>`) on all routes except `GET /health`.
- **Options Considered:**
  1. Static API Key (`Authorization: Bearer <secret>`) on all routes except `/health`.
  2. Public `GET` reads, API Key required only on writes/sync.
  3. Full user accounts + JWT login (`POST /auth/login`).
- **Reason:** Single-user personal project tracker; keeps notes and endpoints private without multi-user auth overhead.

## 6. Embedding Generation Provider
- **Date:** 2026-12-29
- **Decision:** Use an external embedding API via `httpx` (with 3s timeout and graceful fallback to `enrichment_status = "partial"`).
- **Options Considered:**
  1. External Embedding API via `httpx` (OpenAI-compatible `/embeddings` endpoint).
  2. Local embedding model (`fastembed` / `sentence-transformers`) inside the container.
- **Reason:** Keeps the Docker image smaller and cheaper to host without needing offline embedding support.





