from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

import models
from auth import Actor, actor, require
from db import get_session
from errors import ApiError

router = APIRouter()


class AlertStudent(BaseModel):
    id: int
    name: str
    class_name: str


class AlertOut(BaseModel):
    id: int
    kind: str
    student_id: int | None
    incident_id: int | None
    reason: str
    status: str
    note: str | None
    created_at: datetime
    read_at: datetime | None
    level: int | None = None      # escalations: the level they were raised at
    # The students the alert is about, so the card can open their files: the alert's student, or for an alert on
    # a record (red flags) everyone in that version of the record.
    students: list[AlertStudent] = []


class CloseIn(BaseModel):
    note: str = Field(min_length=1)


def _receiver(a: Actor = Depends(actor)) -> Actor:
    if not {"alerts.member", "alerts.red_flag"} & a.permissions:
        raise ApiError(403, "FORBIDDEN", "Missing permission", {"permission": "alerts.member"})
    return a


def _own(session: Session, alert_id: int, a: Actor) -> models.Alert:
    alert = session.get(models.Alert, alert_id)
    if not alert:
        raise ApiError(404, "ALERT_NOT_FOUND", "Unknown alert")
    if alert.staff_id != a.staff_id:
        raise ApiError(403, "FORBIDDEN", "Not your alert")
    return alert


@router.get("/alerts", response_model=list[AlertOut])
def my_alerts(status: Literal["open", "overridden", "closed"] | None = None, a: Actor = Depends(_receiver),
              session: Session = Depends(get_session)):
    stmt = select(models.Alert).where(models.Alert.staff_id == a.staff_id) \
        .order_by(models.Alert.created_at.desc(), models.Alert.id.desc())
    if status:
        stmt = stmt.where(models.Alert.status == status)
    alerts = list(session.scalars(stmt))
    return [AlertOut.model_validate(x, from_attributes=True).model_copy(update={"students": s})
            for x, s in zip(alerts, _students(session, alerts))]


def _students(session: Session, alerts: list[models.Alert]) -> list[list[AlertStudent]]:
    S, P = models.Student, models.Participant
    on_record = {(x.incident_id, x.incident_version) for x in alerts if x.student_id is None and x.incident_id}
    by_record: dict[tuple[int, int], list[models.Student]] = {}
    if on_record:
        ids = {i for i, _ in on_record}
        for p, st in session.execute(select(P, S).join(S, S.id == P.student_id)
                                     .where(P.incident_id.in_(ids)).order_by(S.name)):
            by_record.setdefault((p.incident_id, p.incident_version), []).append(st)
    own = {x.student_id for x in alerts if x.student_id}
    by_id = {st.id: st for st in session.scalars(select(S).where(S.id.in_(own)))} if own else {}

    def out(sts) -> list[AlertStudent]:
        return [AlertStudent(id=st.id, name=st.name, class_name=st.class_name) for st in sts]

    return [out([by_id[x.student_id]] if x.student_id else by_record.get((x.incident_id, x.incident_version), []))
            for x in alerts]


@router.post("/alerts/{alert_id}/read", response_model=AlertOut)
def mark_read(alert_id: int, a: Actor = Depends(_receiver), session: Session = Depends(get_session)):
    alert = _own(session, alert_id, a)
    alert.read_at = alert.read_at or datetime.now(timezone.utc)
    session.commit()
    return AlertOut.model_validate(alert, from_attributes=True)


@router.post("/alerts/{alert_id}/close", response_model=AlertOut)
def close_red_flag(alert_id: int, body: CloseIn, a: Actor = Depends(require("assessment.review")),
                   session: Session = Depends(get_session)):
    alert = session.get(models.Alert, alert_id)
    if not alert:
        raise ApiError(404, "ALERT_NOT_FOUND", "Unknown alert")
    if alert.kind != "red_flag":
        raise ApiError(409, "NOT_A_RED_FLAG", "Only red-flag alerts are closed this way")
    note = f"{body.note.strip()} — {a.name}"
    session.execute(update(models.Alert).where(models.Alert.kind == "red_flag",
                                               models.Alert.incident_id == alert.incident_id,
                                               models.Alert.incident_version == alert.incident_version,
                                               models.Alert.status == "open")
                    .values(status="closed", note=note))
    session.commit()
    session.refresh(alert)
    return AlertOut.model_validate(alert, from_attributes=True)
