"""Treatment steps: what staff did about an entry, per student. The plan agent reads them."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

import models
from auth import Actor, actor, require
from db import get_session
from errors import ApiError

router = APIRouter()
_TZ = ZoneInfo("Asia/Jerusalem")


def _today() -> date:
    return datetime.now(_TZ).date()


class StepIn(BaseModel):
    text: str = Field(max_length=2000)
    taken_on: date = Field(default_factory=_today)

    @field_validator("text")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("text is empty")
        return v.strip()


class StepOut(BaseModel):
    id: int
    text: str
    taken_on: date
    author_id: int
    author_name: str
    updated_at: datetime | None = None


def out(step: models.TreatmentStep, author_name: str) -> StepOut:
    return StepOut(id=step.id, text=step.text, taken_on=step.taken_on, author_id=step.created_by,
                   author_name=author_name, updated_at=step.updated_at)


def _check_date(d: date) -> None:
    if d > _today():
        raise ApiError(422, "FUTURE_DATE", "A step cannot be dated in the future")


@router.post("/incidents/{incident_id}/students/{student_id}/steps", status_code=201, response_model=StepOut)
def add_step(incident_id: int, student_id: int, body: StepIn, a: Actor = Depends(require("steps.record")),
             session: Session = Depends(get_session)):
    if a.staff_id is None:
        raise ApiError(403, "FORBIDDEN", "Steps are written by staff")
    if "student.view" not in a.permissions:
        raise ApiError(403, "FORBIDDEN", "Missing permission", {"permission": "student.view"})
    incident = session.get(models.Incident, incident_id)
    if not incident:
        raise ApiError(404, "INCIDENT_NOT_FOUND", "Unknown incident")
    on_it = session.get(models.Participant, (incident.id, incident.current_version, student_id))
    if not on_it:
        raise ApiError(404, "STUDENT_NOT_ON_INCIDENT", "The student is not on this entry",
                       {"student_ids": [student_id]})
    _check_date(body.taken_on)
    step = models.TreatmentStep(incident_id=incident_id, student_id=student_id, text=body.text,
                                taken_on=body.taken_on, created_by=a.staff_id)
    session.add(step)
    session.add(models.AccessLog(staff_id=a.staff_id, service=a.service, student_id=student_id, action="add_step"))
    session.commit()
    return out(step, a.name)


@router.put("/steps/{step_id}", response_model=StepOut)
def edit_step(step_id: int, body: StepIn, a: Actor = Depends(actor), session: Session = Depends(get_session)):
    step = session.get(models.TreatmentStep, step_id, with_for_update=True)
    if not step:
        raise ApiError(404, "STEP_NOT_FOUND", "Unknown step")
    if step.created_by != a.staff_id and "incident.edit" not in a.permissions:
        raise ApiError(403, "FORBIDDEN", "Missing permission", {"permission": "incident.edit"})
    _check_date(body.taken_on)
    step.text, step.taken_on = body.text, body.taken_on
    step.updated_by, step.updated_at = a.staff_id, datetime.now(timezone.utc)
    session.add(models.AccessLog(staff_id=a.staff_id, service=a.service, student_id=step.student_id,
                                 action="edit_step"))
    session.commit()
    author = session.get(models.Staff, step.created_by)
    return out(step, author.name if author else "")


def for_file(session: Session, student_id: int, incident_ids: list[int]) -> dict[int, list[StepOut]]:
    """Steps for one student on the given entries, by entry, oldest first."""
    S, St = models.TreatmentStep, models.Staff
    found: dict[int, list[StepOut]] = {}
    if not incident_ids:
        return found
    for step, name in session.execute(
            select(S, St.name).join(St, St.id == S.created_by)
            .where(S.student_id == student_id, S.incident_id.in_(incident_ids))
            .order_by(S.taken_on, S.id)):
        found.setdefault(step.incident_id, []).append(out(step, name))
    return found
