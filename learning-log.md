# Learning Log

## 2026-12-20 — Design Review Session 1

### Concepts Covered
- **Postgres vs. Vector DB (Pinecone) Split:** Postgres holds the source-of-truth rows (`id`, `title`, `url`, `status`, `notes`); a vector DB only holds the vector embedding + `id` (and small filter metadata). Search is a 2-step read: query vector DB for matching `id`s, then fetch full rows from Postgres.
- **Dual-Write Problem & ACID Transactions:** Writing to two separate databases without a shared transaction risks silent data drift if one fails. Using Postgres + `pgvector` keeps both writes in one **ACID transaction** (Atomicity = all-or-nothing).
- **Retry Mechanism:** Re-attempting transient network failures (timeouts, `503`, rate limits) using exponential backoff (e.g., 1s -> 2s -> 4s) and a max retry cap. Safe only when the operation is **idempotent**.
- **Single-Table Inheritance vs. Separate Tables:** One table (`items` with `kind`) is fast and avoids duplicating CRUD/search, while separate tables (`projects`, `resources`, `topics`) give stricter per-type schemas and independent expansion at the cost of querying multiple tables for cross-type search.
- **Graceful Degradation:** Keeping core functionality working (saving the URL) even when non-critical external calls (YouTube title, embedding API) fail, by marking `enrichment_status = "partial"`.
- **Sync vs. Async (Two Layers):**
  - *Request flow:* Sync waits for the work before replying (`201`); Async replies immediately (`202`) with a temporary/pending state and requires client polling + background job tracking.
  - *Server I/O:* Blocking I/O freezes a worker while waiting on network; Non-blocking (`async def` + `await`) pauses the waiting request so the worker can serve other requests concurrently.
- **Idempotency (HTTP & SQL):**
  - *HTTP level:* `GET`, `PUT`, and `DELETE` are naturally idempotent (repeating them leaves the same state); `POST` normally creates duplicates unless backed by an idempotent key or upsert.
  - *SQL level:* A `UNIQUE` constraint + `INSERT ... ON CONFLICT DO UPDATE` (Upsert) ensures repeated or concurrent syncs overwrite with the authoritative value instead of duplicating rows or double-counting pushes.
- **Safe HTTP Methods (`GET` vs `POST`):** `GET` must be read-only (never mutate server state, since browsers/crawlers can prefetch `GET` links). Even though `POST /github/sync` reads from GitHub, it writes to our Postgres database and triggers external API calls, so it must be `POST`.
- **Bearer Token Auth:** Sending `Authorization: Bearer <token>` in an HTTP header keeps secrets out of URLs (which get logged in browser history and server logs).

### Session 1 Summary
- **Got right:** Cleanly separated the JSON backend API from the frontend UI; spotted why manual GitHub sync (`POST /github/sync`) avoids constant state-checking; chose single-DB `pgvector` and single-user Bearer auth to keep v1 simple and reliable.
- **Needed clarification on:** Why single-table vs. separate-table speed works the way it does, the two layers of sync vs. async (request flow vs. server I/O), and why `POST /github/sync` is `POST` instead of `GET`.
- **Think through alone before next session:** Suppose `POST /resources` saves a YouTube URL with `enrichment_status = "partial"` because YouTube timed out. How would you design a way to retry/fill in those `"partial"` items later without creating duplicate rows?

## 2026-12-29 — Documented AI Mistake
- **What the agent got wrong:** Configured Docker Postgres on host port `5432` (and then `5433`) without checking Windows Hyper-V/WSL excluded TCP port ranges.
- **How we caught it:** `docker compose up -d` failed with `ports are not available: ... bind: An attempt was made to access a socket in a way forbidden by its access permissions`.
- **What we changed:** Ran `netsh interface ipv4 show excludedportrange protocol=tcp`, saw `5421–5520` was reserved by Windows, and moved Postgres to host port `15432:5432` in `docker-compose.yml`, `app/config.py`, `.env`, and `.env.example`.

### Session 2 Summary (Capstone Complete — 11/11)
- **Got right:** Connected Prisma <-> SQLAlchemy + Alembic mental model; understood why `request.headers` aren't logged (Bearer tokens) and why `.env` belongs in `.dockerignore`; deployed Neon `pgvector` + Render Docker service cleanly and verified live with `curl`.
- **Needed clarification on:** `503 Service Unavailable` for `/health` when Postgres is down; why `POST /github/sync` stays idempotent via SQL `ON CONFLICT DO UPDATE` (overwriting `push_count` rather than adding) and aborts with `503` before touching Postgres on `429`; Docker layer caching (`COPY pyproject.toml` before `COPY app/`).
- **Think through alone next time:** Build a small frontend (or Next.js page) that calls `GET /activity?days=365` and `POST /resources` on `https://softwareb1.onrender.com`, and design a `/resources/retry-enrichment` endpoint that backfills `"partial"` items without duplicating rows.






