"""The alerts area. It belongs to whoever holds "alerts.manage" (the principal); she adds other staff members by
name. Escalations and personal-rule alerts reach only the area's members. Red flags also reach the holders of
"alerts.red_flag" (the counselor), who see them at the top of the review queue.

While no active staff member holds "alerts.manage", the holders of "assessment.review" are members too, so an
escalation never reaches no one."""
from sqlalchemy import select
from sqlalchemy.orm import Session

import models

MEMBER = "alerts.member"     # virtual: added to a member's permissions by auth, never stored


def _holders(session: Session, permission: str) -> list[int]:
    S, RP = models.Staff, models.RolePermission
    return list(session.scalars(select(S.id).join(RP, RP.role_id == S.role_id)
                                .where(RP.permission == permission, S.active.is_(True)).order_by(S.id)))


def owners(session: Session) -> list[int]:
    return _holders(session, "alerts.manage")


def members(session: Session) -> list[int]:
    S, M = models.Staff, models.AlertMember
    added = session.scalars(select(M.staff_id).join(S, S.id == M.staff_id).where(S.active.is_(True)))
    own = owners(session)
    ids = set(own) | set(added)
    if not own:
        ids |= set(_holders(session, "assessment.review"))
    return sorted(ids)


def is_member(session: Session, staff_id: int) -> bool:
    return staff_id in members(session)


def red_flag_recipients(session: Session) -> list[int]:
    return sorted(set(members(session)) | set(_holders(session, "alerts.red_flag")))
