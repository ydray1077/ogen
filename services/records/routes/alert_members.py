"""Who sees the alerts area, managed by its owner (alerts.manage). An added member gets a copy of the area's open
escalations and red flags; a removed member's open escalations and rule alerts close, and their red flags too unless they hold alerts.red_flag."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

import alert_area
import models
from auth import Actor, require
from db import get_session
from errors import ApiError

router = APIRouter()
REMOVED = "הוסר מאזור ההתראות"


class Member(BaseModel):
    id: int
    name: str
    role: str
    added_by: str | None = None


class MembersOut(BaseModel):
    owners: list[Member]
    members: list[Member]
    staff: list[Member]       # active staff not yet in the area, to add from


class AddIn(BaseModel):
    staff_id: int


def _state(session: Session) -> MembersOut:
    S, R, M = models.Staff, models.Role, models.AlertMember
    staff = {s.id: (s, r) for s, r in session.execute(
        select(S, R).join(R, R.id == S.role_id).where(S.active.is_(True)).order_by(S.name))}
    names = dict(session.execute(select(S.id, S.name)).all())
    added = {m.staff_id: m for m in session.scalars(select(M))}
    owners = set(alert_area.owners(session))

    def out(i: int) -> Member:
        s, r = staff[i]
        by = added[i].added_by if i in added else None
        return Member(id=s.id, name=s.name, role=r.name, added_by=names.get(by) if by else None)

    return MembersOut(owners=[out(i) for i in staff if i in owners],
                      members=[out(i) for i in staff if i in added and i not in owners],
                      staff=[out(i) for i in staff if i not in added and i not in owners])


@router.get("/alerts/members", response_model=MembersOut)
def get_members(_: Actor = Depends(require("alerts.manage")), session: Session = Depends(get_session)):
    return _state(session)


@router.post("/alerts/members", response_model=MembersOut)
def add_member(body: AddIn, a: Actor = Depends(require("alerts.manage")), session: Session = Depends(get_session)):
    st = session.get(models.Staff, body.staff_id)
    if not st or not st.active:
        raise ApiError(404, "STAFF_NOT_FOUND", "Unknown or inactive staff member")
    if body.staff_id in alert_area.owners(session):
        raise ApiError(409, "ALREADY_OWNER", "The owner of the area is always in it")
    inserted = session.execute(
        pg_insert(models.AlertMember).values(staff_id=body.staff_id, added_by=a.staff_id)
        .on_conflict_do_nothing(index_elements=["staff_id"]).returning(models.AlertMember.staff_id)).first()
    if inserted:      # a double submit adds once and copies once
        _copy_open(session, a.staff_id, body.staff_id)
    session.commit()
    return _state(session)


def _copy_open(session: Session, owner_id: int, staff_id: int) -> None:
    """The owner's open escalations and red flags, one copy each, unless the new member already has one."""
    A = models.Alert
    have = {(x.kind, x.incident_id, x.assessment_id) for x in session.scalars(
        select(A).where(A.staff_id == staff_id, A.status == "open"))}
    for x in session.scalars(select(A).where(A.staff_id == owner_id, A.status == "open",
                                             A.kind.in_(["escalation", "red_flag"])).order_by(A.id)):
        key = (x.kind, x.incident_id, x.assessment_id)
        if key in have:
            continue
        have.add(key)
        session.add(A(staff_id=staff_id, student_id=x.student_id, incident_id=x.incident_id,
                      incident_version=x.incident_version, kind=x.kind, assessment_id=x.assessment_id,
                      level=x.level, reason=x.reason, created_at=x.created_at))


@router.delete("/alerts/members/{staff_id}", response_model=MembersOut)
def remove_member(staff_id: int, _: Actor = Depends(require("alerts.manage")), session: Session = Depends(get_session)):
    if staff_id in alert_area.owners(session):
        raise ApiError(409, "IS_OWNER", "The owner of the area cannot be removed from it")
    m = session.get(models.AlertMember, staff_id, with_for_update=True)
    if m:
        session.delete(m)
        A = models.Alert
        # Red flags stay only for someone who still gets them in the review queue; otherwise no one could see them.
        kinds = ["escalation", "rule"] + ([] if staff_id in alert_area.red_flag_recipients(session) else ["red_flag"])
        session.execute(update(A).where(A.staff_id == staff_id, A.status == "open", A.kind.in_(kinds))
                        .values(status="overridden", note=REMOVED))
    session.commit()
    return _state(session)
