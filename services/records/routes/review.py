from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

import assessments
import models
import notify
import rules
from auth import Actor, require
from db import get_session
from errors import ApiError

router = APIRouter()


class ReviewIn(BaseModel):
    final_level: int = Field(ge=1, le=4)
    final_escalate: bool
    reason: str | None = None


@router.get("/review/queue")
def queue(_: Actor = Depends(require("assessment.review")), session: Session = Depends(get_session)):
    A, S, I = models.Assessment, models.Student, models.Incident
    out = session.execute(
        select(A, S.name, S.class_name, I.kind).join(S, S.id == A.student_id).join(I, I.id == A.incident_id)
        .where(A.status.in_(["pending_review", "failed"])).order_by(A.created_at.desc(), A.id.desc())).all()
    return [{"id": a.id, "status": a.status, "student_id": a.student_id, "student_name": name, "class_name": cls,
             "kind": kind, "incident_id": a.incident_id, "level": a.level, "escalate": a.escalate, "why": a.why,
             "dimensions": a.dimensions, "patterns": a.patterns, "suggested_emotion": a.suggested_emotion,
             "created_at": a.created_at} for a, name, cls, kind in out]


@router.post("/assessments/{assessment_id}/review")
def review(assessment_id: int, body: ReviewIn, request: Request, actor: Actor = Depends(require("assessment.review")),
           session: Session = Depends(get_session)):
    A = models.Assessment
    a = session.get(A, assessment_id, with_for_update=True)
    if not a:
        raise ApiError(404, "ASSESSMENT_NOT_FOUND", "Unknown assessment")
    if a.status != "pending_review":
        raise ApiError(409, "NOT_REVIEWABLE", "Only assessments awaiting review can be reviewed", {"status": a.status})
    same = body.final_level == a.level and body.final_escalate == bool(a.escalate)
    reason = (body.reason or "").strip()
    if not same and not reason:
        raise ApiError(422, "VALIDATION", "A reason is required when changing the assessment",
                       {"fields": [{"loc": ["body", "reason"], "msg": "required when changing"}]})
    a.status = "confirmed" if same else "changed"
    session.add(models.Review(assessment_id=a.id, reviewer_id=actor.staff_id, final_level=body.final_level,
                              final_escalate=body.final_escalate, reason=reason or None))
    student = session.get(models.Student, a.student_id, with_for_update=True)
    old_level = student.level
    student.level, student.level_since = body.final_level, datetime.now(timezone.utc)
    # Older assessments of this student, whatever their state (still running, awaiting review, failed),
    # are replaced by this review: each judges the whole file, and the newest one wins.
    older = list(session.scalars(select(A.id).where(
        A.student_id == a.student_id, A.id != a.id, A.created_at <= a.created_at,
        A.status.in_(["pending", "pending_review", "failed"]))))
    al = models.Alert
    if older:
        session.execute(update(A).where(A.id.in_(older)).values(status="superseded"))
        session.execute(update(al).where(al.assessment_id.in_(older), al.kind == "escalation", al.status == "open")
                        .values(status="overridden", note="הוחלף בהערכה חדשה"))
    if a.escalate and not body.final_escalate:
        session.execute(update(al).where(al.assessment_id == a.id, al.kind == "escalation", al.status == "open")
                        .values(status="overridden", note=f"בוטל ע״י {actor.name}"))
    if body.final_escalate and not a.escalate:
        assessments.escalation_alerts(session, a, f"הוסלם ע״י {actor.name}: {reason}")
    rules.on_level(session, a.student_id, old_level, body.final_level)
    session.commit()
    notify.after_commit(session, notify.from_request(request))
    return {"id": a.id, "status": a.status, "level": body.final_level, "escalate": body.final_escalate}


@router.post("/assessments/{assessment_id}/retry")
def retry(assessment_id: int, _: Actor = Depends(require("assessment.review")),
          session: Session = Depends(get_session)):
    a = session.get(models.Assessment, assessment_id, with_for_update=True)
    if not a:
        raise ApiError(404, "ASSESSMENT_NOT_FOUND", "Unknown assessment")
    if a.status != "failed":
        raise ApiError(409, "NOT_FAILED", "Only failed assessments can be retried", {"status": a.status})
    a.status = "pending"
    a.created_at = datetime.now(timezone.utc)
    kind = session.scalar(select(models.Incident.kind).where(models.Incident.id == a.incident_id))
    session.add(models.Outbox(event_type="IncidentLogged", payload={
        "incident_id": a.incident_id, "kind": kind, "version": a.incident_version, "student_ids": [a.student_id],
        "assessments": [{"assessment_id": a.id, "student_id": a.student_id}]}))
    session.commit()
    return {"id": a.id, "status": a.status}
