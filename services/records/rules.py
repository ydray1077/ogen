"""Personal alert rules. Each fires one alert per student, to the rule's owner, on crossing only."""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

import alerting
import models


def _rules(session: Session, kind: str) -> list[models.AlertRule]:
    return list(session.scalars(
        select(models.AlertRule).join(models.Staff, models.Staff.id == models.AlertRule.staff_id)
        .where(models.AlertRule.kind == kind, models.Staff.active.is_(True))))


def _incident_dates(session: Session, student_id: int, type_: str) -> list:
    I, V, P = models.Incident, models.IncidentVersion, models.Participant
    rows = session.execute(
        select(V.occurred_at, V.types).join(I, (I.id == V.incident_id) & (I.current_version == V.version))
        .join(P, (P.incident_id == V.incident_id) & (P.incident_version == V.version))
        .where(P.student_id == student_id, I.kind == "incident")).all()
    return [when for when, types in rows if type_ in types]


def on_incident(session: Session, version: models.IncidentVersion, student_ids: list[int]) -> int:
    fired = 0
    for r in _rules(session, "type"):
        if r.params["type"] in version.types:
            for sid in student_ids:
                alerting.add(session, staff_id=r.staff_id, student_id=sid, incident_id=version.incident_id,
                             incident_version=version.version, kind="rule",
                             reason=f"כלל: אירוע מסוג {r.params['type']}")
                fired += 1
    for r in _rules(session, "count"):
        t, n, days = r.params["type"], r.params["n"], r.params.get("days", 30)
        if t not in version.types:
            continue
        for sid in student_ids:
            since = version.occurred_at - timedelta(days=days)
            recent = [d for d in _incident_dates(session, sid, t) if d >= since]
            if len(recent) == n:
                alerting.add(session, staff_id=r.staff_id, student_id=sid, incident_id=version.incident_id,
                             incident_version=version.version, kind="rule",
                             reason=f"כלל: {n} אירועים מסוג {t} ב-{days} ימים")
                fired += 1
    return fired


def on_level(session: Session, student_id: int, old: int | None, new: int) -> int:
    fired = 0
    for r in _rules(session, "level"):
        m = r.params["min_level"]
        if new >= m and (old is None or old < m):
            alerting.add(session, staff_id=r.staff_id, student_id=student_id, kind="rule",
                         reason=f"כלל: רמת סיכון {new} ומעלה מ-{m}")
            fired += 1
    return fired
