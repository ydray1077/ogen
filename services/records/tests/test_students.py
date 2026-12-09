import models
from conftest import ADMIN, COUNSELOR, as_staff, staff_id
from helpers import count, rows


def test_list_students_filter_by_class(client):
    r = client.get("/students?class_name=ז1", headers=as_staff(COUNSELOR))
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 6 and all(s["class_name"] == "ז1" for s in data)
    assert all(s["level"] is None for s in data)


def test_search_students_by_name(client):
    data = client.get("/students?q=איתי", headers=as_staff(COUNSELOR)).json()
    assert data and all("איתי" in s["name"] for s in data)


def test_view_file_writes_access_log(client):
    r = client.get("/students/4/file", headers=as_staff(COUNSELOR))
    assert r.status_code == 200
    logs = rows(models.AccessLog)
    assert len(logs) == 1
    assert logs[0].staff_id == staff_id(COUNSELOR) and logs[0].student_id == 4
    assert logs[0].action == "view_file" and logs[0].service == "frontend"


def test_view_unknown_student_404(client):
    r = client.get("/students/999/file", headers=as_staff(COUNSELOR))
    assert r.status_code == 404
    assert count(models.AccessLog) == 0


def test_admin_can_view_students(client):
    assert client.get("/students", headers=as_staff(ADMIN)).status_code == 200
