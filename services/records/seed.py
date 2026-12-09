"""Idempotent demo data. All people here are fictitious."""
import bcrypt
from sqlalchemy import select
from sqlalchemy.orm import Session

import models
import permissions

ROLES: dict[str, set[str]] = {
    "מנהלת": permissions.ALL - {"roles.manage"},
    "סגנית מנהלת": permissions.ALL - {"roles.manage", "assessment.review", "session.create"},
    "יועצת": permissions.ALL - {"roles.manage"},
    "רכזת": {"incident.create", "student.view", "alerts.receive", "plan.create"},
    "מנהל מערכת": {"roles.manage", "student.view"},
}

STAFF = [
    ("principal@ogen.demo", "רונית לוי", "מנהלת"),
    ("vice@ogen.demo", "מיכל כהן", "סגנית מנהלת"),
    ("counselor@ogen.demo", "נועה ברק", "יועצת"),
    ("coordinator@ogen.demo", "שירה אדלר", "רכזת"),
    ("admin@ogen.demo", "דן אורן", "מנהל מערכת"),
]

FIRST = ["איתי", "נועם", "יואב", "אורי", "עומר", "אלון", "תמר", "מאיה", "יעל", "רוני", "ליה", "אביגיל"]
LAST = ["מזרחי", "פרץ", "ביטון", "דהן", "פרידמן"]
CLASSES = ["ז1", "ז2", "ח1", "ח2"]
DEMO_PASSWORD = "demo1234"


def run(session: Session) -> None:
    roles: dict[str, models.Role] = {}
    for name, perms in ROLES.items():
        role = session.scalar(select(models.Role).where(models.Role.name == name))
        if not role:
            role = models.Role(name=name)
            session.add(role)
            session.flush()
        have = set(session.scalars(select(models.RolePermission.permission)
                                   .where(models.RolePermission.role_id == role.id)))
        # Additive: a permission added to the product reaches the demo roles on the next deploy.
        session.add_all(models.RolePermission(role_id=role.id, permission=p) for p in sorted(perms - have))
        roles[name] = role
    pw = bcrypt.hashpw(DEMO_PASSWORD.encode(), bcrypt.gensalt(rounds=4)).decode()
    for email, name, role in STAFF:
        if not session.scalar(select(models.Staff).where(models.Staff.email == email)):
            session.add(models.Staff(email=email, name=name, password_hash=pw, role_id=roles[role].id))
    if not session.scalar(select(models.Student).limit(1)):
        for i in range(24):
            session.add(models.Student(name=f"{FIRST[i % 12]} {LAST[i % 5]}", class_name=CLASSES[i % 4]))
    session.commit()


if __name__ == "__main__":
    import db
    import migrations

    models.Base.metadata.create_all(db.engine)
    migrations.run(db.engine)
    with db.SessionLocal() as s:
        run(s)
    print("seeded")
