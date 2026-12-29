import os

import pytest

TEST_DB = os.environ.get("TEST_DATABASE_URL")
if not TEST_DB:
    raise RuntimeError("TEST_DATABASE_URL must point to a PostgreSQL test database")
os.environ["DATABASE_URL"] = TEST_DB
os.environ["SERVICE_TOKENS"] = "frontend:test-frontend-token,agent:test-agent-token"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402

import db  # noqa: E402
import models  # noqa: E402
import seed  # noqa: E402
from main import app  # noqa: E402

SERVICE = {"X-Service-Token": "test-frontend-token"}


@pytest.fixture(autouse=True)
def fresh_db():
    models.Base.metadata.drop_all(db.engine)
    models.Base.metadata.create_all(db.engine)
    with db.SessionLocal() as s:
        seed.run(s, students=True)
    yield


@pytest.fixture
def client():
    return TestClient(app)


def staff_id(email: str) -> int:
    with db.SessionLocal() as s:
        return s.scalar(select(models.Staff.id).where(models.Staff.email == email))


def as_staff(email: str) -> dict:
    return {**SERVICE, "X-Staff-Id": str(staff_id(email))}


# seed emails
PRINCIPAL = "principal@ogen.demo"
VICE = "vice@ogen.demo"
COUNSELOR = "counselor@ogen.demo"
COORDINATOR = "coordinator@ogen.demo"
ADMIN = "admin@ogen.demo"
