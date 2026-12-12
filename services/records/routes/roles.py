"""Roles, permissions and staff assignment (roles.manage). Never leaves the school without an admin."""
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import models
import permissions
from auth import Actor, require
from db import get_session
from errors import ApiError

router = APIRouter()
ADMIN = "roles.manage"


class RoleIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class PermsIn(BaseModel):
    permissions: list[str]

    @field_validator("permissions")
    @classmethod
    def _known(cls, v):
        unknown = sorted(set(v) - permissions.ALL)
        if unknown:
            raise ValueError(f"unknown permissions: {unknown}")
        if "alerts.red_flag" in v and "assessment.review" not in v:
            # Outside the alerts area red flags are shown in the review queue: without it they would reach no one.
            raise ValueError("alerts.red_flag needs assessment.review")
        return sorted(set(v))


class StaffRoleIn(BaseModel):
    role_id: int


def _serialize(session: Session) -> None:
    """One role/staff change at a time (transaction-scoped advisory lock), so two admins cannot each
    remove the other and leave the school with no admin."""
    session.execute(text("SELECT pg_advisory_xact_lock(4242)"))


def _admins_after(session: Session, role_perms: dict[int, set[str]] | None = None,
                  staff_role: tuple[int, int] | None = None) -> int:
    """Active staff who would hold roles.manage after a proposed change."""
    perms = {rid: set(ps) for rid, ps in _role_perms(session).items()}
    if role_perms:
        perms.update(role_perms)
    n = 0
    for sid, rid in session.execute(select(models.Staff.id, models.Staff.role_id).where(models.Staff.active.is_(True))):
        if staff_role and sid == staff_role[0]:
            rid = staff_role[1]
        n += ADMIN in perms.get(rid, set())
    return n


def _role_perms(session: Session) -> dict[int, set[str]]:
    out: dict[int, set[str]] = {}
    for rid, p in session.execute(select(models.RolePermission.role_id, models.RolePermission.permission)):
        out.setdefault(rid, set()).add(p)
    return out


def _out(session: Session, r: models.Role) -> dict:
    count = session.scalar(select(func.count()).select_from(models.Staff).where(models.Staff.role_id == r.id))
    return {"id": r.id, "name": r.name, "permissions": sorted(_role_perms(session).get(r.id, set())),
            "staff_count": count}


@router.get("/roles")
def list_roles(_: Actor = Depends(require(ADMIN)), session: Session = Depends(get_session)):
    return [_out(session, r) for r in session.scalars(select(models.Role).order_by(models.Role.id))]


@router.post("/roles", status_code=201)
def create_role(body: RoleIn, _: Actor = Depends(require(ADMIN)), session: Session = Depends(get_session)):
    r = models.Role(name=body.name.strip())
    session.add(r)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise ApiError(409, "ROLE_EXISTS", "A role with this name exists")
    return _out(session, r)


@router.put("/roles/{role_id}/permissions")
def set_permissions(role_id: int, body: PermsIn, _: Actor = Depends(require(ADMIN)),
                    session: Session = Depends(get_session)):
    _serialize(session)
    r = session.get(models.Role, role_id)
    if not r:
        raise ApiError(404, "ROLE_NOT_FOUND", "Unknown role")
    if _admins_after(session, role_perms={role_id: set(body.permissions)}) == 0:
        raise ApiError(409, "LAST_ADMIN", "At least one active staff member must keep roles.manage")
    session.execute(delete(models.RolePermission).where(models.RolePermission.role_id == role_id))
    session.add_all(models.RolePermission(role_id=role_id, permission=p) for p in body.permissions)
    session.commit()
    return _out(session, r)


@router.delete("/roles/{role_id}", status_code=204)
def delete_role(role_id: int, _: Actor = Depends(require(ADMIN)), session: Session = Depends(get_session)):
    _serialize(session)
    r = session.get(models.Role, role_id)
    if not r:
        raise ApiError(404, "ROLE_NOT_FOUND", "Unknown role")
    if session.scalar(select(func.count()).select_from(models.Staff).where(models.Staff.role_id == role_id)):
        raise ApiError(409, "ROLE_IN_USE", "Move the staff in this role first")
    session.delete(r)
    session.commit()
    return Response(status_code=204)


@router.get("/staff")
def list_staff(_: Actor = Depends(require(ADMIN)), session: Session = Depends(get_session)):
    return [{"id": s.id, "name": s.name, "email": s.email, "role_id": s.role_id, "active": s.active}
            for s in session.scalars(select(models.Staff).order_by(models.Staff.name))]


@router.put("/staff/{staff_id}/role")
def set_staff_role(staff_id: int, body: StaffRoleIn, _: Actor = Depends(require(ADMIN)),
                   session: Session = Depends(get_session)):
    _serialize(session)
    s = session.get(models.Staff, staff_id)
    if not s:
        raise ApiError(404, "STAFF_NOT_FOUND", "Unknown staff member")
    if not session.get(models.Role, body.role_id):
        raise ApiError(404, "ROLE_NOT_FOUND", "Unknown role")
    if _admins_after(session, staff_role=(staff_id, body.role_id)) == 0:
        raise ApiError(409, "LAST_ADMIN", "At least one active staff member must keep roles.manage")
    s.role_id = body.role_id
    session.commit()
    return {"id": s.id, "role_id": s.role_id}
