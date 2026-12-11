from sqlalchemy import update

import db
import models
from conftest import COUNSELOR, as_staff
from helpers import incident_body, rows


def post(client, **kw):
    return client.post("/incidents", json=incident_body(**kw), headers=as_staff(COUNSELOR))


def file_of(client, sid):
    return client.get(f"/students/{sid}/file", headers=as_staff(COUNSELOR)).json()


def names():
    return {s.id: s.name for s in rows(models.Student)}


def test_roles_saved_and_in_file(client):
    r = post(client, student_ids=[1, 2], roles={1: "initiator", 2: "target"})
    assert r.status_code == 201, r.text
    inc = file_of(client, 2)["incidents"][0]
    n = names()
    assert inc["my_role"] == "target"
    assert inc["participants"] == [{"student_id": 1, "name": n[1], "role": "initiator"},
                                   {"student_id": 2, "name": n[2], "role": "target"}]


def test_missing_role_422(client):
    r = post(client, student_ids=[1, 2], roles={1: "initiator"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "ROLE_MISSING"
    assert r.json()["error"]["details"]["student_ids"] == [2]


def test_role_for_unlisted_student_422(client):
    r = post(client, student_ids=[1, 2], roles={1: "initiator", 2: "target", 9: "witness"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "ROLE_STUDENT_NOT_LISTED"


def test_bad_role_value_422(client):
    r = post(client, student_ids=[1, 2], roles={1: "boss", 2: "target"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION"


def test_session_roles_ignored(client):
    body = {**incident_body(student_ids=[4], types=[], description="שיחה שבועית רגילה",
                            roles={4: "initiator"}), "kind": "session"}
    r = client.post("/incidents", json=body, headers=as_staff(COUNSELOR))
    assert r.status_code == 201, r.text
    assert [p.role for p in rows(models.Participant)] == [None]


def test_refiled_session_gets_involved(client):
    body = {**incident_body(student_ids=[4, 5], types=[], description="בשיחה אמר בשקט שהוא רוצה למות",
                            roles={}), "kind": "session"}
    r = client.post("/incidents", json=body, headers=as_staff(COUNSELOR))
    assert r.status_code == 201, r.text
    assert r.json()["kind"] == "incident"
    assert sorted(p.role for p in rows(models.Participant)) == ["involved", "involved"]


def test_roles_only_edit_makes_new_version(client):
    body = incident_body(student_ids=[1, 2], roles={1: "initiator", 2: "target"})
    inc = client.post("/incidents", json=body, headers=as_staff(COUNSELOR)).json()
    r = client.put(f"/incidents/{inc['id']}", json={**body, "roles": {1: "target", 2: "initiator"}},
                   headers=as_staff(COUNSELOR))
    assert r.status_code == 200, r.text
    assert r.json()["version"] == 2
    assert file_of(client, 1)["incidents"][0]["my_role"] == "target"


def test_same_roles_edit_is_unchanged(client):
    body = incident_body(student_ids=[1, 2], roles={1: "initiator", 2: "target"})
    inc = client.post("/incidents", json=body, headers=as_staff(COUNSELOR)).json()
    r = client.put(f"/incidents/{inc['id']}", json=body, headers=as_staff(COUNSELOR))
    assert r.json()["version"] == 1


def test_file_legacy_inferred_role(client):
    post(client, student_ids=[1])
    with db.SessionLocal() as s:
        s.execute(update(models.Participant).values(role=None, inferred_role="witness"))
        s.commit()
    inc = file_of(client, 1)["incidents"][0]
    assert inc["my_role"] is None and inc["inferred_role"] == "witness"


def test_incident_out_students_have_roles(client):
    r = post(client, student_ids=[1, 2], roles={1: "initiator", 2: "witness"})
    assert {s["id"]: s["role"] for s in r.json()["students"]} == {1: "initiator", 2: "witness"}
