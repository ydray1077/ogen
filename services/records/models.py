from datetime import date, datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

import permissions


class Base(DeclarativeBase):
    pass


_perm_list = ", ".join(f"'{p}'" for p in sorted(permissions.ALL))


class Role(Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)


class RolePermission(Base):
    __tablename__ = "role_permissions"
    __table_args__ = (CheckConstraint(f"permission IN ({_perm_list})", name="ck_permission_known"),)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    permission: Mapped[str] = mapped_column(String(40), primary_key=True)


class Staff(Base):
    __tablename__ = "staff"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(200), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"))
    active: Mapped[bool] = mapped_column(default=True)


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (CheckConstraint("level BETWEEN 1 AND 4", name="ck_level_range"),
                      CheckConstraint("gender IN ('male', 'female', 'other')", name="ck_gender"))
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    class_name: Mapped[str] = mapped_column(String(20))
    # Used only so Hebrew text about the student is written in the right grammatical gender.
    gender: Mapped[str] = mapped_column(String(10), default="other", server_default="other")
    level: Mapped[int | None]
    level_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


def now_column():
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class Incident(Base):
    __tablename__ = "incidents"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), default="incident", server_default="incident")
    # A routine session in which a red flag came up, re-filed as an incident.
    from_session: Mapped[bool] = mapped_column(default=False, server_default="false")
    created_by: Mapped[int] = mapped_column(ForeignKey("staff.id"))
    created_at: Mapped[datetime] = now_column()
    current_version: Mapped[int] = mapped_column(default=1)


class IncidentVersion(Base):
    __tablename__ = "incident_versions"
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), primary_key=True)
    version: Mapped[int] = mapped_column(primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    types: Mapped[list] = mapped_column(JSON)
    description: Mapped[str] = mapped_column(Text)
    red_flag: Mapped[bool]
    red_flag_terms: Mapped[list] = mapped_column(JSON, default=list)
    edited_by: Mapped[int] = mapped_column(ForeignKey("staff.id"))
    created_at: Mapped[datetime] = now_column()


class Participant(Base):
    __tablename__ = "participants"
    incident_id: Mapped[int] = mapped_column(primary_key=True)
    incident_version: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), primary_key=True)
    inferred_role: Mapped[str | None] = mapped_column(String(20))   # legacy model guess; no longer written
    role: Mapped[str | None] = mapped_column(String(20))            # set by staff; null on sessions and old rows
    __table_args__ = (ForeignKeyConstraint(["incident_id", "incident_version"],
                                           ["incident_versions.incident_id", "incident_versions.version"],
                                           ondelete="CASCADE"),)


class Assessment(Base):
    __tablename__ = "assessments"
    __table_args__ = (UniqueConstraint("incident_id", "incident_version", "student_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"))
    incident_version: Mapped[int]
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    patterns: Mapped[dict | None] = mapped_column(JSON)
    dimensions: Mapped[dict | None] = mapped_column(JSON)
    why: Mapped[list | None] = mapped_column(JSON)
    level: Mapped[int | None]
    escalate: Mapped[bool | None]
    skill_version: Mapped[str | None] = mapped_column(String(64))
    model: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = now_column()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                                 onupdate=func.now())


class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id"))
    student_id: Mapped[int | None] = mapped_column(ForeignKey("students.id"))
    incident_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"))
    incident_version: Mapped[int | None]
    kind: Mapped[str] = mapped_column(String(20))
    assessment_id: Mapped[int | None] = mapped_column(ForeignKey("assessments.id"))
    level: Mapped[int | None]     # escalations: the level they were raised at (4 shows as urgent)
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = now_column()
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AlertMember(Base):
    """Staff members the owner of the alerts area added to it (the owner holds "alerts.manage")."""
    __tablename__ = "alert_members"
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id"), primary_key=True)
    added_by: Mapped[int | None] = mapped_column(ForeignKey("staff.id"))
    created_at: Mapped[datetime] = now_column()


class AccessLog(Base):
    __tablename__ = "access_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    staff_id: Mapped[int | None] = mapped_column(ForeignKey("staff.id"))
    on_behalf_of: Mapped[int | None] = mapped_column(ForeignKey("staff.id"))
    service: Mapped[str] = mapped_column(String(40))
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"))
    action: Mapped[str] = mapped_column(String(40))
    at: Mapped[datetime] = now_column()


class Outbox(Base):
    __tablename__ = "outbox"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[str] = mapped_column(String(60))
    payload: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = now_column()
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Plan(Base):
    __tablename__ = "plans"
    __table_args__ = (UniqueConstraint("student_id", "version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"))
    version: Mapped[int]
    lines: Mapped[list] = mapped_column(JSON)
    recommendation: Mapped[dict | None] = mapped_column(JSON)
    removed_lines: Mapped[int] = mapped_column(default=0)
    not_found_types: Mapped[list] = mapped_column(JSON, default=list)
    school_conflicts: Mapped[list] = mapped_column(JSON, default=list)  # school regulations vs. a circular
    skill_version: Mapped[str] = mapped_column(String(64))
    model: Mapped[str] = mapped_column(String(120))
    created_by: Mapped[int] = mapped_column(ForeignKey("staff.id"))
    created_at: Mapped[datetime] = now_column()


class Review(Base):
    __tablename__ = "reviews"
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"), primary_key=True)
    reviewer_id: Mapped[int] = mapped_column(ForeignKey("staff.id"))
    final_level: Mapped[int]
    final_escalate: Mapped[bool]
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = now_column()


class AlertRule(Base):
    __tablename__ = "alert_rules"
    id: Mapped[int] = mapped_column(primary_key=True)
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(20))
    params: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = now_column()


class TreatmentStep(Base):
    """What staff did about an entry, for one student. Editable; no history is kept."""
    __tablename__ = "treatment_steps"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"))
    text: Mapped[str] = mapped_column(Text)
    taken_on: Mapped[date]
    created_by: Mapped[int] = mapped_column(ForeignKey("staff.id"))
    created_at: Mapped[datetime] = now_column()
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("staff.id"))
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StudentBackground(Base):
    """What staff know about a student beyond the log. One shared text; the version guards concurrent edits."""
    __tablename__ = "student_backgrounds"
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), primary_key=True)
    text: Mapped[str] = mapped_column(Text)
    version: Mapped[int]
    updated_by: Mapped[int] = mapped_column(ForeignKey("staff.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AppMeta(Base):
    __tablename__ = "app_meta"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict | list] = mapped_column(JSON)
