import re
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends

from pydantic import BaseModel, BeforeValidator, Field, field_validator
from sqlalchemy import func, select, tuple_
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


class StudentIn(BaseModel):
    name: str = Field(max_length=120)
    class_name: str = Field(max_length=20)

    @field_validator("name")
    @classmethod
    def _full_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v.split()) < 2:
            raise ValueError("a full name has a first name and a surname")
        return v

    @field_validator("class_name")
    @classmethod
    def _class(cls, v: str) -> str:
        # "ז'1" and "ז 1" are the class "ז1": typed differently, they would show as separate classes.
        v = re.sub(r"[\s'׳’]+(?=\d)", "", " ".join(v.split()))
        if not v:
            raise ValueError("a class is required")
        return v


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


def _clean(v):
    # Browsers send line breaks as CRLF: counted as typed, one character each. PostgreSQL text cannot hold NUL.
    return v.replace("\r\n", "\n").replace("\x00", "").strip() if isinstance(v, str) else v


class BackgroundIn(BaseModel):
    text: Annotated[str, BeforeValidator(_clean), Field(max_length=5000)]
    version: int = Field(ge=0)           # the version the writer was looking at; 0 when there was none


class BackgroundOut(BaseModel):
    text: str
    version: int
    updated_at: datetime
    updated_by_name: str


class FileOut(BaseModel):
    student: StudentOut
    background: BackgroundOut | None = None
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


ADD_LOCK = 7301  # advisory lock: one student is added at a time, so the duplicate check cannot be raced


@router.post("/students", response_model=StudentOut, status_code=201)
def add_student(body: StudentIn, a: Actor = Depends(require("students.manage")),
                session: Session = Depends(get_session)):
    S = models.Student
    session.execute(select(func.pg_advisory_xact_lock(ADD_LOCK)))
    same = session.scalar(select(S.id).where(S.name == body.name, S.class_name == body.class_name).limit(1))
    if same:
        raise ApiError(409, "STUDENT_EXISTS", "This student is already in this class", {"student_id": same})
    student = S(name=body.name, class_name=body.class_name, gender="other")
    session.add(student)
    session.flush()
    session.add(models.AccessLog(staff_id=a.staff_id, service=a.service, student_id=student.id, action="add_student"))
    session.commit()
    return StudentOut.model_validate(student, from_attributes=True)


def _background(session: Session, student_id: int) -> BackgroundOut | None:
    b = session.get(models.StudentBackground, student_id)
    if not b:
        return None
    return BackgroundOut(text=b.text, version=b.version, updated_at=b.updated_at,
                         updated_by_name=session.get(models.Staff, b.updated_by).name)


@router.put("/students/{student_id}/background", response_model=BackgroundOut)
def save_background(student_id: int, body: BackgroundIn, a: Actor = Depends(require("student.background")),
                    session: Session = Depends(get_session)):
    """Saving starts no assessment and raises no alert: the next assessment or plan reads the text."""
    if a.staff_id is None:
        raise ApiError(403, "FORBIDDEN", "The background is written by staff")
    if "student.view" not in a.permissions:
        raise ApiError(403, "FORBIDDEN", "Missing permission", {"permission": "student.view"})
    # The student row is the lock, so two first texts cannot both be saved.
    if not session.get(models.Student, student_id, with_for_update=True):
        raise ApiError(404, "STUDENT_NOT_FOUND", "Unknown student", {"student_ids": [student_id]})
    saved = _background(session, student_id)
    if body.version != (saved.version if saved else 0):
        raise ApiError(409, "BACKGROUND_CHANGED", "Someone else saved the background meanwhile",
                       saved.model_dump(mode="json") if saved else {})
    session.merge(models.StudentBackground(student_id=student_id, text=body.text, version=body.version + 1,
                                           updated_by=a.staff_id, updated_at=datetime.now(timezone.utc)))
    session.add(models.AccessLog(staff_id=a.staff_id, service=a.service, student_id=student_id,
                                 action="edit_background"))
    session.commit()
    return _background(session, student_id)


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
        background=_background(session, student_id),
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

