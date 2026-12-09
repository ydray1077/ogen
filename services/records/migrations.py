"""Schema changes for databases created before a column existed. Idempotent; run on every deploy (seed.py)."""
from sqlalchemy import text
from sqlalchemy.engine import Engine

STATEMENTS = [
    "ALTER TABLE incidents ADD COLUMN IF NOT EXISTS kind VARCHAR(20) NOT NULL DEFAULT 'incident'",
]


def run(engine: Engine) -> None:
    with engine.begin() as c:
        for stmt in STATEMENTS:
            c.execute(text(stmt))
