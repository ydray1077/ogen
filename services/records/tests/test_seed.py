from sqlalchemy import select

import db
import models


def test_seed_student_names_unique():
    with db.SessionLocal() as s:
        names = s.scalars(select(models.Student.name)).all()
    assert len(names) == 24
    assert len(set(names)) == 24
