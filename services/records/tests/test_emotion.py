import models
from conftest import COORDINATOR, COUNSELOR, PRINCIPAL, as_staff
from helpers import rows
from test_assessment_write import AGENT, result
from test_review import assessed


def set_dial(client, who=COUNSELOR, student=1, **body):
    return client.post(f"/students/{student}/emotion", json=body, headers=as_staff(who))


def test_set_and_show_dial(client):
    r = set_dial(client, state="fear", intensity=2)
    assert r.status_code == 201
    f = client.get("/students/1/file", headers=as_staff(PRINCIPAL)).json()
    assert f["emotion"]["state"] == "fear" and f["emotion"]["intensity"] == 2
    assert f["emotion"]["set_by_name"] == "נועה ברק"


def test_dial_needs_permission(client):
    assert set_dial(client, who=COORDINATOR, state="anger", intensity=1).status_code == 403


def test_dial_validation(client):
    assert set_dial(client, state="joy", intensity=1).status_code == 422
    assert set_dial(client, state="anger", intensity=4).status_code == 422


def test_suggestion_does_not_change_confirmed_dial(client):
    set_dial(client, state="anger", intensity=3)
    assessed(client, level=2)  # the agent's result suggests "anger" intensity 2 in result(); change it
    a = max(rows(models.Assessment), key=lambda x: x.id)
    client.put(f"/assessments/{a.id}/result", json=result(suggested_emotion={"state": "sadness", "intensity": 1}),
               headers=AGENT)
    f = client.get("/students/1/file", headers=as_staff(PRINCIPAL)).json()
    assert f["emotion"]["state"] == "anger"
    assert f["suggested_emotion"] in ("anger", "sadness")


def test_no_dial_is_null(client):
    f = client.get("/students/2/file", headers=as_staff(PRINCIPAL)).json()
    assert f["emotion"] is None
