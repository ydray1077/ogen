from dataclasses import dataclass

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

import alert_area
import models
from config import settings
from db import get_session
from errors import ApiError


@dataclass(frozen=True)
class Actor:
    service: str
    staff_id: int | None
    permissions: frozenset[str]
    name: str | None = None
    role: str | None = None


def unauthenticated(message: str) -> ApiError:
    return ApiError(401, "UNAUTHENTICATED", message)


def service_name(request: Request) -> str:
    name = settings().tokens.get(request.headers.get("X-Service-Token", ""))
    if not name:
        raise unauthenticated("Missing or unknown service token")
    return name


def load_staff(session: Session, staff_id: int) -> tuple[models.Staff, models.Role, frozenset[str]] | None:
    row = session.execute(
        select(models.Staff, models.Role).join(models.Role, models.Staff.role_id == models.Role.id)
        .where(models.Staff.id == staff_id, models.Staff.active.is_(True))
    ).first()
    if not row:
        return None
    perms = set(session.scalars(select(models.RolePermission.permission)
                                .where(models.RolePermission.role_id == row.Role.id)))
    if alert_area.is_member(session, staff_id):
        perms.add(alert_area.MEMBER)
    return row.Staff, row.Role, frozenset(perms)


def actor(request: Request, session: Session = Depends(get_session)) -> Actor:
    service = service_name(request)
    raw = request.headers.get("X-Staff-Id")
    if raw is None:
        perms = settings().service_perms.get(service)
        if perms:  # a service acting on its own (the agent's worker), with a fixed, small set of permissions
            return Actor(service=service, staff_id=None, permissions=perms, name=service, role=None)
        raise unauthenticated("Missing staff id")
    if not (raw.isascii() and raw.isdigit()):
        raise unauthenticated("Invalid staff id")
    found = load_staff(session, int(raw))
    if not found:
        raise unauthenticated("Unknown or inactive staff member")
    staff, role, perms = found
    return Actor(service=service, staff_id=staff.id, permissions=perms, name=staff.name, role=role.name)


def require(permission: str):
    def dep(a: Actor = Depends(actor)) -> Actor:
        if permission not in a.permissions:
            raise ApiError(403, "FORBIDDEN", "Missing permission", {"permission": permission})
        return a
    return dep
