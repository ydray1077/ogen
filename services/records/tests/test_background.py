"""The student's personal background: one shared text, safe when two people edit it, read by the agent."""
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

import db
import models
import seed
from conftest import ADMIN, COORDINATOR, COUNSELOR, PRINCIPAL, VICE, as_staff, staff_id
from helpers import count, rows
from main import app

AGENT = {"X-Service-Token": "test-agent-token"}


def put(client, text="ההורים נפרדו בקיץ.", version=0, who=COUNSELOR, sid=1):
    return client.put(f"/students/{sid}/background", json={"text": text, "version": version}, headers=as_staff(who))


def background(client, who=COUNSELOR, sid=1):
    return client.get(f"/students/{sid}/file", headers=as_staff(who)).json()["background"]


def test_none_until_written(client):
    assert background(client) is None


@pytest.mark.parametrize("who", [PRINCIPAL, VICE, COUNSELOR, COORDINATOR])
def test_write_then_in_file(client, who):
    r = put(client, who=who)
    assert r.status_code == 200
    got = background(client)
    assert got == r.json()
    assert (got["text"], got["version"]) == ("ההורים נפרדו בקיץ.", 1)
    with db.SessionLocal() as s:
        assert got["updated_by_name"] == s.get(models.Staff, staff_id(who)).name
    assert got["updated_at"]


def test_admin_reads_but_may_not_write(client):
    put(client)
    assert put(client, "אחר", 1, ADMIN).status_code == 403
    assert background(client, ADMIN)["text"] == "ההורים נפרדו בקיץ."


def test_a_role_that_may_not_open_files_may_not_write(client):
    with db.SessionLocal() as s:
        s.query(models.RolePermission).filter_by(permission="student.view").delete()
        s.commit()
    assert put(client).status_code == 403


def test_edit_replaces_and_counts_up(client):
    put(client)
    r = put(client, "גר עכשיו אצל סבתא.", 1, PRINCIPAL)
    assert (r.json()["text"], r.json()["version"]) == ("גר עכשיו אצל סבתא.", 2)
    assert count(models.StudentBackground) == 1


def test_stale_edit_refused_with_the_saved_text(client):
    put(client)
    r = put(client, "נוסח אחר", 0, PRINCIPAL)
    assert r.status_code == 409
    err = r.json()["error"]
    assert err["code"] == "BACKGROUND_CHANGED"
    assert (err["details"]["text"], err["details"]["version"]) == ("ההורים נפרדו בקיץ.", 1)
    assert err["details"]["updated_by_name"]
    assert background(client)["text"] == "ההורים נפרדו בקיץ."


def test_first_text_saved_twice_at_once(client):
    h = as_staff(COUNSELOR)

    def go(i):
        return TestClient(app).put("/students/1/background", json={"text": f"נוסח {i}", "version": 0}, headers=h).status_code

    with ThreadPoolExecutor(6) as pool:
        codes = sorted(pool.map(go, range(6)))
    assert codes == [200] + [409] * 5


def test_can_be_emptied(client):
    put(client)
    assert put(client, "  \n ", 1).json()["text"] == ""


def test_length_counts_a_line_break_once(client):
    text = "\r\n".join(["א" * 49] * 100)            # 4,999 as typed, 5,098 as the browser sends it
    r = put(client, text)
    assert r.status_code == 200 and "\r" not in r.json()["text"]
    assert put(client, "א" * 5001, 1).status_code == 422


def test_nul_is_dropped(client):
    assert put(client, "רקע\x00 קצר").json()["text"] == "רקע קצר"


def test_unknown_student(client):
    assert put(client, sid=9999).status_code == 404


def test_saving_starts_nothing_and_is_logged(client):
    put(client, "אמר בעבר שהוא רוצה למות")
    assert count(models.Assessment) == count(models.Alert) == count(models.Outbox) == 0
    [log] = rows(models.AccessLog)
    assert (log.staff_id, log.student_id, log.action) == (staff_id(COUNSELOR), 1, "edit_background")


def test_agent_reads_it(client):
    put(client)
    r = client.get("/students/1/file", headers=AGENT)
    assert r.json()["background"]["text"] == "ההורים נפרדו בקיץ."


def test_deploy_gives_the_permission_to_existing_roles(client):
    with db.SessionLocal() as s:
        s.query(models.RolePermission).filter_by(permission="student.background").delete()
        meta = s.get(models.AppMeta, "known_permissions")
        meta.value = [p for p in meta.value if p != "student.background"]
        s.commit()
        seed.run(s)
    assert put(client, who=COORDINATOR).status_code == 200
    assert put(client, "x", 1, ADMIN).status_code == 403
