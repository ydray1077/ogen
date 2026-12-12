"""The alerts area belongs to the principal (alerts.manage). The seed adds the vice; red flags also reach the
counselor (alerts.red_flag), escalations and rule alerts only the area's members."""
from conftest import ADMIN, COORDINATOR, COUNSELOR, PRINCIPAL, VICE, as_staff, staff_id
from helpers import incident_body, rows
from sqlalchemy import update
from test_assessment_write import AGENT, new_incident, result

import db
import models
import seed


def ids(*emails):
    return {staff_id(e) for e in emails}


def me(client, email):
    return client.get("/me", headers=as_staff(email)).json()["permissions"]


def test_principal_owns_the_area_and_the_vice_is_in_it(client):
    assert "alerts.manage" in me(client, PRINCIPAL) and "alerts.member" in me(client, PRINCIPAL)
    assert "alerts.member" in me(client, VICE) and "alerts.manage" not in me(client, VICE)
    for e in (COUNSELOR, COORDINATOR, ADMIN):
        assert "alerts.member" not in me(client, e) and "alerts.manage" not in me(client, e)
    assert "alerts.red_flag" in me(client, COUNSELOR) and "alerts.red_flag" not in me(client, VICE)


def test_escalation_goes_to_members_only_with_its_level(client):
    [a] = new_incident(client)
    client.put(f"/assessments/{a.id}/result", json=result(level=4, escalate=True), headers=AGENT)
    alerts = rows(models.Alert, models.Alert.kind == "escalation")
    assert {x.staff_id for x in alerts} == ids(PRINCIPAL, VICE)
    assert all(x.level == 4 for x in alerts)


def test_red_flag_goes_to_members_and_the_counselor(client):
    client.post("/incidents", json=incident_body(description="אמר שהוא רוצה למות"), headers=as_staff(COUNSELOR))
    assert {x.staff_id for x in rows(models.Alert, models.Alert.kind == "red_flag")} == ids(PRINCIPAL, VICE, COUNSELOR)


def test_counselor_reads_her_red_flags_but_has_no_rules(client):
    assert client.get("/alerts", headers=as_staff(COUNSELOR)).status_code == 200
    assert client.get("/alert-rules", headers=as_staff(COUNSELOR)).status_code == 403
    assert client.get("/alerts", headers=as_staff(COORDINATOR)).status_code == 403
    assert client.get("/alert-rules", headers=as_staff(VICE)).status_code == 200


def test_no_owner_falls_back_to_reviewers(client):
    with db.SessionLocal() as s:
        s.execute(update(models.Staff).where(models.Staff.id == staff_id(PRINCIPAL)).values(active=False))
        s.commit()
    [a] = new_incident(client)
    client.put(f"/assessments/{a.id}/result", json=result(level=4, escalate=True), headers=AGENT)
    assert staff_id(COUNSELOR) in {x.staff_id for x in rows(models.Alert, models.Alert.kind == "escalation")}


def test_reviewer_escalation_carries_the_reviewers_level(client):
    [a] = new_incident(client)
    client.put(f"/assessments/{a.id}/result", json=result(level=2), headers=AGENT)
    client.post(f"/assessments/{a.id}/review", json={"final_level": 3, "final_escalate": True, "reason": "דפוס"},
                headers=as_staff(COUNSELOR))
    assert {x.level for x in rows(models.Alert, models.Alert.kind == "escalation")} == {3}


# ---------- members API ----------

def members(client, email=PRINCIPAL):
    return client.get("/alerts/members", headers=as_staff(email))


def test_members_api_lists_owner_members_and_the_rest(client):
    body = members(client).json()
    assert [m["id"] for m in body["owners"]] == [staff_id(PRINCIPAL)]
    assert [m["id"] for m in body["members"]] == [staff_id(VICE)]
    assert body["members"][0]["added_by"] == "רונית לוי"
    assert {m["id"] for m in body["staff"]} == ids(COUNSELOR, COORDINATOR, ADMIN)


def test_members_api_needs_manage(client):
    assert members(client, VICE).status_code == 403
    assert client.post("/alerts/members", json={"staff_id": staff_id(COUNSELOR)},
                       headers=as_staff(COUNSELOR)).status_code == 403


