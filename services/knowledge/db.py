from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

import models
from config import settings

engine = create_engine(settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def init_schema() -> None:
    with engine.begin() as c:
        c.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    models.Base.metadata.create_all(engine)


def reset_schema() -> None:
    """Tests only."""
    models.Base.metadata.drop_all(engine)
    init_schema()


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
