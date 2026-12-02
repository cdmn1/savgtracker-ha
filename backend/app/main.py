from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.collection import router as collection_router
from app.api.taxonomy import router as taxonomy_router
from app.core.config import get_settings
from app.db.session import engine
from app.web import STATIC_DIR
from app.web import router as web_router

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    description="Physical video game and hardware collection manager",
    version=settings.app_version,
)


app.include_router(taxonomy_router)
app.include_router(collection_router)
app.include_router(web_router)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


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


@app.middleware("http")
async def home_assistant_ingress(request: Request, call_next):
    """Honor Home Assistant's dynamic ingress prefix and restrict ingress traffic."""
    client_host = request.client.host if request.client else ""
    is_local_health_check = (
        request.url.path in {"/api/health", "/api/ready"}
        and client_host in {"127.0.0.1", "::1", "localhost"}
    )
    if settings.ingress_only and client_host != "172.30.32.2" and not is_local_health_check:
        return JSONResponse(
            status_code=403,
            content={"detail": "Requests must come through Home Assistant ingress"},
        )

    ingress_path = request.headers.get("X-Ingress-Path", "").strip().rstrip("/")
    if not ingress_path.startswith("/") or ingress_path.startswith("//"):
        ingress_path = ""
    request.state.ingress_path = ingress_path

    response = await call_next(request)
    location = response.headers.get("location")
    if (
        ingress_path
        and location
        and location.startswith("/")
        and not location.startswith(f"{ingress_path}/")
    ):
        response.headers["location"] = f"{ingress_path}{location}"
    return response
