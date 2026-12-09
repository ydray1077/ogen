import os
from pathlib import Path

import pytest

TEST_DB = os.environ.get("TEST_DATABASE_URL")
if not TEST_DB:
    raise RuntimeError("TEST_DATABASE_URL must point to a PostgreSQL test database with pgvector")
os.environ["DATABASE_URL"] = TEST_DB
os.environ["SERVICE_TOKENS"] = "agent:test-agent-token"

from fastapi.testclient import TestClient  # noqa: E402

import db  # noqa: E402
import ingest  # noqa: E402
from fakes import FakeEmbedder, FakeTagger  # noqa: E402
from main import app  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "corpus"
AGENT = {"X-Service-Token": "test-agent-token"}


@pytest.fixture(autouse=True)
def fresh_db():
    db.reset_schema()
    yield


@pytest.fixture
def embedder():
    return FakeEmbedder()


@pytest.fixture
def loaded(embedder):
    with db.SessionLocal() as s:
        return ingest.run(s, FIX, embedder, FakeTagger())


@pytest.fixture
def client(embedder, loaded):
    app.state.embedder = embedder
    return TestClient(app)
