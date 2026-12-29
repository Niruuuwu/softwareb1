# System Design: Personal Project Tracker & Knowledge Base

## 1. Overview
A JSON backend API built with **FastAPI** and **PostgreSQL (`pgvector`)**, containerized with **Docker**, and deployed to a public URL.
Core capabilities:
- Track project ideas (`todo`, `done`, `discarded`), learning topics, and saved resources (YouTube links & web pages).
- Auto-fetch YouTube video titles and generate vector embeddings on save with graceful fallback.
- Semantic search across projects, resources, and topics using `pgvector`.
- Manual, idempotent GitHub sync (`POST /github/sync`) for pushed repos and daily push counts (green-dot chart data).

---

## 2. Authentication & Error Format
- **Authentication:** Every endpoint except `GET /health` requires `Authorization: Bearer <API_KEY>` (checked against `API_KEY` env var). Missing/invalid token returns `401 Unauthorized`.
- **Consistent Error Response:**
  ```json
  {
    "error": {
      "code": "RESOURCE_NOT_FOUND",
      "message": "Project 42 was not found."
    }
  }
  ```

---

## 3. API Contract

### Health & Dashboard
- `GET /` (unauthenticated) -> `200 OK` (serves `app/static/index.html` dashboard; client prompts for `API_KEY` in memory, no secrets embedded)
- `GET /health` (unauthenticated)
  - Checks Postgres connectivity (`SELECT 1`).
  - Returns `200 OK`: `{"status": "ok", "database": "ok"}` or `503 Service Unavailable` if DB is unreachable.

### Projects
- `GET /projects?status=todo&limit=50&offset=0` -> `200 OK` (paginated list)
- `POST /projects` -> `201 Created` (body: `title`, `notes?`, `status?`, `repo_url?`)
- `PATCH /projects/{id}` -> `200 OK` (partial update: `title?`, `notes?`, `status?`, `repo_url?`)
- `DELETE /projects/{id}` -> `204 No Content`

### Resources (YouTube Links & Saved Pages)
- `GET /resources?kind=youtube&status=todo&limit=50&offset=0` -> `200 OK`
- `POST /resources` -> `201 Created` (body: `url`, `kind?`, `title?`, `notes?`, `status?`)
  - If `kind == "youtube"` and `title` is omitted, fetches video title from YouTube.
- `PATCH /resources/{id}` -> `200 OK`
- `DELETE /resources/{id}` -> `204 No Content`

### Topics to Learn
- `GET /topics?status=todo&limit=50&offset=0` -> `200 OK`
- `POST /topics` -> `201 Created` (body: `title`, `notes?`, `status?`)
- `PATCH /topics/{id}` -> `200 OK`
- `DELETE /topics/{id}` -> `204 No Content`

### Semantic Search
- `GET /search?q=database&limit=10` -> `200 OK`
  - Embeds `q`, queries `pgvector` cosine similarity across `projects`, `resources`, and `topics`, merges and sorts by similarity score.

### GitHub Sync & Activity
- `POST /github/sync` -> `200 OK`
  - Calls GitHub REST API using `GITHUB_TOKEN`, upserts repos and daily push counts, returns `{"repos_synced": N, "days_updated": M}`.
- `GET /repos?limit=50&offset=0` -> `200 OK` (reads `github_repos` from Postgres)
- `GET /activity?days=365` -> `200 OK` (reads aggregated daily push counts from `daily_pushes` for the green-dot chart)

---

## 4. Data Model (PostgreSQL + `pgvector`)

All status columns use valid values: `'todo'`, `'done'`, `'discarded'`.
All `enrichment_status` columns use: `'complete'`, `'partial'`.

1. **`projects`**
   - `id` (SERIAL PRIMARY KEY)
   - `title` (TEXT NOT NULL)
   - `notes` (TEXT)
   - `status` (TEXT NOT NULL DEFAULT `'todo'`)
   - `repo_url` (TEXT)
   - `embedding` (`vector(1536)` NULLABLE)
   - `enrichment_status` (TEXT NOT NULL DEFAULT `'partial'`)
   - `created_at` (TIMESTAMPTZ DEFAULT NOW())
   - `updated_at` (TIMESTAMPTZ DEFAULT NOW())

