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


class CloseIn(BaseModel):
    note: str = Field(min_length=1)


def _receiver(a: Actor = Depends(actor)) -> Actor:
    if not {"alerts.receive", "alerts.red_flag"} & a.permissions:
        raise ApiError(403, "FORBIDDEN", "Missing permission", {"permission": "alerts.receive"})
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
    return [AlertOut.model_validate(x, from_attributes=True) for x in session.scalars(stmt)]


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
