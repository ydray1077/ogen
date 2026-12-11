"""Writing incidents: versions, participants, pending assessments, red-flag alerts, outbox."""
from datetime import datetime, timedelta, timezone
from typing import Literal, get_args

from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select, update
from sqlalchemy.orm import Session

import alerting
import models
import red_flags
import rules
from auth import Actor
from errors import ApiError

IncidentType = Literal["violence", "harassment", "threat", "verbal_abuse", "self_harm_concern", "other"]
TYPE_ORDER: tuple[str, ...] = get_args(IncidentType)
FUTURE_TOLERANCE = timedelta(minutes=5)
EDITED_MARK = " (incident edited)"


Kind = Literal["incident", "session"]
Role = Literal["initiator", "target", "witness", "involved"]
PERMISSION = {"incident": "incident.create", "session": "session.create"}


class IncidentIn(BaseModel):
    kind: Kind = "incident"
    occurred_at: datetime
    types: list[IncidentType] = []
    student_ids: list[int] = Field(min_length=1)
    description: str
    roles: dict[int, Role] = {}     # by student id; required for every student of an incident

    @field_validator("occurred_at")
    @classmethod
    def _not_future(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)
        if v > datetime.now(timezone.utc) + FUTURE_TOLERANCE:
            raise ValueError("occurred_at is in the future")
        return v

    @field_validator("description")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("description is empty")
        return v.strip()

    @field_validator("types")
    @classmethod
    def _canonical_types(cls, v: list[str]) -> list[str]:
        """Unique, in the fixed order of IncidentType, so the same set always compares equal."""
        return [t for t in TYPE_ORDER if t in v]

    @model_validator(mode="after")
    def _types_match_kind(self):
        if self.kind == "incident" and not self.types:
            raise ValueError("an incident needs at least one type")
        if self.kind == "session" and self.types:
            raise ValueError("a session has no incident types")
        return self

    @field_validator("student_ids")
    @classmethod
    def _dedupe(cls, v: list[int]) -> list[int]:
        return sorted(set(v))


class StudentRef(BaseModel):
    id: int
    name: str
    role: str | None = None


class IncidentOut(BaseModel):
    id: int
    kind: str
    from_session: bool = False
    version: int
    occurred_at: datetime
    types: list[str]
    description: str
    students: list[StudentRef]
    red_flag: bool
    assessment_status: str


def _check_students(session: Session, ids: list[int]) -> list[models.Student]:
    found = session.scalars(select(models.Student).where(models.Student.id.in_(ids))).all()
    missing = sorted(set(ids) - {s.id for s in found})
    if missing:
        raise ApiError(404, "STUDENT_NOT_FOUND", "Unknown student", {"student_ids": missing})
    return sorted(found, key=lambda s: s.id)


def _check_roles(body: IncidentIn) -> IncidentIn:
    """Sessions carry no roles. An incident needs a staff-chosen role for every student, and none for others."""
    if body.kind == "session":
        return body.model_copy(update={"roles": {}})
    extra = sorted(set(body.roles) - set(body.student_ids))
    if extra:
        raise ApiError(422, "ROLE_STUDENT_NOT_LISTED", "A role was given for a student not on the entry",
                       {"student_ids": extra})
    missing = sorted(set(body.student_ids) - set(body.roles))
    if missing:
        raise ApiError(422, "ROLE_MISSING", "Every student on an incident needs a role", {"student_ids": missing})
    return body


def _red_flag_recipients(session: Session) -> list[int]:
    return list(session.scalars(
        select(models.Staff.id)
        .join(models.RolePermission, models.RolePermission.role_id == models.Staff.role_id)
        .where(models.RolePermission.permission == "alerts.red_flag", models.Staff.active.is_(True))
    ))


def _write_version(session: Session, actor: Actor, incident: models.Incident, version: int,
                   body: IncidentIn, students: list[models.Student],
                   before: tuple[list[str], list[int]] | None = None) -> models.IncidentVersion:
    terms = red_flags.check(body.description, body.types)
    v = models.IncidentVersion(incident_id=incident.id, version=version, occurred_at=body.occurred_at,
                               types=body.types, description=body.description, red_flag=bool(terms),
                               red_flag_terms=terms, edited_by=actor.staff_id)
    session.add(v)
    session.flush()
    pending = []
    for s in students:
        session.add(models.Participant(incident_id=incident.id, incident_version=version, student_id=s.id,
                                       role=body.roles.get(s.id)))
        a = models.Assessment(incident_id=incident.id, incident_version=version, student_id=s.id)
        session.add(a)
        pending.append(a)
    session.flush()
    if terms:
        reason = "Red flag: " + ", ".join(terms)
        for staff_id in _red_flag_recipients(session):
            alerting.add(session, staff_id=staff_id, incident_id=incident.id, incident_version=version,
                         kind="red_flag", reason=reason)
    if incident.kind == "incident":
        rules.on_incident(session, v, [s.id for s in students], before)
    session.add(models.Outbox(event_type="IncidentLogged", payload={
        "incident_id": incident.id, "kind": incident.kind, "version": version,
        "student_ids": [s.id for s in students],
        "assessments": [{"assessment_id": a.id, "student_id": a.student_id} for a in pending]}))
    return v


