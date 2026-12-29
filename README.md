# Project Tracker & Knowledge Base API

A personal project tracker, knowledge base, and GitHub activity syncer built with **FastAPI**, **PostgreSQL (`pgvector`)**, **SQLAlchemy + Alembic**, and **Docker**.

## Features
- **Project, Topic & Resource Tracking:** Manage `projects`, `topics`, and saved `resources` (YouTube links & web pages) across `todo`, `done`, and `discarded` states.
- **YouTube Auto-Enrichment & Graceful Fallback:** Automatically fetches YouTube video titles via `youtube.com/oembed` and generates vector embeddings on save, falling back to `enrichment_status = "partial"` if external APIs time out or are unconfigured.
- **Semantic Search (`pgvector`):** `GET /search?q=...` embeds your query and ranks cosine-similarity matches across `projects`, `resources`, and `topics`.
- **Idempotent GitHub Sync & Daily Push Chart:** `POST /github/sync` fetches your repos and recent push events with `tenacity` retries and upserts them into Postgres; `GET /repos` and `GET /activity` serve your dashboard from Postgres even if GitHub is down.
- **Production Habits:** Bearer token auth (`Authorization: Bearer <API_KEY>`), consistent `{"error": {"code", "message"}}` responses, structured JSON logs via `structlog`, and Alembic migrations.

---

## Quick Start (Docker Compose — Recommended)

1. **Clone the repository:**
   ```bash
   git clone https://github.com/Niruuuwu/softwareb1.git
   cd softwareb1
   ```

2. **Create your `.env` file:**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set your own `API_KEY` (and optionally `GITHUB_TOKEN` + `EMBEDDING_API_KEY`).

3. **Start PostgreSQL (`pgvector`) and the FastAPI app:**
   ```bash
   docker compose up -d --build
   ```
   On startup, the `app` container automatically runs `alembic upgrade head` and starts `uvicorn` on port `8000`.

4. **Verify `/health`:**
   ```bash
   curl -i http://localhost:8000/health
   # HTTP/1.1 200 OK -> {"status":"ok","database":"ok"}
   ```

---

## Local Development & Running Tests (`uv`)

Requires **Python 3.11+**, **`uv`**, and **Docker** (for the `pgvector` database on port `15432`):

```bash
# 1. Start only the Postgres container
docker compose up -d db

# 2. Install dependencies into .venv
uv sync

# 3. Apply database migrations
uv run alembic upgrade head

# 4. Run the test suite (19 tests)
uv run pytest -v

# 5. Run the API locally
uv run uvicorn app.main:app --reload
```

---

## Example API Calls (`curl`)

All endpoints except `GET /health` require `Authorization: Bearer <API_KEY>`.

```bash
# Create a project
curl -X POST http://localhost:8000/projects \
  -H "Authorization: Bearer dev-secret-key" \
  -H "Content-Type: application/json" \
  -d '{"title": "Build project tracker", "status": "todo"}'

# Save a YouTube video (auto-fetches title if reachable)
curl -X POST http://localhost:8000/resources \
  -H "Authorization: Bearer dev-secret-key" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "kind": "youtube"}'

# Sync GitHub repos & push activity
curl -X POST http://localhost:8000/github/sync \
  -H "Authorization: Bearer dev-secret-key"

# Fetch daily push counts for the green-dot chart
curl http://localhost:8000/activity?days=365 \
  -H "Authorization: Bearer dev-secret-key"

# Semantic search across projects, resources, and topics
curl "http://localhost:8000/search?q=database&limit=10" \
  -H "Authorization: Bearer dev-secret-key"
```

---

## Documentation
- [System Design & Failure Table](docs/design.md)
- [Architecture Decisions](docs/decisions.md)
- [Level 0 Capstone Notes](docs/level0-notes.md)
- [Learning Log](learning-log.md)
