# Backend

FastAPI service with asynchronous SQLAlchemy sessions and Alembic-managed PostgreSQL migrations.

## Local development

From the repository root:

```bash
cp .env.example .env
docker compose up --build
```

The collection UI is available at http://localhost:8000, with API documentation at
http://localhost:8000/docs. PostgreSQL is only exposed on the internal Compose network.

- Liveness: `GET /api/health` (does not require PostgreSQL)
- Readiness: `GET /api/ready` (returns HTTP 503 if PostgreSQL is unavailable)
- API docs: `/docs`

The container runs `alembic upgrade head` before starting the API. The initial
Alembic revision executes the canonical schema in
`database/migrations/0001_initial.sql`. The migration is deliberately not
reversible; use a backup and forward migrations to manage real collection data.

For running the backend directly, install from this directory with
`pip install -e '.[dev]'`, set `SAVGTRACKER_DATABASE_URL`, then run:

```bash
alembic -c alembic.ini upgrade head
uvicorn app.main:app --reload
```