def _out(incident: models.Incident, v: models.IncidentVersion, students: list[models.Student],
         roles: dict[int, str | None]) -> IncidentOut:
    return IncidentOut(id=incident.id, kind=incident.kind, from_session=incident.from_session, version=v.version, occurred_at=v.occurred_at, types=v.types,
                       description=v.description, students=[StudentRef(id=s.id, name=s.name, role=roles.get(s.id)) for s in students],
                       red_flag=v.red_flag, assessment_status="pending")


def _refile(body: IncidentIn, was_from_session: bool = False) -> tuple[IncidentIn, bool]:
    """A routine session in which a red-flag term comes up is an incident: it needs the incident handling
    (circulars, rules, plans). Its types come from the terms found."""
    if body.kind != "session":
        return body, False
    terms = red_flags.check(body.description, [])
    if not terms and not was_from_session:
        return body, False
    types = red_flags.types_for(terms) if terms else None
    # Filed as a session, so nobody chose roles: each student starts as involved; staff can change it later.
    roles = {sid: body.roles.get(sid, "involved") for sid in body.student_ids}
    return body.model_copy(update={"kind": "incident", "types": types or body.types or ["other"],
                                   "roles": roles}), True


def create(session: Session, actor: Actor, body: IncidentIn) -> IncidentOut:
    if actor.staff_id is None:
        raise ApiError(401, "UNAUTHENTICATED", "Logging needs a staff member")
    needed = PERMISSION[body.kind]
    if needed not in actor.permissions:
        raise ApiError(403, "FORBIDDEN", "Missing permission", {"permission": needed})
    body, from_session = _refile(body)
    body = _check_roles(body)
    students = _check_students(session, body.student_ids)
    incident = models.Incident(kind=body.kind, from_session=from_session, created_by=actor.staff_id,
                               current_version=1)
    session.add(incident)
    session.flush()
    v = _write_version(session, actor, incident, 1, body, students)
    session.commit()
    return _out(incident, v, students, body.roles)


def _same(v: models.IncidentVersion, roles: dict[int, str | None], body: IncidentIn) -> bool:
    return (v.occurred_at == body.occurred_at and v.types == body.types and v.description == body.description
            and roles == {sid: body.roles.get(sid) for sid in body.student_ids})


def edit(session: Session, actor: Actor, incident_id: int, body: IncidentIn) -> IncidentOut:
    incident = session.get(models.Incident, incident_id, with_for_update=True)
    if not incident:
        raise ApiError(404, "INCIDENT_NOT_FOUND", "Unknown incident")
    if incident.created_by != actor.staff_id and "incident.edit" not in actor.permissions:
        raise ApiError(403, "FORBIDDEN", "Missing permission", {"permission": "incident.edit"})
    current = session.get(models.IncidentVersion, (incident.id, incident.current_version))
    if incident.from_session and body.kind == "session":
        body, _ = _refile(body, was_from_session=True)
        if body.kind == "incident" and not red_flags.check(body.description, []):
            body = body.model_copy(update={"types": list(current.types)})
    if body.kind != incident.kind:
        raise ApiError(409, "KIND_CHANGE", "An entry cannot change between incident and session")
    body = _check_roles(body)
    P = models.Participant
    current_roles = dict(session.execute(select(P.student_id, P.role).where(
        P.incident_id == incident.id, P.incident_version == incident.current_version)).all())
    current_ids = sorted(current_roles)
    if _same(current, current_roles, body):
        students = _check_students(session, current_ids)
        return _out(incident, current, students, current_roles)
    students = _check_students(session, body.student_ids)
    a = models.Assessment
    session.execute(update(a).where(a.incident_id == incident.id, a.incident_version == incident.current_version,
                                    a.status.in_(["pending", "pending_review"])).values(status="superseded"))
    al = models.Alert
    session.execute(update(al).where(al.incident_id == incident.id, ~al.reason.endswith(EDITED_MARK))
                    .values(reason=al.reason + EDITED_MARK))
    before = (list(current.types), current_ids)
    incident.current_version += 1
    v = _write_version(session, actor, incident, incident.current_version, body, students, before)
    session.commit()
    return _out(incident, v, students, body.roles)
