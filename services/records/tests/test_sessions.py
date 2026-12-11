from sqlalchemy import text

import db
import migrations
import models
from conftest import COORDINATOR, COUNSELOR, PRINCIPAL, VICE, as_staff
from helpers import count, incident_body, rows


def session_body(description="שיחה שבועית. סיפר שהשבוע היה טוב יותר בבית.", **kw):
    return {**incident_body(types=[], description=description, **kw), "kind": "session"}


def test_counselor_logs_session(client):
    r = client.post("/incidents", json=session_body(student_ids=[4]), headers=as_staff(COUNSELOR))
    assert r.status_code == 201, r.text
    assert r.json()["kind"] == "session" and r.json()["types"] == []


def test_session_triggers_assessment_and_outbox(client):
    client.post("/incidents", json=session_body(student_ids=[4]), headers=as_staff(COUNSELOR))
    assert count(models.Assessment, models.Assessment.status == "pending") == 1
    [event] = rows(models.Outbox)
    assert event.payload["kind"] == "session"


def test_session_needs_session_create(client):
    # רכזת and סגנית may log incidents but not counseling sessions
    for who in (COORDINATOR, VICE):
        r = client.post("/incidents", json=session_body(), headers=as_staff(who))
        assert r.status_code == 403
        assert r.json()["error"]["details"]["permission"] == "session.create"


def test_incident_still_needs_incident_create(client):
    assert client.post("/incidents", json=incident_body(), headers=as_staff(COORDINATOR)).status_code == 201


def test_session_with_types_422(client):
    r = client.post("/incidents", json={**session_body(), "types": ["violence"]}, headers=as_staff(COUNSELOR))
    assert r.status_code == 422


def test_incident_without_types_still_422(client):
    r = client.post("/incidents", json={**incident_body(), "types": []}, headers=as_staff(COUNSELOR))
    assert r.status_code == 422


def test_red_flag_in_session(client):
    r = client.post("/incidents", json=session_body(description="בשיחה אמר בשקט שהוא רוצה למות"),
                    headers=as_staff(COUNSELOR))
    assert r.json()["red_flag"] is True
    assert count(models.Alert, models.Alert.kind == "red_flag") == 3


def test_file_shows_kind(client):
    client.post("/incidents", json=incident_body(student_ids=[4]), headers=as_staff(COUNSELOR))
    client.post("/incidents", json=session_body(student_ids=[4]), headers=as_staff(COUNSELOR))
    kinds = sorted(i["kind"] for i in client.get("/students/4/file", headers=as_staff(PRINCIPAL)).json()["incidents"])
    assert kinds == ["incident", "session"]


def test_edit_cannot_change_kind(client):
    inc = client.post("/incidents", json=session_body(student_ids=[4]), headers=as_staff(COUNSELOR)).json()
    r = client.put(f"/incidents/{inc['id']}", json={**session_body(student_ids=[4]), "kind": "incident",
                                                    "types": ["violence"]}, headers=as_staff(COUNSELOR))
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "KIND_CHANGE"


def test_edit_session_keeps_kind(client):
    inc = client.post("/incidents", json=session_body(student_ids=[4]), headers=as_staff(COUNSELOR)).json()
    r = client.put(f"/incidents/{inc['id']}", json=session_body(student_ids=[4], description="סיכום מתוקן לשיחה"),
                   headers=as_staff(COUNSELOR))
    assert r.status_code == 200 and r.json()["kind"] == "session" and r.json()["version"] == 2


def test_migration_adds_kind_to_old_table():
    with db.engine.begin() as c:
        c.execute(text("ALTER TABLE incidents DROP COLUMN kind"))
    migrations.run(db.engine)
    migrations.run(db.engine)  # idempotent
    with db.engine.begin() as c:
        cols = {r[0] for r in c.execute(text(
            "select column_name from information_schema.columns where table_name='incidents'"))}
    assert "kind" in cols


