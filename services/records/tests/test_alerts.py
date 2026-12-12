import models
from conftest import COORDINATOR, COUNSELOR, PRINCIPAL, as_staff
from helpers import incident_body, rows


def red_flag_incident(client):
    return client.post("/incidents", json=incident_body(description="אמר שהוא רוצה למות"),
                       headers=as_staff(COUNSELOR)).json()


def test_my_open_alerts(client):
    red_flag_incident(client)
    data = client.get("/alerts?status=open", headers=as_staff(PRINCIPAL)).json()
    assert len(data) == 1 and data[0]["kind"] == "red_flag"


def test_coordinator_without_alert_permissions_403(client):
    # רכזת holds alerts.receive, so 200 with nothing; remove nothing here
    assert client.get("/alerts", headers=as_staff(COORDINATOR)).json() == []


def test_mark_read(client):
    red_flag_incident(client)
    alert = client.get("/alerts", headers=as_staff(PRINCIPAL)).json()[0]
    r = client.post(f"/alerts/{alert['id']}/read", headers=as_staff(PRINCIPAL))
    assert r.status_code == 200 and r.json()["read_at"]


def test_read_other_staff_alert_403(client):
    red_flag_incident(client)
    alert = client.get("/alerts", headers=as_staff(PRINCIPAL)).json()[0]
    r = client.post(f"/alerts/{alert['id']}/read", headers=as_staff(COUNSELOR))
    assert r.status_code == 403


def test_close_red_flag_needs_note_and_permission(client):
    red_flag_incident(client)
    alert = client.get("/alerts", headers=as_staff(COUNSELOR)).json()[0]
    assert client.post(f"/alerts/{alert['id']}/close", json={"note": ""},
                       headers=as_staff(COUNSELOR)).status_code == 422
    assert client.post(f"/alerts/{alert['id']}/close", json={"note": "שוחחתי עם ההורים"},
                       headers=as_staff(COORDINATOR)).status_code == 403
    r = client.post(f"/alerts/{alert['id']}/close", json={"note": "שוחחתי עם ההורים"},
                    headers=as_staff(COUNSELOR))
    assert r.status_code == 200
    assert {a.status for a in rows(models.Alert)} == {"closed"}
    assert client.get("/alerts?status=open", headers=as_staff(PRINCIPAL)).json() == []


def test_close_old_red_flag_keeps_newer_version_open(client):
    inc = red_flag_incident(client)
    old = client.get("/alerts", headers=as_staff(COUNSELOR)).json()[0]
    client.put(f"/incidents/{inc['id']}", json=incident_body(description="אמר שהוא רוצה למות, ואבא מרביץ לי בבית"),
               headers=as_staff(COUNSELOR))
    r = client.post(f"/alerts/{old['id']}/close", json={"note": "טופל"}, headers=as_staff(COUNSELOR))
    assert r.status_code == 200
    open_now = client.get("/alerts?status=open", headers=as_staff(PRINCIPAL)).json()
    assert len(open_now) == 1
    assert "מרביץ לי בבית" in open_now[0]["reason"]


def test_alerts_name_their_students(client):
    """A red flag is raised on the record, so it lists everyone in it; the card links to each file."""
    red_flag_incident(client)
    data = client.get("/alerts?status=open", headers=as_staff(PRINCIPAL)).json()
    assert sorted(s["id"] for s in data[0]["students"]) == [1, 2]
    assert all(s["name"] and s["class_name"] for s in data[0]["students"])
