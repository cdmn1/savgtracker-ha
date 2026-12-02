from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import engine
from app.api.taxonomy import router as taxonomy_router

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    description="Physical video game and hardware collection manager",
    version=settings.app_version,
)


app.include_router(taxonomy_router)


@app.get("/api/health", tags=["system"])
async def health() -> dict[str, str]:
    """Liveness check; does not depend on PostgreSQL."""
    return {"status": "ok", "application": "savgtracker"}


@app.get("/api/ready", tags=["system"])
async def readiness() -> dict[str, str]:
    """Readiness check; returns 503 when PostgreSQL cannot answer a query."""
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database is unavailable",
        ) from exc
    return {"status": "ready", "database": "ok"}
