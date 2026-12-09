from sqlalchemy import delete, select

import db
import models
import seed
from conftest import ADMIN, COUNSELOR, as_staff, staff_id


def get_roles(client):
    return {r["name"]: r for r in client.get("/roles", headers=as_staff(ADMIN)).json()}


def test_roles_listed_with_permissions_and_counts(client):
    roles = get_roles(client)
    assert "incident.create" in roles["יועצת"]["permissions"] and roles["יועצת"]["staff_count"] == 1


def test_roles_need_roles_manage(client):
    assert client.get("/roles", headers=as_staff(COUNSELOR)).status_code == 403


def test_create_role_and_set_permissions(client):
    r = client.post("/roles", json={"name": "מחנכת"}, headers=as_staff(ADMIN))
    assert r.status_code == 201
    rid = r.json()["id"]
    r = client.put(f"/roles/{rid}/permissions", json={"permissions": ["student.view", "incident.create"]},
                   headers=as_staff(ADMIN))
    assert r.status_code == 200 and sorted(r.json()["permissions"]) == ["incident.create", "student.view"]
    assert client.post("/roles", json={"name": "מחנכת"}, headers=as_staff(ADMIN)).status_code == 409


def test_unknown_permission_422(client):
    rid = get_roles(client)["רכזת"]["id"]
    assert client.put(f"/roles/{rid}/permissions", json={"permissions": ["fly"]},
                      headers=as_staff(ADMIN)).status_code == 422


def test_cannot_remove_last_admin_permission(client):
    rid = get_roles(client)["מנהל מערכת"]["id"]
    r = client.put(f"/roles/{rid}/permissions", json={"permissions": ["student.view"]}, headers=as_staff(ADMIN))
    assert r.status_code == 409 and r.json()["error"]["code"] == "LAST_ADMIN"


def test_cannot_move_last_admin_away(client):
    rid = get_roles(client)["רכזת"]["id"]
    r = client.put(f"/staff/{staff_id(ADMIN)}/role", json={"role_id": rid}, headers=as_staff(ADMIN))
    assert r.status_code == 409 and r.json()["error"]["code"] == "LAST_ADMIN"


def test_assign_staff_to_role(client):
    rid = get_roles(client)["סגנית מנהלת"]["id"]
    r = client.put(f"/staff/{staff_id(COUNSELOR)}/role", json={"role_id": rid}, headers=as_staff(ADMIN))
    assert r.status_code == 200
    staff = {s["email"]: s for s in client.get("/staff", headers=as_staff(ADMIN)).json()}
    assert staff[COUNSELOR]["role_id"] == rid


def test_delete_role(client):
    assert client.delete(f"/roles/{get_roles(client)['רכזת']['id']}", headers=as_staff(ADMIN)).status_code == 409
    rid = client.post("/roles", json={"name": "זמני"}, headers=as_staff(ADMIN)).json()["id"]
    assert client.delete(f"/roles/{rid}", headers=as_staff(ADMIN)).status_code == 204


def test_seed_keeps_admin_removals(client):
    with db.SessionLocal() as s:
        rid = s.scalar(select(models.Role.id).where(models.Role.name == "מנהלת"))
        s.execute(delete(models.RolePermission).where(models.RolePermission.role_id == rid,
                                                      models.RolePermission.permission == "plan.create"))
        s.commit()
        seed.run(s)
        perms = set(s.scalars(select(models.RolePermission.permission).where(models.RolePermission.role_id == rid)))
    assert "plan.create" not in perms
