from datetime import datetime, timedelta, timezone

from sqlalchemy import update

import db
import jobs
import models
from conftest import COORDINATOR, COUNSELOR, PRINCIPAL, as_staff
from helpers import count, incident_body, rows
from test_assessment_write import AGENT, result


def assessed(client, student=1, **res):
    client.post("/incidents", json=incident_body(student_ids=[student]), headers=as_staff(COUNSELOR))
    a = max(rows(models.Assessment, models.Assessment.student_id == student), key=lambda x: x.id)
    client.put(f"/assessments/{a.id}/result", json=result(**res), headers=AGENT)
    return a.id


def review(client, aid, who=COUNSELOR, **body):
    return client.post(f"/assessments/{aid}/review", json=body, headers=as_staff(who))


def test_queue_lists_pending_review(client):
    aid = assessed(client, level=3)
    q = client.get("/review/queue", headers=as_staff(COUNSELOR)).json()
    assert [x["id"] for x in q] == [aid]
    assert q[0]["student_name"] and q[0]["level"] == 3 and q[0]["why"] and q[0]["kind"] == "incident"


def test_queue_needs_permission(client):
    assert client.get("/review/queue", headers=as_staff(COORDINATOR)).status_code == 403


def test_confirm_sets_student_level(client):
    aid = assessed(client, level=3)
    r = review(client, aid, final_level=3, final_escalate=False)
    assert r.status_code == 200 and r.json()["status"] == "confirmed"
    s = rows(models.Student, models.Student.id == 1)[0]
    assert s.level == 3 and s.level_since is not None
    assert len(rows(models.Review)) == 1


def test_change_needs_reason(client):
    aid = assessed(client, level=3)
    assert review(client, aid, final_level=2, final_escalate=False).status_code == 422
    r = review(client, aid, final_level=2, final_escalate=False, reason="השיחה עם ההורים הרגיעה")
    assert r.json()["status"] == "changed"
    assert rows(models.Student, models.Student.id == 1)[0].level == 2


def test_review_only_when_pending_review(client):
    aid = assessed(client, level=3)
    review(client, aid, final_level=3, final_escalate=False)
    assert review(client, aid, final_level=3, final_escalate=False).status_code == 409


def test_newer_review_supersedes_older_pending(client):
    older = assessed(client, level=2)
    newer = assessed(client, level=3)
    review(client, newer, final_level=3, final_escalate=False)
    statuses = {a.id: a.status for a in rows(models.Assessment)}
    assert statuses[older] == "superseded" and statuses[newer] == "confirmed"
    late = client.put(f"/assessments/{older}/result", json=result(), headers=AGENT).json()
    assert late["ignored"] is True


def test_escalation_turned_off_marks_overridden(client):
    aid = assessed(client, level=4, escalate=True)
    review(client, aid, final_level=3, final_escalate=False, reason="אין סכנה מיידית")
    esc = rows(models.Alert, models.Alert.kind == "escalation")
    assert esc and all(x.status == "overridden" and "בוטל" in x.note for x in esc)


def test_escalation_turned_on_creates_alerts(client):
    aid = assessed(client, level=3, escalate=False)
    assert count(models.Alert, models.Alert.kind == "escalation") == 0
    review(client, aid, final_level=4, final_escalate=True, reason="חומרה גבוהה")
    assert count(models.Alert, models.Alert.kind == "escalation") == 2  # the principal and the vice


def test_fail_stuck_and_retry(client):
    client.post("/incidents", json=incident_body(student_ids=[1]), headers=as_staff(COUNSELOR))
    [a] = rows(models.Assessment)
    old = datetime.now(timezone.utc) - timedelta(minutes=11)
    with db.SessionLocal() as s:
        s.execute(update(models.Assessment).values(created_at=old))
        s.commit()
        assert jobs.fail_stuck(s, datetime.now(timezone.utc)) == 1
    q = client.get("/review/queue", headers=as_staff(COUNSELOR)).json()
    assert q[0]["status"] == "failed"
    r = client.post(f"/assessments/{a.id}/retry", headers=as_staff(COUNSELOR))
    assert r.status_code == 200
    assert rows(models.Assessment)[0].status == "pending"
    last = max(rows(models.Outbox), key=lambda o: o.id)
    assert last.payload["assessments"] == [{"assessment_id": a.id, "student_id": 1}]


def test_fail_stuck_ignores_recent(client):
    client.post("/incidents", json=incident_body(student_ids=[1]), headers=as_staff(COUNSELOR))
    with db.SessionLocal() as s:
        assert jobs.fail_stuck(s, datetime.now(timezone.utc)) == 0


def test_retry_only_failed(client):
    aid = assessed(client)
    assert client.post(f"/assessments/{aid}/retry", headers=as_staff(PRINCIPAL)).status_code == 409


def test_file_shows_assessments_without_superseded(client):
    a1 = assessed(client, level=2)
    a2 = assessed(client, level=3)
    review(client, a2, final_level=3, final_escalate=False)
    f = client.get("/students/1/file", headers=as_staff(PRINCIPAL)).json()
    assert [x["id"] for x in f["assessments"]] == [a2]
    x = f["assessments"][0]
    assert x["status"] == "confirmed" and x["level"] == 3 and x["why"] and "final_level" in x


def test_review_supersedes_older_still_pending_and_its_late_write_is_ignored(client):
    client.post("/incidents", json=incident_body(student_ids=[1]), headers=as_staff(COUNSELOR))
    older = rows(models.Assessment)[0].id          # still pending: its worker attempt failed
    newer = assessed(client, level=2)
    review(client, newer, final_level=2, final_escalate=False)
    assert {a.id: a.status for a in rows(models.Assessment)}[older] == "superseded"
    late = client.put(f"/assessments/{older}/result", json=result(level=4, escalate=True), headers=AGENT).json()
    assert late["ignored"] is True
    assert count(models.Alert, models.Alert.kind == "escalation") == 0


def test_superseded_assessment_escalation_alerts_closed(client):
    older = assessed(client, level=4, escalate=True)
    newer = assessed(client, level=2)
    review(client, newer, final_level=2, final_escalate=False)
    esc = rows(models.Alert, models.Alert.assessment_id == older)
    assert esc and all(x.status == "overridden" and "הוחלף" in x.note for x in esc)


def test_no_new_escalation_alerts_while_one_is_open(client):
    assessed(client, level=4, escalate=True)
    first = count(models.Alert, models.Alert.kind == "escalation")
    assessed(client, level=4, escalate=True)
    assert count(models.Alert, models.Alert.kind == "escalation") == first


def test_no_new_escalation_alerts_soon_after_confirmed_escalation(client):
    a = assessed(client, level=4, escalate=True)
    review(client, a, final_level=4, final_escalate=True)
    with db.SessionLocal() as s:
        s.execute(update(models.Alert).values(status="closed"))
        s.commit()
    before = count(models.Alert, models.Alert.kind == "escalation")
    assessed(client, level=4, escalate=True)
    assert count(models.Alert, models.Alert.kind == "escalation") == before
