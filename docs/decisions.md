# Architecture & Design Decisions

<!-- Record each decision here: decision, options, your reason, and date. -->

## 1. Project Layout
- **Date:** 2026-12-19
- **Options:**
  - Option A — Layered (`routers/` → `services/` → `repositories/` + `schemas/` + `config.py`): Clean separation of HTTP, logic, and DB queries; more files up front.
  - Option B — Feature-grouped (`projects/`, `github/`): Easy to find one feature; shared DB models and cross-feature queries get awkward.
  - Option C — Flat (`main.py`, `models.py`, `schemas.py`, `db.py`): Minimal boilerplate; gets crowded as tests and external API logic grow.
- **Decision:** Option A — Layered
- **Reason:** Chose Option A for clean separation of concerns, dependency injection, and easier unit testing across layers.

## 2. Sync vs Async DB Access
- **Date:** 2026-12-19
- **Options:**
  - Option A — Sync DB (`def` routes + sync driver) + Async only for GitHub (`httpx.AsyncClient`): Simpler to debug and test; blocks one thread per DB query.
  - Option B — Full Async DB (`async def` + `asyncpg` + async SQLAlchemy): Non-blocking under high concurrency; trickier async sessions and test fixtures.
- **Decision:** Option A — Sync DB + Async only for GitHub
- **Reason:** Chose Option A because it feels simpler and faster to build without needing full-async complexity for the database.

## 3. ORM vs Raw SQL
- **Date:** 2026-12-19
- **Options:**
  - Option A — SQLAlchemy ORM: Python classes/methods instead of SQL strings; less boilerplate, adds ORM abstraction.
  - Option B — Raw SQL (`psycopg`): Exact SQL queries; zero hidden magic, manual row mapping.
  - Option C — SQLAlchemy Core: Python SQL expression builder; middle ground, extra API to learn.
- **Decision:** Option A — SQLAlchemy ORM
- **Reason:** Chose Option A for lower SQL syntax effort via ORM models and methods.

## 4. Migrations
- **Date:** 2026-12-19
- **Options:**
  - Option A — `Base.metadata.create_all()` on startup: Auto-creates missing tables in 1 line; can't alter existing columns later.
  - Option B — Alembic migrations: Versioned migration files for altering tables/columns safely over time; extra setup and CLI commands.
- **Decision:** Option B — Alembic migrations
- **Reason:** Chose Option B because it is more scalable as the schema evolves.
