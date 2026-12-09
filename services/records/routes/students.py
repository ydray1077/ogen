from datetime import datetime

from fastapi import APIRouter, Depends
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

import models
from auth import Actor, actor, require
from db import get_session
from errors import ApiError

router = APIRouter()


class StudentOut(BaseModel):
    id: int
    name: str
    class_name: str
    gender: str
    level: int | None
    level_since: datetime | None = None


class FileIncident(BaseModel):
    id: int
    kind: str
    from_session: bool = False
    version: int
    occurred_at: datetime
    types: list[str]
    description: str
    red_flag: bool
    my_role: str | None


class EmotionIn(BaseModel):
    state: Literal["anger", "fear", "sadness", "shame", "unclear"]
    intensity: int = Field(ge=1, le=3)


class FileOut(BaseModel):
    student: StudentOut
    emotion: dict | None = None
    suggested_emotion: str | None = None
    incidents: list[FileIncident]
    assessments: list[dict]
    alerts: list[dict]


@router.get("/students", response_model=list[StudentOut])
def list_students(q: str | None = None, class_name: str | None = None,
                  _: Actor = Depends(require("student.view")), session: Session = Depends(get_session)):
    stmt = select(models.Student).order_by(models.Student.class_name, models.Student.name)
    if q:
        stmt = stmt.where(models.Student.name.contains(q.strip()))
    if class_name:
        stmt = stmt.where(models.Student.class_name == class_name)
    return [StudentOut.model_validate(s, from_attributes=True) for s in session.scalars(stmt)]


@router.get("/students/{student_id}/file", response_model=FileOut)
def student_file(student_id: int, a: Actor = Depends(require("student.view")),
                 session: Session = Depends(get_session)):
    student = session.get(models.Student, student_id)
    if not student:
        raise ApiError(404, "STUDENT_NOT_FOUND", "Unknown student", {"student_ids": [student_id]})
    I, V, P = models.Incident, models.IncidentVersion, models.Participant
    rows = session.execute(
        select(V, P.inferred_role, I.kind, I.from_session)
        .join(I, (I.id == V.incident_id) & (I.current_version == V.version))
        .join(P, (P.incident_id == V.incident_id) & (P.incident_version == V.version))
        .where(P.student_id == student_id)
        .order_by(V.occurred_at.desc(), V.incident_id.desc())
    ).all()
    A, Rv = models.Assessment, models.Review
    assess = session.execute(
        select(A, Rv).outerjoin(Rv, Rv.assessment_id == A.id)
        .where(A.student_id == student_id, A.status != "superseded")
        .order_by(A.created_at.desc(), A.id.desc()).limit(10)).all()
    E, St = models.EmotionState, models.Staff
    dial = session.execute(select(E, St.name).join(St, St.id == E.set_by).where(E.student_id == student_id)
                           .order_by(E.set_at.desc(), E.id.desc()).limit(1)).first()
    suggested = session.scalar(select(A.suggested_emotion).where(A.student_id == student_id,
                                                                 A.suggested_emotion.is_not(None))
                               .order_by(A.created_at.desc(), A.id.desc()).limit(1))
    session.add(models.AccessLog(staff_id=a.staff_id, service=a.service, student_id=student_id,
                                 action="view_file"))
    session.commit()
    return FileOut(
        student=StudentOut.model_validate(student, from_attributes=True),
        incidents=[FileIncident(id=v.incident_id, kind=kind, from_session=fs, version=v.version, occurred_at=v.occurred_at, types=v.types,
                                description=v.description, red_flag=v.red_flag, my_role=role)
                   for v, role, kind, fs in rows],
        assessments=[{"id": x.id, "incident_id": x.incident_id, "status": x.status, "level": x.level,
                      "escalate": x.escalate, "why": x.why, "suggested_emotion": x.suggested_emotion,
                      "created_at": x.created_at, "final_level": r.final_level if r else None,
                      "review_reason": r.reason if r else None} for x, r in assess],
        alerts=[],
        emotion=({"state": dial[0].state, "intensity": dial[0].intensity, "set_by_name": dial[1],
                  "set_at": dial[0].set_at.isoformat()} if dial else None),
        suggested_emotion=suggested)


@router.get("/staff/names", response_model=list[str])
def staff_names(_: Actor = Depends(actor), session: Session = Depends(get_session)):
    """Names only, so the agent can remove them before text goes to a model."""
    return list(session.scalars(select(models.Staff.name).where(models.Staff.active.is_(True))
                                .order_by(models.Staff.name)))


@router.post("/students/{student_id}/emotion", status_code=201)
def set_emotion(student_id: int, body: EmotionIn, a: Actor = Depends(require("emotion.set")),
                session: Session = Depends(get_session)):
    if not session.get(models.Student, student_id):
        raise ApiError(404, "STUDENT_NOT_FOUND", "Unknown student", {"student_ids": [student_id]})
    e = models.EmotionState(student_id=student_id, state=body.state, intensity=body.intensity, set_by=a.staff_id)
    session.add(e)
    session.commit()
    return {"state": e.state, "intensity": e.intensity, "set_by_name": a.name}
