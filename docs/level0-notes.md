# Level 0 Capstone Notes & Concept Map

Reference: [AI Engineer Roadmap — Level 0](https://ai-engineer-roadmap-2026.vercel.app/level/0/)

## 1. How Our Project Covers Every Level 0 Topic

| Area | What Level 0 Asks For | Where It Lives in Our Repo |
| --- | --- | --- |
| **Python** | `list` vs `tuple` vs `set` vs `dict`, generators, mutability, exceptions, context managers (`with`), `await` & why blocking inside `async def` stalls the server | `app/db.py` (`async with`), `app/crud.py` (`HTTPException`), `app/main.py` (`async def`) |
| **HTTP / REST** | Full request lifecycle, `PUT` vs `PATCH` (partial update), idempotency, `401` vs `403`, `409` (conflict), `429` (rate limit), Bearer tokens in headers | [docs/design.md](design.md), `app/auth.py` (`401`), `app/routers/*.py` (`PATCH`, `409`) |
| **FastAPI** | Pydantic request/response models, `Depends()` injection, consistent error JSON, sync vs `async` endpoints | `app/schemas.py`, `app/auth.py`, `app/main.py` (`exception_handler`) |
| **Postgres** | Joins & `GROUP BY` by hand, schema/keys/normalization, indexes (`UNIQUE`, `pgvector`) | `app/models.py`, `alembic/versions/0001_initial_schema.py` |
| **Git** | Branch -> PR -> Merge, resolving merge conflicts | We'll practice a branch + merge before finishing |
| **Docker / Deploy** | `Dockerfile` line-by-line, image vs container, layers, env secrets, reading prod logs | `docker-compose.yml` (DB now); `Dockerfile` in Step 7 |
| **Agent Workflow** | Spec -> Plan -> Diff Review -> Test, `AGENTS.md` | [AGENTS.md](../AGENTS.md), [docs/decisions.md](decisions.md), [docs/design.md](design.md) |

---

## 2. Capstone Readiness Checklist Mapping
- **GitHub API failures & rate limits (`429`, timeouts):** Coming in **Step 5** (`httpx` + `tenacity` + `respx` failure tests).
- **`pytest` tests, logging & env-based config:** `pytest` + `pydantic-settings` + `.env` are live; structured logging (`structlog`) comes in **Step 6**.
- **Stranger can clone & run from `README`:** Coming in **Step 9**.
- **Public URL works:** Coming in **Step 8**.
- **One documented AI mistake (how caught + fixed):** Will be recorded in `learning-log.md` / `README.md` before wrap-up.

---

## 3. Quick Answers to Key Level 0 Questions
- **`PUT` vs `PATCH`:** `PUT` replaces the *entire* resource; `PATCH` updates *only* the fields you send (e.g., `PATCH /projects/1` with `{"status": "done"}`).
- **`401` vs `403`:** `401 Unauthorized` = "I don't know who you are (missing/bad token)." `403 Forbidden` = "I know who you are, but you aren't allowed to do this."
- **`409 Conflict` vs `422 Validation Error`:** `422` = bad input shape (e.g., `"not-a-url"`). `409` = valid input that conflicts with existing state (e.g., duplicate `resources.url`).
- **Why blocking inside `async def` stalls the server:** `async def` runs on a single event loop. If you call a blocking function (like `time.sleep(5)` or sync `requests.get()`) inside `async def`, the loop cannot switch to other requests—every user freezes until it finishes. Use `await httpx.AsyncClient().get(...)` instead.
