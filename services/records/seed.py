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
    "רכזת": {"incident.create", "student.view", "alerts.receive", "plan.create", "steps.record"},
    "מנהל מערכת": {"roles.manage", "school.manage", "student.view"},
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


def run(session: Session) -> None:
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
    if not session.scalar(select(models.Student).limit(1)):
        for i in range(24):
            first = FIRST[i % 12]
            session.add(models.Student(name=f"{first} {LAST[i % 5]}", class_name=CLASSES[i % 4], gender=GENDER[first]))
    # Demo data created before the gender field: fill it from the first name.
    for st in session.scalars(select(models.Student).where(models.Student.gender == "other")):
        g = GENDER.get(st.name.split()[0])
        if g and g != "other":
            st.gender = g
    session.commit()


if __name__ == "__main__":
    import db
    import migrations

    models.Base.metadata.create_all(db.engine)
    migrations.run(db.engine)
    with db.SessionLocal() as s:
        run(s)
    print("seeded")
