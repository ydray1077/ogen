"""Idempotent setup: roles and demo staff. All people here are fictitious.

    python seed.py              # roles and staff, on every deploy; never touches students
    python seed.py --students   # also 24 demo students, if the school has none
"""
import sys

import bcrypt
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

import alert_area
import models
import permissions

ROLES: dict[str, set[str]] = {
    "מנהלת": permissions.ALL - {"roles.manage"},
    "סגנית מנהלת": permissions.ALL - {"roles.manage", "assessment.review", "session.create", "alerts.manage",
                                      "alerts.red_flag"},
    "יועצת": permissions.ALL - {"roles.manage", "alerts.manage"},
    "רכזת": {"incident.create", "student.view", "plan.create", "steps.record",
             "student.background"},
    "מנהל מערכת": {"roles.manage", "school.manage", "student.view", "students.manage"},
}

STAFF = [
    ("principal@ogen.demo", "רונית לוי", "מנהלת"),
    ("vice@ogen.demo", "מיכל כהן", "סגנית מנהלת"),
    ("counselor@ogen.demo", "נועה ברק", "יועצת"),
    ("coordinator@ogen.demo", "שירה אדלר", "רכזת"),
    ("admin@ogen.demo", "דן אורן", "מנהל מערכת"),
]

FIRST = ["איתי", "נועם", "יואב", "אורי", "עומר", "אלון", "תמר", "מאיה", "יעל", "רוני", "ליה", "אביגיל"]
GENDER = {"איתי": "male", "נועם": "male", "יואב": "male", "אורי": "male", "עומר": "male", "אלון": "male",
          "תמר": "female", "מאיה": "female", "יעל": "female", "רוני": "other", "ליה": "female", "אביגיל": "female"}
LAST = ["מזרחי", "פרץ", "ביטון", "דהן", "פרידמן"]
CLASSES = ["ז1", "ז2", "ח1", "ח2"]
DEMO_PASSWORD = "demo1234"


def run(session: Session, students: bool = False) -> None:
    # Permissions the product already had at the last seed. Only permissions new since then are added to
    # existing demo roles, so a deploy never undoes what the admin changed in the roles editor.
    meta = session.get(models.AppMeta, "known_permissions")
    known = set(meta.value) if meta else set(permissions.ALL)
    new_perms = permissions.ALL - known
    roles: dict[str, models.Role] = {}
    for name, perms in ROLES.items():
        role = session.scalar(select(models.Role).where(models.Role.name == name))
        created = role is None
        if created:
            role = models.Role(name=name)
            session.add(role)
            session.flush()
        have = set(session.scalars(select(models.RolePermission.permission)
                                   .where(models.RolePermission.role_id == role.id)))
        add = perms - have if created else (perms & new_perms) - have
        session.add_all(models.RolePermission(role_id=role.id, permission=p) for p in sorted(add))
        roles[name] = role
    if meta:
        meta.value = sorted(permissions.ALL)
    else:
        session.add(models.AppMeta(key="known_permissions", value=sorted(permissions.ALL)))
    pw = bcrypt.hashpw(DEMO_PASSWORD.encode(), bcrypt.gensalt(rounds=4)).decode()
    for email, name, role in STAFF:
        if not session.scalar(select(models.Staff).where(models.Staff.email == email)):
            session.add(models.Staff(email=email, name=name, password_hash=pw, role_id=roles[role].id))
    if students and not session.scalar(select(models.Student).limit(1)):
        for i in range(24):
            first = FIRST[i % 12]
            session.add(models.Student(name=f"{first} {LAST[i % 5]}", class_name=CLASSES[i % 4], gender=GENDER[first]))
    _alerts_area(session)
    session.commit()


MOVED = "הועבר לאזור ההתראות של ההנהלה"


def _alerts_area(session: Session) -> None:
    """Once: the alerts area becomes the principal's. Red flags leave roles with no review queue to show them in,
    the principal adds the vice to the area, and open escalations and rule alerts of everyone outside it close."""
    if session.get(models.AppMeta, "alerts_area"):
        return
    session.flush()
    RP, S = models.RolePermission, models.Staff
    reviewers = select(RP.role_id).where(RP.permission == "assessment.review")
    session.execute(delete(RP).where(RP.permission == "alerts.red_flag", RP.role_id.not_in(reviewers)))
    by_email = {s.email: s for s in session.scalars(select(S).where(S.email.in_(["principal@ogen.demo",
                                                                               "vice@ogen.demo"])))}
    vice, principal = by_email.get("vice@ogen.demo"), by_email.get("principal@ogen.demo")
    if vice and principal and not session.get(models.AlertMember, vice.id):
        session.add(models.AlertMember(staff_id=vice.id, added_by=principal.id))
    session.flush()
    inside = alert_area.members(session)
    A = models.Alert
    session.execute(update(A).where(A.kind.in_(["escalation", "rule"]), A.status == "open", A.staff_id.not_in(inside))
                    .values(status="overridden", note=MOVED))
    session.add(models.AppMeta(key="alerts_area", value={"done": True}))


if __name__ == "__main__":
    import db
    import migrations

    models.Base.metadata.create_all(db.engine)
    migrations.run(db.engine)
    with db.SessionLocal() as s:
        run(s, students="--students" in sys.argv[1:])
    print("seeded")
