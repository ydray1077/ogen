from datetime import date, timedelta

import models
from conftest import ADMIN, COORDINATOR, COUNSELOR, PRINCIPAL, as_staff
from helpers import incident_body, rows


def entry(client, students=(1, 2)):
    return client.post("/incidents", json=incident_body(student_ids=list(students)), headers=as_staff(COUNSELOR)).json()["id"]


def add(client, inc, student=1, who=COUNSELOR, **body):
    body = {"text": "שיחה עם התלמיד ועדכון ההורים", **body}
    return client.post(f"/incidents/{inc}/students/{student}/steps", json=body, headers=as_staff(who))


def file_steps(client, student, inc):
    f = client.get(f"/students/{student}/file", headers=as_staff(PRINCIPAL)).json()
    return next(i for i in f["incidents"] if i["id"] == inc)["steps"]


def test_add_step_shows_in_file(client):
    inc = entry(client)
    r = add(client, inc, taken_on="2026-12-01")
    assert r.status_code == 201
    [s] = file_steps(client, 1, inc)
    assert s["text"] == "שיחה עם התלמיד ועדכון ההורים" and s["taken_on"] == "2026-12-01"
    assert s["author_name"] == "נועה ברק" and s["author_id"] and s["updated_at"] is None


def test_steps_ordered_by_date(client):
    inc = entry(client)
    add(client, inc, text="שני", taken_on="2026-12-05")
    add(client, inc, text="ראשון", taken_on="2026-12-01")
    assert [s["text"] for s in file_steps(client, 1, inc)] == ["ראשון", "שני"]


def test_add_step_needs_permission(client):
    assert add(client, entry(client), who=ADMIN).status_code == 403


def test_coordinator_can_add(client):
    assert add(client, entry(client), who=COORDINATOR).status_code == 201


def test_step_for_student_not_on_incident_404(client):
    r = add(client, entry(client), student=5)
    assert r.status_code == 404 and r.json()["error"]["code"] == "STUDENT_NOT_ON_INCIDENT"


def test_step_for_unknown_incident_404(client):
    assert add(client, 99999).status_code == 404


def test_steps_are_per_student(client):
    inc = entry(client)
    add(client, inc, student=1)
    assert len(file_steps(client, 1, inc)) == 1 and file_steps(client, 2, inc) == []


def test_author_can_edit(client):
    sid = add(client, entry(client)).json()["id"]
    r = client.put(f"/steps/{sid}", json={"text": "תוקן", "taken_on": "2026-12-02"}, headers=as_staff(COUNSELOR))
    assert r.status_code == 200 and r.json()["text"] == "תוקן" and r.json()["updated_at"]


def test_other_without_incident_edit_403(client):
    sid = add(client, entry(client)).json()["id"]
    r = client.put(f"/steps/{sid}", json={"text": "x", "taken_on": "2026-12-02"}, headers=as_staff(COORDINATOR))
    assert r.status_code == 403


def test_editor_with_incident_edit_can_edit(client):
    sid = add(client, entry(client)).json()["id"]
    r = client.put(f"/steps/{sid}", json={"text": "x", "taken_on": "2026-12-02"}, headers=as_staff(PRINCIPAL))
    assert r.status_code == 200


def test_edit_unknown_step_404(client):
    assert client.put("/steps/99999", json={"text": "x", "taken_on": "2026-12-02"},
                      headers=as_staff(COUNSELOR)).status_code == 404


def test_text_validation_422(client):
    inc = entry(client)
    assert add(client, inc, text="   ").status_code == 422
    assert add(client, inc, text="א" * 2001).status_code == 422


def test_future_date_422(client):
    r = add(client, entry(client), taken_on=(date.today() + timedelta(days=2)).isoformat())
    assert r.status_code == 422


def test_default_taken_on_is_today(client):
    s = add(client, entry(client)).json()
    assert abs((date.fromisoformat(s["taken_on"]) - date.today()).days) <= 1


def test_write_is_access_logged(client):
    add(client, entry(client))
    assert any(r.action == "add_step" and r.student_id == 1 for r in rows(models.AccessLog))


def test_add_step_needs_student_view_too(client):
    import db
    from sqlalchemy import delete, select
    inc = entry(client)
    with db.SessionLocal() as s:
        rid = s.scalar(select(models.Role.id).where(models.Role.name == "רכזת"))
        s.execute(delete(models.RolePermission).where(models.RolePermission.role_id == rid,
                                                      models.RolePermission.permission == "student.view"))
        s.commit()
    assert add(client, inc, who=COORDINATOR).status_code == 403


def test_service_without_staff_cannot_add_step(client):
    import os
    from conftest import SERVICE
    inc = entry(client)
    os.environ["SERVICE_PERMISSIONS"] = "frontend:steps.record|student.view"
    try:
        from config import settings
        settings.cache_clear() if hasattr(settings, "cache_clear") else None
        r = client.post(f"/incidents/{inc}/students/1/steps", json={"text": "x"}, headers=SERVICE)
    finally:
        os.environ.pop("SERVICE_PERMISSIONS", None)
        settings.cache_clear() if hasattr(settings, "cache_clear") else None
    assert r.status_code == 403
