from datetime import datetime

from fastapi import APIRouter, Depends
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

import models
from auth import Actor, actor, require
from db import get_session
from routes.steps import StepOut, for_file
from errors import ApiError

router = APIRouter()


class StudentOut(BaseModel):
    id: int
    name: str
    class_name: str
    gender: str
    level: int | None
    level_since: datetime | None = None


class FileParticipant(BaseModel):
    student_id: int
    name: str
    role: str | None


class FileIncident(BaseModel):
    id: int
    kind: str
    from_session: bool = False
    steps: list[StepOut] = []
    version: int
    occurred_at: datetime
    types: list[str]
    description: str
    red_flag: bool
    my_role: str | None                  # staff-chosen; null on sessions and on incidents filed before roles
    inferred_role: str | None = None     # legacy model guess, only for risk patterns on old rows
    participants: list[FileParticipant] = []


class FileOut(BaseModel):
    student: StudentOut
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
        select(V, P.role, P.inferred_role, I.kind, I.from_session)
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
    steps = for_file(session, student_id, [v.incident_id for v, *_ in rows])
    people = _participants(session, [(v.incident_id, v.version) for v, *_ in rows])
    session.add(models.AccessLog(staff_id=a.staff_id, service=a.service, student_id=student_id,
                                 action="view_file"))
    session.commit()
    return FileOut(
        student=StudentOut.model_validate(student, from_attributes=True),
        incidents=[FileIncident(id=v.incident_id, kind=kind, from_session=fs, version=v.version, occurred_at=v.occurred_at, types=v.types,
                                description=v.description, red_flag=v.red_flag, my_role=role,
                                inferred_role=guess, participants=people.get(v.incident_id, []),
                                steps=steps.get(v.incident_id, []))
                   for v, role, guess, kind, fs in rows],
        assessments=[{"id": x.id, "incident_id": x.incident_id, "status": x.status, "level": x.level,
                      "escalate": x.escalate, "why": x.why,
                      "created_at": x.created_at, "final_level": r.final_level if r else None,
                      "review_reason": r.reason if r else None} for x, r in assess],
        alerts=[])


def _participants(session: Session, versions: list[tuple[int, int]]) -> dict[int, list[FileParticipant]]:
    """Everyone on each listed incident version, by student id, so the reader knows who did what."""
    if not versions:
        return {}
    P, S = models.Participant, models.Student
    out: dict[int, list[FileParticipant]] = {}
    for p, name in session.execute(
            select(P, S.name).join(S, S.id == P.student_id)
            .where(tuple_(P.incident_id, P.incident_version).in_(versions))
            .order_by(P.incident_id, P.student_id)):
        out.setdefault(p.incident_id, []).append(FileParticipant(student_id=p.student_id, name=name, role=p.role))
    return out


@router.get("/staff/names", response_model=list[str])
def staff_names(_: Actor = Depends(actor), session: Session = Depends(get_session)):
    """Names only, so the agent can remove them before text goes to a model."""
    return list(session.scalars(select(models.Staff.name).where(models.Staff.active.is_(True))
                                .order_by(models.Staff.name)))

