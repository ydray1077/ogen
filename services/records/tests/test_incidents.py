from datetime import datetime, timedelta, timezone

import models
from conftest import ADMIN, COORDINATOR, COUNSELOR, PRINCIPAL, VICE, as_staff, staff_id
from helpers import count, incident_body, rows


def create(client, who=COUNSELOR, **kw):
    return client.post("/incidents", json=incident_body(**kw), headers=as_staff(who))


def test_create_incident_lands_on_each_profile(client):
    r = create(client, student_ids=[1, 2])
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["version"] == 1 and body["assessment_status"] == "pending"
    assert {s["id"] for s in body["students"]} == {1, 2}
    for sid in (1, 2):
        f = client.get(f"/students/{sid}/file", headers=as_staff(COUNSELOR)).json()
        assert [i["id"] for i in f["incidents"]] == [body["id"]]
    assert count(models.Assessment, models.Assessment.status == "pending") == 2
    assert count(models.Outbox) == 1


def test_duplicate_student_saved_once(client):
    r = create(client, student_ids=[3, 3])
    assert r.status_code == 201
    assert count(models.Participant) == 1
    assert count(models.Assessment) == 1


def test_future_date_422(client):
    r = create(client, occurred_at=datetime.now(timezone.utc) + timedelta(hours=1))
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION"


def test_blank_description_422(client):
    r = create(client, description="   ")
    assert r.status_code == 422


def test_unknown_type_422(client):
    r = create(client, types=["fight"])
    assert r.status_code == 422


def test_unknown_student_404(client):
    r = create(client, student_ids=[1, 999])
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "STUDENT_NOT_FOUND"
    assert r.json()["error"]["details"]["student_ids"] == [999]
    assert count(models.Incident) == 0


def test_red_flag_alerts_right_staff(client):
    r = create(client, description="אמר בשיחה שהוא רוצה למות")
    assert r.status_code == 201
    assert r.json()["red_flag"] is True
    alerts = rows(models.Alert, models.Alert.kind == "red_flag")
    got = {a.staff_id for a in alerts}
    # מנהלת, סגנית, יועצת hold alerts.red_flag; רכזת and מנהל מערכת do not
    assert got == {staff_id(PRINCIPAL), staff_id(VICE), staff_id(COUNSELOR)}
    assert all("למות" in a.reason for a in alerts)


def test_type_self_harm_flags(client):
    r = create(client, types=["violence", "self_harm_concern"], description="נראה מסוגר מאוד")
    assert r.json()["red_flag"] is True
    assert count(models.Alert, models.Alert.kind == "red_flag") == 3


def test_no_red_flag_no_alert(client):
    create(client)
    assert count(models.Alert) == 0


def test_no_permission_403(client):
    r = create(client, who=ADMIN)
    assert r.status_code == 403
    assert r.json()["error"]["details"]["permission"] == "incident.create"


def test_edit_creates_version_and_supersedes(client):
    inc = create(client, student_ids=[1, 2]).json()
    r = client.put(f"/incidents/{inc['id']}", json=incident_body(student_ids=[1, 2], description="דחף וקילל"),
                   headers=as_staff(COUNSELOR))
    assert r.status_code == 200
    assert r.json()["version"] == 2
    a = models.Assessment
    assert count(a, a.incident_version == 1, a.status == "superseded") == 2
    assert count(a, a.incident_version == 2, a.status == "pending") == 2
    assert count(models.Outbox) == 2


def test_edit_changes_students(client):
    inc = create(client, student_ids=[1, 2]).json()
    client.put(f"/incidents/{inc['id']}", json=incident_body(student_ids=[1, 5]), headers=as_staff(COUNSELOR))
    f2 = client.get("/students/2/file", headers=as_staff(COUNSELOR)).json()
    f5 = client.get("/students/5/file", headers=as_staff(COUNSELOR)).json()
    assert f2["incidents"] == []
    assert [i["id"] for i in f5["incidents"]] == [inc["id"]]


def test_edit_no_change_keeps_version(client):
    body = incident_body(student_ids=[1, 2])
    inc = client.post("/incidents", json=body, headers=as_staff(COUNSELOR)).json()
    r = client.put(f"/incidents/{inc['id']}", json=body, headers=as_staff(COUNSELOR))
    assert r.status_code == 200
    assert r.json()["version"] == 1
    assert count(models.Outbox) == 1


def test_edit_reruns_red_flag_and_marks_alerts(client):
    inc = create(client, description="אמר שהוא רוצה למות").json()
    r = client.put(f"/incidents/{inc['id']}", json=incident_body(description="אמר שהוא רוצה למות, ואז בכה"),
                   headers=as_staff(COUNSELOR))
    assert r.json()["red_flag"] is True
    reasons = [a.reason for a in rows(models.Alert)]
    assert any("(incident edited)" in x for x in reasons)


def test_edit_by_other_without_permission_403(client):
    inc = create(client).json()
    r = client.put(f"/incidents/{inc['id']}", json=incident_body(description="אחר"), headers=as_staff(COORDINATOR))
    assert r.status_code == 403


def test_edit_by_creator_without_edit_permission_ok(client):
    inc = create(client, who=COORDINATOR).json()
    r = client.put(f"/incidents/{inc['id']}", json=incident_body(description="תיקון"), headers=as_staff(COORDINATOR))
    assert r.status_code == 200
    assert r.json()["version"] == 2


def test_edit_unknown_404(client):
    r = client.put("/incidents/999", json=incident_body(), headers=as_staff(COUNSELOR))
    assert r.status_code == 404


def test_several_types_saved_in_order_without_duplicates(client):
    r = create(client, types=["threat", "violence", "threat"])
    assert r.status_code == 201
    assert r.json()["types"] == ["violence", "threat"]
    f = client.get("/students/1/file", headers=as_staff(COUNSELOR)).json()
    assert f["incidents"][0]["types"] == ["violence", "threat"]


def test_no_types_422(client):
    r = create(client, types=[])
    assert r.status_code == 422


def test_edit_changing_only_types_creates_version(client):
    body = incident_body(types=["violence"])
    inc = client.post("/incidents", json=body, headers=as_staff(COUNSELOR)).json()
    r = client.put(f"/incidents/{inc['id']}", json={**body, "types": ["violence", "threat"]},
                   headers=as_staff(COUNSELOR))
    assert r.json()["version"] == 2


def test_edit_same_types_other_order_keeps_version(client):
    body = incident_body(types=["violence", "threat"])
    inc = client.post("/incidents", json=body, headers=as_staff(COUNSELOR)).json()
    r = client.put(f"/incidents/{inc['id']}", json={**body, "types": ["threat", "violence"]},
                   headers=as_staff(COUNSELOR))
    assert r.json()["version"] == 1
