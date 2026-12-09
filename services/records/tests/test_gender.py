from sqlalchemy import text

import db
import migrations
from conftest import COUNSELOR, as_staff


def test_students_have_gender(client):
    data = client.get("/students", headers=as_staff(COUNSELOR)).json()
    assert {s["gender"] for s in data} <= {"male", "female", "other"}
    by_name = {s["name"].split()[0]: s["gender"] for s in data}
    assert by_name["תמר"] == "female" and by_name["אורי"] == "male"


def test_file_shows_gender(client):
    f = client.get("/students/1/file", headers=as_staff(COUNSELOR)).json()
    assert f["student"]["gender"] in ("male", "female", "other")


def test_migration_adds_gender_and_fills_other():
    with db.engine.begin() as c:
        c.execute(text("ALTER TABLE students DROP COLUMN gender"))
    migrations.run(db.engine)
    with db.engine.begin() as c:
        vals = {r[0] for r in c.execute(text("select gender from students"))}
    assert vals == {"other"}
