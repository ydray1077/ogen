from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

import models
from conftest import ADMIN, COORDINATOR, COUNSELOR, PRINCIPAL, VICE, as_staff, staff_id
from helpers import count, rows
from main import app

NEW = {"name": "דנה לוי", "class_name": "ז1"}


def add(client, who=COUNSELOR, **kw):
    return client.post("/students", json={**NEW, **kw}, headers=as_staff(who))


@pytest.mark.parametrize("who", [PRINCIPAL, VICE, COUNSELOR, ADMIN])
def test_add_then_listed(client, who):
    r = add(client, who)
    assert r.status_code == 201
    body = r.json()
    assert (body["name"], body["class_name"], body["gender"], body["level"]) == ("דנה לוי", "ז1", "other", None)
    assert body["id"] in {s["id"] for s in client.get("/students?class_name=ז1", headers=as_staff(who)).json()}
    assert client.get(f"/students/{body['id']}/file", headers=as_staff(who)).status_code == 200


def test_coordinator_may_not_add(client):
    before = count(models.Student)
    assert add(client, COORDINATOR).status_code == 403
    assert count(models.Student) == before


def test_who_added_is_logged(client):
    sid = add(client).json()["id"]
    [log] = rows(models.AccessLog)
    assert (log.staff_id, log.student_id, log.action) == (staff_id(COUNSELOR), sid, "add_student")


@pytest.mark.parametrize("typed", ["ז'1", "ז 1", " ז׳ 1 ", "ז1"])
def test_one_class_whatever_way_it_is_typed(client, typed):
    assert add(client, class_name=typed).json()["class_name"] == "ז1"


def test_spaces_are_tidied_and_class_words_kept(client):
    body = add(client, name="  דנה   לוי ", class_name=" חינוך  מיוחד ").json()
    assert (body["name"], body["class_name"]) == ("דנה לוי", "חינוך מיוחד")


def test_same_name_same_class_refused_other_class_allowed(client):
    first = add(client).json()["id"]
    r = add(client, name="דנה  לוי", class_name="ז'1")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "STUDENT_EXISTS" and r.json()["error"]["details"] == {"student_id": first}
    assert add(client, class_name="ז2").status_code == 201


@pytest.mark.parametrize("bad", [{"name": ""}, {"name": "   "}, {"name": "דנה"}, {"name": "א " + "ב" * 120},
                                 {"class_name": " "}, {"class_name": "ז" * 21}])
def test_bad_input_422(client, bad):
    before = count(models.Student)
    assert add(client, **bad).status_code == 422
    assert count(models.Student) == before


def test_two_at_once_create_one(client):
    headers = as_staff(COUNSELOR)
    with ThreadPoolExecutor(4) as ex:
        codes = list(ex.map(lambda _: TestClient(app).post("/students", json=NEW, headers=headers).status_code, range(4)))
    assert sorted(codes) == [201, 409, 409, 409]