def test_seed_adds_new_permission_to_existing_role(client):
    import seed
    from sqlalchemy import delete, select
    with db.SessionLocal() as s:
        rid = s.scalar(select(models.Role.id).where(models.Role.name == "יועצת"))
        s.execute(delete(models.RolePermission).where(models.RolePermission.role_id == rid,
                                                      models.RolePermission.permission == "session.create"))
        meta = s.get(models.AppMeta, "known_permissions")   # as if session.create were new to the product
        meta.value = [p for p in meta.value if p != "session.create"]
        s.commit()
        seed.run(s)
    assert client.post("/incidents", json=session_body(), headers=as_staff(COUNSELOR)).status_code == 201


def test_migration_refreshes_permission_check():
    with db.engine.begin() as c:
        c.execute(text("ALTER TABLE role_permissions DROP CONSTRAINT ck_permission_known"))
        c.execute(text("ALTER TABLE role_permissions ADD CONSTRAINT ck_permission_known "
                       "CHECK (permission IN ('incident.create')) NOT VALID"))
    migrations.run(db.engine)
    with db.engine.begin() as c:
        rid = c.execute(text("select id from roles where name='רכזת'")).scalar()
        c.execute(text("insert into role_permissions values (:r, 'session.create')"), {"r": rid})


def test_session_with_red_flag_becomes_incident(client):
    r = client.post("/incidents", json=session_body(student_ids=[4], description="בשיחה השבועית אמר בשקט שהוא רוצה למות"),
                    headers=as_staff(COUNSELOR))
    body = r.json()
    assert r.status_code == 201
    assert body["kind"] == "incident" and body["types"] == ["self_harm_concern"] and body["from_session"] is True
    [event] = rows(models.Outbox)
    assert event.payload["kind"] == "incident"
    f = client.get("/students/4/file", headers=as_staff(PRINCIPAL)).json()
    assert f["incidents"][0]["kind"] == "incident" and f["incidents"][0]["from_session"] is True


def test_session_red_flag_at_home_maps_to_other(client):
    r = client.post("/incidents", json=session_body(student_ids=[4], description="סיפר שאבא מרביץ לי בבית כשהוא כועס"),
                    headers=as_staff(COUNSELOR))
    assert r.json()["kind"] == "incident" and r.json()["types"] == ["other"]


def test_plain_session_stays_session(client):
    r = client.post("/incidents", json=session_body(student_ids=[4]), headers=as_staff(COUNSELOR))
    assert r.json()["kind"] == "session" and r.json()["from_session"] is False


def test_edit_of_reclassified_session_keeps_it_an_incident(client):
    inc = client.post("/incidents", json=session_body(student_ids=[4], description="אמר שהוא רוצה למות"),
                      headers=as_staff(COUNSELOR)).json()
    r = client.put(f"/incidents/{inc['id']}", json=session_body(student_ids=[4], description="אמר שהוא רוצה למות, ובכה"),
                   headers=as_staff(COUNSELOR))
    assert r.status_code == 200 and r.json()["kind"] == "incident" and r.json()["version"] == 2


def test_type_rule_fires_for_reclassified_session(client):
    client.post("/alert-rules", json={"kind": "type", "params": {"type": "self_harm_concern"}}, headers=as_staff(PRINCIPAL))
    client.post("/incidents", json=session_body(student_ids=[4], description="אמר שהוא רוצה למות"), headers=as_staff(COUNSELOR))
    assert count(models.Alert, models.Alert.kind == "rule") == 1


def test_edit_reclassified_session_without_flag_words_keeps_types(client):
    inc = client.post("/incidents", json=session_body(student_ids=[4], description="אמר שהוא רוצה למות"),
                      headers=as_staff(COUNSELOR)).json()
    r = client.put(f"/incidents/{inc['id']}", json=session_body(student_ids=[4], description="תיקון: אמר שקשה לו מאוד"),
                   headers=as_staff(COUNSELOR))
    assert r.status_code == 200 and r.json()["kind"] == "incident" and r.json()["types"] == ["self_harm_concern"]
