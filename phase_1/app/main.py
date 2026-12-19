from fastapi import FastAPI

from app.routers.health import router as health_router

app = FastAPI(title="Project Tracker API")
app.include_router(health_router)
