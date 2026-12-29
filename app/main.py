from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.db import check_db_health
from app.routers import github, projects, resources, search, topics

app = FastAPI(title="Project Tracker & Knowledge Base", version="0.1.0")


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    """Format HTTPException consistently as {"error": {"code", "message"}}."""
    if isinstance(exc.detail, dict) and "code" in exc.detail and "message" in exc.detail:
        payload = {"error": {"code": exc.detail["code"], "message": exc.detail["message"]}}
    else:
        payload = {"error": {"code": f"HTTP_{exc.status_code}", "message": str(exc.detail)}}
    return JSONResponse(status_code=exc.status_code, content=payload)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    """Format Pydantic/FastAPI 422 validation errors consistently."""
    first = exc.errors()[0] if exc.errors() else {}
    loc = ".".join(str(part) for part in first.get("loc", []))
    msg = first.get("msg", "Validation error")
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "VALIDATION_ERROR", "message": f"{loc}: {msg}" if loc else msg}},
    )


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


app.include_router(projects.router)
app.include_router(resources.router)
app.include_router(topics.router)
app.include_router(github.router)
app.include_router(search.router)
