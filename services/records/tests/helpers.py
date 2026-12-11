from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

import db
import models


def incident_body(student_ids=(1, 2), description="דחף ילד בהפסקה", types=("violence",), **kw):
    when = kw.pop("occurred_at", datetime.now(timezone.utc) - timedelta(hours=1))
    kw.setdefault("roles", {sid: "involved" for sid in student_ids})
    return {"occurred_at": when.isoformat(), "types": list(types), "student_ids": list(student_ids),
            "description": description, **kw}


def count(model, *where) -> int:
    with db.SessionLocal() as s:
        return s.scalar(select(func.count()).select_from(model).where(*where))


def rows(model, *where):
    with db.SessionLocal() as s:
        return s.scalars(select(model).where(*where)).all()