2. **`resources`**
   - `id` (SERIAL PRIMARY KEY)
   - `kind` (TEXT NOT NULL — `'youtube'` or `'page'`)
   - `url` (TEXT NOT NULL UNIQUE)
   - `title` (TEXT)
   - `notes` (TEXT)
   - `status` (TEXT NOT NULL DEFAULT `'todo'`)
   - `embedding` (`vector(1536)` NULLABLE)
   - `enrichment_status` (TEXT NOT NULL DEFAULT `'partial'`)
   - `created_at` (TIMESTAMPTZ DEFAULT NOW())
   - `updated_at` (TIMESTAMPTZ DEFAULT NOW())

3. **`topics`**
   - `id` (SERIAL PRIMARY KEY)
   - `title` (TEXT NOT NULL)
   - `notes` (TEXT)
   - `status` (TEXT NOT NULL DEFAULT `'todo'`)
   - `embedding` (`vector(1536)` NULLABLE)
   - `enrichment_status` (TEXT NOT NULL DEFAULT `'partial'`)
   - `created_at` (TIMESTAMPTZ DEFAULT NOW())
   - `updated_at` (TIMESTAMPTZ DEFAULT NOW())

4. **`github_repos`**
   - `id` (SERIAL PRIMARY KEY)
   - `github_repo_id` (BIGINT NOT NULL UNIQUE)
   - `full_name` (TEXT NOT NULL)
   - `description` (TEXT)
   - `html_url` (TEXT NOT NULL)
   - `default_branch` (TEXT)
   - `pushed_at` (TIMESTAMPTZ)
   - `synced_at` (TIMESTAMPTZ NOT NULL DEFAULT NOW())

5. **`daily_pushes`**
   - `id` (SERIAL PRIMARY KEY)
   - `repo_id` (INTEGER NOT NULL REFERENCES `github_repos(id)` ON DELETE CASCADE)
   - `push_date` (DATE NOT NULL)
   - `push_count` (INTEGER NOT NULL DEFAULT 0)
   - `UNIQUE (repo_id, push_date)`

---

## 5. Service Flows

### Flow A: `POST /resources` (YouTube Link + Graceful Degradation)
1. Validate input (`url` format, `kind`, `status`) with Pydantic.
2. If `kind == "youtube"` and `title` not provided: call YouTube oEmbed/API with `async def` + 3s timeout. On failure, leave `title = None` and mark `partial`.
3. If text (`title` or `notes`) is available: call Embedding API with 3s timeout. On failure, leave `embedding = None` and mark `partial`.
4. Insert into `resources` in a single Postgres transaction (`409 Conflict` if `url` already exists).
5. Return `201 Created` with the saved resource and `enrichment_status`.

### Flow B: `POST /github/sync` (Idempotent Sync)
1. Call GitHub API (`/user/repos` + recent push events) using `GITHUB_TOKEN` with a 10s timeout.
2. In a Postgres transaction, upsert `github_repos` on `github_repo_id`.
3. Aggregate push counts per `(repo_id, push_date)` and upsert `daily_pushes` on `(repo_id, push_date)` (`DO UPDATE SET push_count = EXCLUDED.push_count`).
4. Return `200 OK` with sync counts.

### Flow C: `GET /search?q=...`
1. Generate embedding for query `q` (timeout 3s).
2. Run `pgvector` cosine similarity (`<=>`) against `projects`, `resources`, and `topics` where `embedding IS NOT NULL`.
3. Merge, sort by score, and return top `limit` results.

---

## 6. Failure Table

| Scenario | Behavior | HTTP Status | Recovery / Notes |
| --- | --- | --- | --- |
| Missing or wrong `Bearer` token | Reject before route handler | `401 Unauthorized` | Client sends valid `API_KEY` |
| Invalid JSON / bad URL / bad `status` | Pydantic validation fails | `422 Unprocessable Entity` | Client fixes payload |
| Duplicate resource `url` | `UNIQUE(url)` violation caught | `409 Conflict` | Return existing or error |
| Item ID not found | Row missing in Postgres | `404 Not Found` | — |
| YouTube oEmbed timeout/error on `POST` | Save URL anyway, `enrichment_status="partial"` | `201 Created` | Retry enrichment later |
| Embedding API down on `POST` | Save row with `embedding=NULL`, `partial` | `201 Created` | Retry enrichment later |
| Embedding API down on `GET /search` | Cannot embed query `q` | `503 Service Unavailable` | Retry when API recovers |
| GitHub API timeout / `429` / `5xx` | Abort sync before DB writes | `502 Bad Gateway` or `503` | Existing Postgres data untouched |
| PostgreSQL down | `/health` reports DB error; routes fail | `503 Service Unavailable` | Check DB container / connection |
