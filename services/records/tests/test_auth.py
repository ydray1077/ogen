import pytest
from sqlalchemy import delete, select, update

import db
import models
from conftest import COORDINATOR, COUNSELOR, SERVICE, as_staff


def test_login_ok_returns_permissions(client):
    r = client.post("/auth/login", json={"email": COUNSELOR, "password": "demo1234"}, headers=SERVICE)
    assert r.status_code == 200
    body = r.json()
    assert body["role"] == "יועצת"
    assert "incident.create" in body["permissions"]
    assert "roles.manage" not in body["permissions"]


def test_login_bad_password(client):
    r = client.post("/auth/login", json={"email": COUNSELOR, "password": "nope"}, headers=SERVICE)
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "BAD_CREDENTIALS"


def test_login_unknown_email_same_body(client):
    a = client.post("/auth/login", json={"email": "x@y.z", "password": "nope"}, headers=SERVICE)
    b = client.post("/auth/login", json={"email": COUNSELOR, "password": "nope"}, headers=SERVICE)
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_missing_service_token_401(client):
    r = client.post("/auth/login", json={"email": COUNSELOR, "password": "demo1234"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "UNAUTHENTICATED"


def test_me_returns_actor(client):
    r = client.get("/me", headers=as_staff(COORDINATOR))
    assert r.status_code == 200
    assert r.json()["role"] == "רכזת"


def test_inactive_staff_401(client):
    headers = as_staff(COUNSELOR)
    with db.SessionLocal() as s:
        s.execute(update(models.Staff).where(models.Staff.email == COUNSELOR).values(active=False))
        s.commit()
    r = client.get("/me", headers=headers)
    assert r.status_code == 401


@pytest.mark.xfail(reason="GET /students arrives in Task 3", strict=True)
def test_permission_removed_takes_effect_next_request(client):
    headers = as_staff(COORDINATOR)
    assert client.get("/students", headers=headers).status_code == 200
    with db.SessionLocal() as s:
        role_id = s.scalar(select(models.Staff.role_id).where(models.Staff.email == COORDINATOR))
        s.execute(delete(models.RolePermission).where(
            models.RolePermission.role_id == role_id, models.RolePermission.permission == "student.view"))
        s.commit()
    r = client.get("/students", headers=headers)
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "FORBIDDEN"
