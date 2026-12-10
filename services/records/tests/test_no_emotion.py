"""The emotion dial was removed from the product."""
from sqlalchemy import text

import db
import migrations
from conftest import COUNSELOR, PRINCIPAL, as_staff
from test_assessment_write import AGENT, result
from test_review import assessed


def test_no_emotion_endpoint(client):
    r = client.post("/students/1/emotion", json={"state": "fear", "intensity": 2}, headers=as_staff(COUNSELOR))
    assert r.status_code in (404, 405)


def test_file_has_no_emotion_fields(client):
    f = client.get("/students/1/file", headers=as_staff(PRINCIPAL)).json()
    assert "emotion" not in f and "suggested_emotion" not in f


def test_agent_result_with_old_emotion_field_is_still_accepted(client):
    import models
    from helpers import rows
    assessed(client, level=2)
    a = max(rows(models.Assessment), key=lambda x: x.id)
    r = client.put(f"/assessments/{a.id}/result", json=result(suggested_emotion={"state": "anger", "intensity": 2}),
                   headers=AGENT)
    assert r.status_code in (200, 409)       # an older agent still sending the field is not rejected
    r = client.get("/review/queue", headers=as_staff(COUNSELOR))
    assert r.status_code == 200 and all("suggested_emotion" not in a for a in r.json())


def test_migration_removes_dial_from_old_database():
    with db.engine.begin() as c:
        c.execute(text("CREATE TABLE emotion_states (id serial primary key, student_id int, state varchar(20))"))
        c.execute(text("ALTER TABLE assessments ADD COLUMN suggested_emotion VARCHAR(40)"))
        c.execute(text("ALTER TABLE role_permissions DROP CONSTRAINT ck_permission_known"))
        rid = c.execute(text("select id from roles where name='יועצת'")).scalar()
        c.execute(text("insert into role_permissions values (:r, 'emotion.set')"), {"r": rid})
    migrations.run(db.engine)
    migrations.run(db.engine)  # idempotent
    with db.engine.begin() as c:
        assert c.execute(text("select to_regclass('emotion_states')")).scalar() is None
        cols = {r[0] for r in c.execute(text(
            "select column_name from information_schema.columns where table_name='assessments'"))}
        assert "suggested_emotion" not in cols
        assert c.execute(text("select count(*) from role_permissions where permission='emotion.set'")).scalar() == 0
