# records

Owns staff, roles and permissions, students, incidents, assessments, alerts and the access log. FastAPI + PostgreSQL.

## Run

```bash
cp .env.example .env   # then edit
uv sync
uv run python seed.py
uv run uvicorn main:app --host 127.0.0.1 --port 8001
```

## Test

Tests need a PostgreSQL database they may wipe:

```bash
TEST_DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/records_test uv run pytest -q
```

## Calling it

Every request except `GET /health` sends `X-Service-Token` (one of `SERVICE_TOKENS`). Every request except `/health` and `/auth/login` also sends `X-Staff-Id`; permissions are loaded from the database on each request. Errors are `{"error": {"code", "message", "details"}}`.
