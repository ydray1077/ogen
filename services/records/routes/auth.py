import bcrypt
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

import models
from auth import Actor, actor, load_staff, service_name
from db import get_session
from errors import ApiError

router = APIRouter()


class LoginIn(BaseModel):
    email: str
    password: str


class MeOut(BaseModel):
    staff_id: int
    name: str
    role: str
    permissions: list[str]


# A real hash, so unknown emails take as long as wrong passwords.
_DUMMY_HASH = bcrypt.hashpw(b"dummy-password", bcrypt.gensalt()).decode()


@router.post("/auth/login", response_model=MeOut)
def login(body: LoginIn, session: Session = Depends(get_session), _svc: str = Depends(service_name)):
    staff = session.scalar(select(models.Staff).where(models.Staff.email == body.email.strip().lower(),
                                                      models.Staff.active.is_(True)))
    ok = bcrypt.checkpw(body.password.encode(), (staff.password_hash if staff else _DUMMY_HASH).encode())
    if not staff or not ok:
        raise ApiError(401, "BAD_CREDENTIALS", "Wrong email or password")
    _, role, perms = load_staff(session, staff.id)
    return MeOut(staff_id=staff.id, name=staff.name, role=role.name, permissions=sorted(perms))


@router.get("/me", response_model=MeOut)
def me(a: Actor = Depends(actor)):
    return MeOut(staff_id=a.staff_id, name=a.name, role=a.role, permissions=sorted(a.permissions))
