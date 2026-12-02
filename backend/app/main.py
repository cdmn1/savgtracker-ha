from fastapi import FastAPI

app = FastAPI(
    title="SAVG Tracker",
    description="Physical video game and hardware collection manager",
    version="0.1.0",
)


@app.get("/api/health", tags=["system"])
async def health() -> dict[str, str]:
    """Liveness endpoint; database readiness will be added with the DB session layer."""
    return {"status": "ok", "application": "savgtracker"}
