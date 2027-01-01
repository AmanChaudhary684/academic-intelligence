
"""Database tables. SQLite by default; set DATABASE_URL to use PostgreSQL."""
import os
import re
from datetime import datetime

from sqlalchemy import (
    Boolean,
    JSON,
    ForeignKey,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

url = os.getenv("DATABASE_URL", "sqlite:///./academic.db")
# Hosts hand out postgres:// or postgresql://; both need the psycopg driver named.
url = re.sub(r"^postgres(ql)?://", "postgresql+psycopg://", url)

engine = create_engine(
    url,
    connect_args={"check_same_thread": False} if url.startswith("sqlite") else {},
)


class Base(DeclarativeBase):
    pass


class Competency(Base):
    __tablename__ = "competency"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    description: Mapped[str]


class Organization(Base):
    __tablename__ = "organization"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]


class AppUser(Base):
    __tablename__ = "app_user"

    id: Mapped[str] = mapped_column(primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organization.id"), index=True
    )
    email: Mapped[str] = mapped_column(unique=True)
    full_name: Mapped[str]
    password_hash: Mapped[str]
    roles: Mapped[list] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(default="active")


class AuthSession(Base):
    __tablename__ = "auth_session"

    token_hash: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("app_user.id"), index=True)
    expires_at: Mapped[datetime]


class TeacherClass(Base):
    __tablename__ = "teacher_class"

    teacher_id: Mapped[str] = mapped_column(
        ForeignKey("app_user.id"), primary_key=True
    )
    class_id: Mapped[str] = mapped_column(primary_key=True)


class AuditEvent(Base):
    """Who did what and when. The application only ever inserts."""

    __tablename__ = "audit_event"

    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[str | None] = mapped_column(index=True)
    occurred_at: Mapped[datetime] = mapped_column(index=True)
    actor_id: Mapped[str | None]
    action: Mapped[str]
    object_type: Mapped[str]
    object_id: Mapped[str] = mapped_column(index=True)
    request_id: Mapped[str]


class Learner(Base):
    __tablename__ = "learner"
    __table_args__ = (
        UniqueConstraint("organization_id", "class_id", "roll_number"),
    )

    id: Mapped[str] = mapped_column(primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organization.id"), index=True
    )
    user_id: Mapped[str | None] = mapped_column(
        ForeignKey("app_user.id"), unique=True
    )
    roll_number: Mapped[int]
    name: Mapped[str]
    class_id: Mapped[str] = mapped_column(index=True)


class Item(Base):
    __tablename__ = "item"

    id: Mapped[str] = mapped_column(primary_key=True)
    competency_id: Mapped[str] = mapped_column(
        ForeignKey("competency.id"), index=True
    )
    kind: Mapped[str]
    stem: Mapped[str]
    numeric_key: Mapped[float | None]
    tolerance: Mapped[float | None]
    unit: Mapped[str | None]
    requires_exact_unit: Mapped[bool] = mapped_column(Boolean, default=False)
    difficulty: Mapped[str] = mapped_column(default="medium")
    marks: Mapped[int] = mapped_column(default=1)


class ItemOption(Base):
    __tablename__ = "item_option"

    item_id: Mapped[str] = mapped_column(
        ForeignKey("item.id"), primary_key=True
    )
    label: Mapped[str] = mapped_column(primary_key=True)
    body: Mapped[str]
    is_correct: Mapped[bool]
    misconception: Mapped[str | None]


class Assessment(Base):
    __tablename__ = "assessment"

    id: Mapped[str] = mapped_column(primary_key=True)
    title: Mapped[str]
    description: Mapped[str]
    is_active: Mapped[bool] = mapped_column(default=True)
    opens_at: Mapped[datetime | None]  # UTC; empty means open now


class AssessmentItem(Base):
    __tablename__ = "assessment_item"
    __table_args__ = (
        UniqueConstraint("assessment_id", "position"),
    )

    assessment_id: Mapped[str] = mapped_column(
        ForeignKey("assessment.id"), primary_key=True
    )
    item_id: Mapped[str] = mapped_column(
        ForeignKey("item.id"), primary_key=True
    )
    position: Mapped[int]
    marks: Mapped[int] = mapped_column(default=1)


class Attempt(Base):
    __tablename__ = "attempt"

    id: Mapped[str] = mapped_column(primary_key=True)
    learner_id: Mapped[str] = mapped_column(
        ForeignKey("learner.id"), index=True
    )
    assessment_id: Mapped[str] = mapped_column(
        ForeignKey("assessment.id"), default="DIAG-01"
    )
    submitted_at: Mapped[datetime | None]


class Response(Base):
    __tablename__ = "response"

    attempt_id: Mapped[str] = mapped_column(
        ForeignKey("attempt.id"), primary_key=True
    )
    item_id: Mapped[str] = mapped_column(
        ForeignKey("item.id"), primary_key=True
    )
    answer: Mapped[dict] = mapped_column(JSON)
    time_spent_s: Mapped[float]
    answered_at: Mapped[datetime]
    is_correct: Mapped[bool | None]


class LabSession(Base):
    __tablename__ = "lab_session"

    id: Mapped[str] = mapped_column(primary_key=True)
    learner_id: Mapped[str] = mapped_column(ForeignKey("learner.id"), index=True)
    resistance: Mapped[float]  # hidden from the learner until submitted
    seed: Mapped[int]
    started_at: Mapped[datetime]
    submitted_at: Mapped[datetime | None]


class LabReading(Base):
    __tablename__ = "lab_reading"

    session_id: Mapped[str] = mapped_column(
        ForeignKey("lab_session.id"), primary_key=True
    )
    reading_no: Mapped[int] = mapped_column(primary_key=True)
    voltage: Mapped[float]
    current: Mapped[float]


class MasteryEvent(Base):
    """One row per piece of evidence: the history behind every mastery estimate."""

    __tablename__ = "mastery_event"
    __table_args__ = (UniqueConstraint("learner_id", "evidence_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    learner_id: Mapped[str] = mapped_column(
        ForeignKey("learner.id"), index=True
    )
    competency_id: Mapped[str]
    evidence_id: Mapped[str]
    kind: Mapped[str]
    old_p: Mapped[float]
    new_p: Mapped[float]
