from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.db import check_db_health

app = FastAPI(title="Project Tracker & Knowledge Base", version="0.1.0")


@app.get("/health")
async def health() -> JSONResponse:
    """Return service and PostgreSQL health status."""
    db_ok = await check_db_health()
    if not db_ok:
        return JSONResponse(
            status_code=503,
            content={"status": "error", "database": "unavailable"},
        )
    return JSONResponse(
        status_code=200,
        content={"status": "ok", "database": "ok"},
    )
