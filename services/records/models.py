from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func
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
    __table_args__ = (CheckConstraint("level BETWEEN 1 AND 4", name="ck_level_range"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    class_name: Mapped[str] = mapped_column(String(20))
    level: Mapped[int | None]
    level_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


def now_column():
    return mapped_column(DateTime(timezone=True), server_default=func.now())
