from sqlalchemy import delete, select

import db
import models
import seed


def test_seed_student_names_unique():
    with db.SessionLocal() as s:
        names = s.scalars(select(models.Student.name)).all()
    assert len(names) == 24
    assert len(set(names)) == 24


def test_a_deploy_does_not_bring_demo_students_back_or_guess_gender():
    with db.SessionLocal() as s:
        s.execute(delete(models.Student))
        s.add(models.Student(name="נועם לוי", class_name="ז1"))
        s.commit()
        seed.run(s)
        assert [(x.name, x.gender) for x in s.scalars(select(models.Student))] == [("נועם לוי", "other")]
