import models
from conftest import COORDINATOR, COUNSELOR, PRINCIPAL, VICE, as_staff, staff_id
from helpers import count, incident_body, rows

AGENT = {"X-Service-Token": "test-agent-token"}


def result(**kw):
    return {"patterns": {"incidents_30": 1}, "dimensions": {"severity": {"score": 2, "quotes": ["דחף"]}},
            "why": [{"dimension": "severity", "text": "דחף ילד בהפסקה"}], "level": 2, "escalate": False,
            "suggested_emotion": {"state": "anger", "intensity": 2}, "inferred_role": "initiator",
            "skill_version": "abc", "model": "m", **kw}


def new_incident(client, students=(1,), **kw):
    client.post("/incidents", json=incident_body(student_ids=list(students), **kw), headers=as_staff(COUNSELOR))
    return rows(models.Assessment)


def test_outbox_lists_assessments(client):
    new_incident(client, students=(1, 2))
    [event] = rows(models.Outbox)
    assert sorted(a["student_id"] for a in event.payload["assessments"]) == [1, 2]
    assert all(isinstance(a["assessment_id"], int) for a in event.payload["assessments"])


def test_agent_reads_file_without_staff(client):
    new_incident(client)
    r = client.get("/students/1/file", headers=AGENT)
    assert r.status_code == 200
    log = rows(models.AccessLog, models.AccessLog.service == "agent")
    assert len(log) == 1 and log[0].staff_id is None


def test_staff_endpoints_still_need_staff_for_agent(client):
    assert client.post("/incidents", json=incident_body(), headers=AGENT).status_code == 401


def test_write_result_moves_to_pending_review(client):
    [a] = new_incident(client)
    r = client.put(f"/assessments/{a.id}/result", json=result(), headers=AGENT)
    assert r.status_code == 200, r.text
    [a2] = rows(models.Assessment)
    assert a2.status == "pending_review" and a2.level == 2 and a2.why[0]["dimension"] == "severity"
    [p] = rows(models.Participant)
    assert p.inferred_role == "initiator"


def test_write_twice_second_ignored(client):
    [a] = new_incident(client)
    client.put(f"/assessments/{a.id}/result", json=result(), headers=AGENT)
    r = client.put(f"/assessments/{a.id}/result", json=result(level=4), headers=AGENT)
    assert r.json() == {"ignored": True, "status": "pending_review"}
    assert rows(models.Assessment)[0].level == 2


def test_write_to_superseded_ignored(client):
    [a] = new_incident(client)
    client.put(f"/incidents/{a.incident_id}", json=incident_body(student_ids=[1], description="עודכן"),
               headers=as_staff(COUNSELOR))
    r = client.put(f"/assessments/{a.id}/result", json=result(), headers=AGENT)
    assert r.json()["ignored"] is True and r.json()["status"] == "superseded"


def test_escalation_alerts_receivers_only(client):
    [a] = new_incident(client)
    client.put(f"/assessments/{a.id}/result", json=result(level=4, escalate=True), headers=AGENT)
    alerts = rows(models.Alert, models.Alert.kind == "escalation")
    # alerts.receive: מנהלת, סגנית, יועצת, רכזת ; not מנהל מערכת
    assert {x.staff_id for x in alerts} == {staff_id(e) for e in (PRINCIPAL, VICE, COUNSELOR, COORDINATOR)}
    assert all(x.assessment_id == a.id and x.student_id == 1 for x in alerts)
    assert alerts[0].reason.startswith("AI · ממתין לבדיקה")


def test_write_needs_assessment_write(client):
    [a] = new_incident(client)
    r = client.put(f"/assessments/{a.id}/result", json=result(), headers=as_staff(PRINCIPAL))
    assert r.status_code == 403


def test_result_validation(client):
    [a] = new_incident(client)
    assert client.put(f"/assessments/{a.id}/result", json=result(level=5), headers=AGENT).status_code == 422
    assert client.put("/assessments/999/result", json=result(), headers=AGENT).status_code == 404
    assert count(models.Alert) == 0