def test_added_member_gets_the_open_alerts_once(client):
    [a] = new_incident(client)
    client.put(f"/assessments/{a.id}/result", json=result(level=4, escalate=True), headers=AGENT)
    client.post("/incidents", json=incident_body(description="אמר שהוא רוצה למות"), headers=as_staff(COUNSELOR))
    for _ in range(2):
        r = client.post("/alerts/members", json={"staff_id": staff_id(COORDINATOR)}, headers=as_staff(PRINCIPAL))
        assert r.status_code == 200
    got = rows(models.Alert, models.Alert.staff_id == staff_id(COORDINATOR))
    assert sorted(x.kind for x in got) == ["escalation", "red_flag"]
    assert "alerts.member" in me(client, COORDINATOR)


def test_adding_the_counselor_does_not_copy_her_red_flag_again(client):
    client.post("/incidents", json=incident_body(description="אמר שהוא רוצה למות"), headers=as_staff(COUNSELOR))
    client.post("/alerts/members", json={"staff_id": staff_id(COUNSELOR)}, headers=as_staff(PRINCIPAL))
    assert len(rows(models.Alert, models.Alert.staff_id == staff_id(COUNSELOR))) == 1


def test_removing_closes_escalations_and_red_flags_she_could_no_longer_see(client):
    [a] = new_incident(client)
    client.put(f"/assessments/{a.id}/result", json=result(level=4, escalate=True), headers=AGENT)
    client.post("/incidents", json=incident_body(description="אמר שהוא רוצה למות"), headers=as_staff(COUNSELOR))
    r = client.delete(f"/alerts/members/{staff_id(VICE)}", headers=as_staff(PRINCIPAL))
    assert r.status_code == 200 and r.json()["members"] == []
    got = {x.kind: x for x in rows(models.Alert, models.Alert.staff_id == staff_id(VICE))}
    assert got["escalation"].status == "overridden" and got["escalation"].note == "הוסר מאזור ההתראות"
    assert got["red_flag"].status == "overridden"      # the vice has no review queue to see it in
    assert "alerts.member" not in me(client, VICE)


def test_removed_counselor_keeps_her_red_flags(client):
    client.post("/alerts/members", json={"staff_id": staff_id(COUNSELOR)}, headers=as_staff(PRINCIPAL))
    client.post("/incidents", json=incident_body(description="אמר שהוא רוצה למות"), headers=as_staff(COUNSELOR))
    client.delete(f"/alerts/members/{staff_id(COUNSELOR)}", headers=as_staff(PRINCIPAL))
    [flag] = rows(models.Alert, models.Alert.staff_id == staff_id(COUNSELOR), models.Alert.kind == "red_flag")
    assert flag.status == "open"


def test_red_flags_need_a_review_queue_in_the_roles_editor(client):
    roles = client.get("/roles", headers=as_staff(ADMIN)).json()
    vice = next(r for r in roles if r["name"] == "סגנית מנהלת")
    r = client.put(f"/roles/{vice['id']}/permissions", json={"permissions": vice["permissions"] + ["alerts.red_flag"]},
                   headers=as_staff(ADMIN))
    assert r.status_code == 422


def test_owner_cannot_be_removed_or_added(client):
    pid = staff_id(PRINCIPAL)
    assert client.delete(f"/alerts/members/{pid}", headers=as_staff(PRINCIPAL)).status_code == 409
    assert client.post("/alerts/members", json={"staff_id": pid}, headers=as_staff(PRINCIPAL)).status_code == 409
    assert client.post("/alerts/members", json={"staff_id": 9999}, headers=as_staff(PRINCIPAL)).status_code == 404


# ---------- the one-time move ----------

def test_the_move_runs_once_and_closes_escalations_outside_the_area(client):
    with db.SessionLocal() as s:
        s.add(models.Alert(staff_id=staff_id(COUNSELOR), kind="escalation", reason="ישן"))
        s.add(models.Alert(staff_id=staff_id(PRINCIPAL), kind="escalation", reason="ישן"))
        s.delete(s.get(models.AppMeta, "alerts_area"))
        s.commit()
    with db.SessionLocal() as s:
        seed.run(s)
        seed.run(s)
    got = {x.staff_id: x for x in rows(models.Alert, models.Alert.kind == "escalation")}
    assert got[staff_id(COUNSELOR)].status == "overridden" and got[staff_id(COUNSELOR)].note == seed.MOVED
    assert got[staff_id(PRINCIPAL)].status == "open"
    assert len(rows(models.AlertMember)) == 1
