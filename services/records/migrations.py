"""Schema changes for databases created before a column existed. Idempotent; run on every deploy (seed.py)."""
from sqlalchemy import text
from sqlalchemy.engine import Engine

import permissions

_PERMS = ", ".join(f"'{p}'" for p in sorted(permissions.ALL))

STATEMENTS = [
    "ALTER TABLE incidents ADD COLUMN IF NOT EXISTS kind VARCHAR(20) NOT NULL DEFAULT 'incident'",
    "ALTER TABLE plans ADD COLUMN IF NOT EXISTS recommendation JSON",
    "ALTER TABLE incidents ADD COLUMN IF NOT EXISTS from_session BOOLEAN NOT NULL DEFAULT false",
    "ALTER TABLE participants ADD COLUMN IF NOT EXISTS role VARCHAR(20)",
    "ALTER TABLE assessments ADD COLUMN IF NOT EXISTS patterns JSON",
    "ALTER TABLE assessments ADD COLUMN IF NOT EXISTS why JSON",
    "ALTER TABLE students ADD COLUMN IF NOT EXISTS gender VARCHAR(10) NOT NULL DEFAULT 'other'",
    "ALTER TABLE plans ADD COLUMN IF NOT EXISTS school_conflicts JSON NOT NULL DEFAULT '[]'",
    "ALTER TABLE alerts ADD COLUMN IF NOT EXISTS level INTEGER",
    # The emotion dial was removed from the product.
    "DROP TABLE IF EXISTS emotion_states",
    "ALTER TABLE assessments DROP COLUMN IF EXISTS suggested_emotion",
    # The permission list changes; drop permissions no longer in the product, then keep the check
    # constraint in step with permissions.ALL.
    "ALTER TABLE role_permissions DROP CONSTRAINT IF EXISTS ck_permission_known",
    f"DELETE FROM role_permissions WHERE permission NOT IN ({_PERMS})",
    f"ALTER TABLE role_permissions ADD CONSTRAINT ck_permission_known CHECK (permission IN ({_PERMS}))",
]


def run(engine: Engine) -> None:
    with engine.begin() as c:
        for stmt in STATEMENTS:
            c.execute(text(stmt))
