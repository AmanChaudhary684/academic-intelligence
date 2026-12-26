"""Database tables. SQLite by default; set DATABASE_URL to use PostgreSQL."""
import os
from datetime import datetime

from sqlalchemy import JSON, ForeignKey, UniqueConstraint, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

url = os.getenv("DATABASE_URL", "sqlite:///./academic.db")
# Hosts usually give "postgresql://..."; this project uses the psycopg 3 driver.
url = url.replace("postgresql://", "postgresql+psycopg://", 1)
engine = create_engine(
    url, connect_args={"check_same_thread": False} if url.startswith("sqlite") else {}
)


class Base(DeclarativeBase):
    pass


class Learner(Base):
    __tablename__ = "learner"
    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    class_id: Mapped[str] = mapped_column(index=True)


class Item(Base):
    __tablename__ = "item"
    id: Mapped[str] = mapped_column(primary_key=True)
    competency_id: Mapped[str]
    kind: Mapped[str]  # "choice" or "numeric"
    stem: Mapped[str]
    numeric_key: Mapped[float | None]
    tolerance: Mapped[float | None]
    unit: Mapped[str | None]


class ItemOption(Base):
    __tablename__ = "item_option"
    item_id: Mapped[str] = mapped_column(ForeignKey("item.id"), primary_key=True)
    label: Mapped[str] = mapped_column(primary_key=True)
    body: Mapped[str]
    is_correct: Mapped[bool]
    misconception: Mapped[str | None]


class Attempt(Base):
    __tablename__ = "attempt"
    id: Mapped[str] = mapped_column(primary_key=True)
    learner_id: Mapped[str] = mapped_column(ForeignKey("learner.id"), index=True)
    submitted_at: Mapped[datetime | None]


class Response(Base):
    __tablename__ = "response"
    attempt_id: Mapped[str] = mapped_column(ForeignKey("attempt.id"), primary_key=True)
    item_id: Mapped[str] = mapped_column(ForeignKey("item.id"), primary_key=True)
    answer: Mapped[dict] = mapped_column(JSON)
    time_spent_s: Mapped[float]
    answered_at: Mapped[datetime]
    is_correct: Mapped[bool | None]


class MasteryEvent(Base):
    """One row per piece of evidence: the history behind every mastery estimate."""
    __tablename__ = "mastery_event"
    __table_args__ = (UniqueConstraint("learner_id", "evidence_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    learner_id: Mapped[str] = mapped_column(ForeignKey("learner.id"), index=True)
    competency_id: Mapped[str]
    evidence_id: Mapped[str]
    kind: Mapped[str]
    old_p: Mapped[float]
    new_p: Mapped[float]
