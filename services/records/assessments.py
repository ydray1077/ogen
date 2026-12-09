"""Assessment results written by the agent's worker, and the escalation alerts they raise."""
from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

import alerting
import models
from errors import ApiError


class Emotion(BaseModel):
    state: Literal["anger", "fear", "sadness", "shame", "unclear"]
    intensity: int = Field(ge=1, le=3)


class ResultIn(BaseModel):
    patterns: dict
    dimensions: dict
    why: list[dict]
    level: int = Field(ge=1, le=4)
    escalate: bool
    suggested_emotion: Emotion | None = None
    inferred_role: Literal["initiator", "target", "witness", "involved"] | None = None
    skill_version: str
    model: str


def receivers(session: Session, permission: str) -> list[int]:
    return list(session.scalars(
        select(models.Staff.id)
        .join(models.RolePermission, models.RolePermission.role_id == models.Staff.role_id)
        .where(models.RolePermission.permission == permission, models.Staff.active.is_(True))))


def escalation_alerts(session: Session, a: models.Assessment, why_text: str) -> int:
    staff = receivers(session, "alerts.receive")
    for sid in staff:
        alerting.add(session, staff_id=sid, student_id=a.student_id, incident_id=a.incident_id,
                     incident_version=a.incident_version, assessment_id=a.id, kind="escalation",
                     reason=f"AI · ממתין לבדיקה: {why_text}")
    return len(staff)


RECENT_ESCALATION = timedelta(days=14)


def recently_escalated(session: Session, student_id: int) -> bool:
    """An open escalation alert, or a reviewer-confirmed escalation in the last 14 days: management already
    knows, so a new assessment that also escalates does not alert everyone again."""
    al, A, Rv = models.Alert, models.Assessment, models.Review
    open_alert = session.scalar(select(al.id).where(al.student_id == student_id, al.kind == "escalation",
                                                    al.status == "open").limit(1))
    if open_alert:
        return True
    since = datetime.now(timezone.utc) - RECENT_ESCALATION
    return session.scalar(select(Rv.assessment_id).join(A, A.id == Rv.assessment_id).where(
        A.student_id == student_id, Rv.final_escalate.is_(True), Rv.created_at >= since).limit(1)) is not None


def write_result(session: Session, assessment_id: int, body: ResultIn) -> dict:
    a = session.get(models.Assessment, assessment_id, with_for_update=True)
    if not a:
        raise ApiError(404, "ASSESSMENT_NOT_FOUND", "Unknown assessment")
    if a.status != "pending":
        return {"ignored": True, "status": a.status}
    a.patterns, a.dimensions, a.why = body.patterns, body.dimensions, body.why
    a.level, a.escalate = body.level, body.escalate
    a.suggested_emotion = body.suggested_emotion.state if body.suggested_emotion else None
    a.skill_version, a.model, a.status = body.skill_version, body.model, "pending_review"
    if body.inferred_role:
        P = models.Participant
        session.execute(update(P).where(P.incident_id == a.incident_id, P.incident_version == a.incident_version,
                                        P.student_id == a.student_id).values(inferred_role=body.inferred_role))
    new_alerts = 0
    if body.escalate and not recently_escalated(session, a.student_id):
        new_alerts = escalation_alerts(session, a, body.why[0]["text"] if body.why else "")
    session.commit()
    return {"id": a.id, "status": a.status, "level": a.level, "escalate": a.escalate, "alerts": new_alerts}
