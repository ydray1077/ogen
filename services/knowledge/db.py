from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

import models
from config import settings

engine = create_engine(settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


MIGRATIONS = [
    "ALTER TABLE circulars ADD COLUMN IF NOT EXISTS collection VARCHAR(20) NOT NULL DEFAULT 'circulars'",
    "ALTER TABLE circulars ADD COLUMN IF NOT EXISTS publisher TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE circulars ADD COLUMN IF NOT EXISTS license TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE circulars ADD COLUMN IF NOT EXISTS commercial_ok BOOLEAN NOT NULL DEFAULT false",
    "ALTER TABLE circulars ADD COLUMN IF NOT EXISTS topics INTEGER[] NOT NULL DEFAULT '{}'",
    "ALTER TABLE circulars ADD COLUMN IF NOT EXISTS hats VARCHAR(20)[] NOT NULL DEFAULT '{}'",
    "ALTER TABLE chunks ADD COLUMN IF NOT EXISTS collection VARCHAR(20) NOT NULL DEFAULT 'circulars'",
    "ALTER TABLE circulars ADD COLUMN IF NOT EXISTS effective_date DATE",
]


def init_schema() -> None:
    with engine.begin() as c:
        c.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    models.Base.metadata.create_all(engine)
    with engine.begin() as c:
        for stmt in MIGRATIONS:
            c.execute(text(stmt))


def reset_schema() -> None:
    """Tests only."""
    models.Base.metadata.drop_all(engine)
    init_schema()


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
