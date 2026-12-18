"""Database setup and the two tables.

Connections are opened for the shortest possible time: never across a GitHub or
Gemini call. Session objects are created and closed inside small helpers.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    DateTime, Integer, String, Text, UniqueConstraint, create_engine, func, select,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


class QuestionSet(Base):
    """Questions already written for one exact commit, so the AI is never asked
    to write questions for the same commit twice."""

    __tablename__ = "question_sets"
    __table_args__ = (UniqueConstraint("repo", "sha", name="uq_question_sets_repo_sha"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    repo: Mapped[str] = mapped_column(String(255), index=True)
    sha: Mapped[str] = mapped_column(String(64), index=True)
    questions: Mapped[str] = mapped_column(Text)
    stats: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    @property
    def questions_data(self) -> list[dict[str, Any]]:
        return json.loads(self.questions)

    @property
    def stats_data(self) -> dict[str, Any]:
        return json.loads(self.stats or "{}")


class Interview(Base):
    __tablename__ = "interviews"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    repo: Mapped[str] = mapped_column(String(255), index=True)
    sha: Mapped[str] = mapped_column(String(64))
    mode: Mapped[str] = mapped_column(String(16))              # "ai" or "practice"
    uses_server_key: Mapped[int] = mapped_column(Integer, default=0)
    visitor_hash: Mapped[str] = mapped_column(String(64), index=True)
    questions: Mapped[str] = mapped_column(Text)
    answers: Mapped[str | None] = mapped_column(Text, nullable=True)
    result: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    @property
    def questions_data(self) -> list[dict[str, Any]]:
        return json.loads(self.questions)

    @property
    def answers_data(self) -> list[str] | None:
        return json.loads(self.answers) if self.answers else None

    @property
    def result_data(self) -> dict[str, Any] | None:
        return json.loads(self.result) if self.result else None

    @property
    def submitted(self) -> bool:
        return self.result is not None


_engine = None
_SessionFactory: sessionmaker[Session] | None = None


def get_engine():
    global _engine, _SessionFactory
    if _engine is None:
        settings = get_settings()
        url = settings.database_url
        kwargs: dict[str, Any] = {"pool_pre_ping": True, "future": True}
        if url.startswith("sqlite"):
            # Needed because FastAPI's threadpool touches the session from
            # whichever worker thread handles the request.
            kwargs["connect_args"] = {"check_same_thread": False}
            if url in ("sqlite://", "sqlite:///:memory:"):
                from sqlalchemy.pool import StaticPool
                kwargs["poolclass"] = StaticPool
        else:
            kwargs["pool_size"] = 5
            kwargs["max_overflow"] = 2
            kwargs["pool_recycle"] = 280
        _engine = create_engine(url, **kwargs)
        _SessionFactory = sessionmaker(bind=_engine, expire_on_commit=False, future=True)
    return _engine


def session_scope() -> Session:
    """A short-lived session. Callers must close it promptly."""
    get_engine()
    assert _SessionFactory is not None
    return _SessionFactory()


def init_db() -> None:
    Base.metadata.create_all(get_engine())


def reset_engine() -> None:
    """Used by tests when the database URL changes."""
    global _engine, _SessionFactory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionFactory = None


# -- helpers ----------------------------------------------------------------

def new_interview_id() -> str:
    """Unguessable: 32 hex characters from the system's random source."""
    return secrets.token_hex(16)


def hash_visitor(ip: str) -> str:
    """Store a salted hash, never the address itself."""
    salt = get_settings().ip_salt
    return hashlib.sha256(f"{salt}:{ip}".encode("utf-8")).hexdigest()


def count_ai_interviews_today(session: Session, visitor_hash: str) -> int:
    start_of_day = _now().replace(hour=0, minute=0, second=0, microsecond=0)
    statement = (
        select(func.count())
        .select_from(Interview)
        .where(
            Interview.visitor_hash == visitor_hash,
            Interview.mode == "ai",
            Interview.uses_server_key == 1,
            Interview.created_at >= start_of_day,
        )
    )
    return int(session.execute(statement).scalar_one())


def find_question_set(session: Session, repo: str, sha: str) -> QuestionSet | None:
    return session.execute(
        select(QuestionSet).where(QuestionSet.repo == repo, QuestionSet.sha == sha)
    ).scalar_one_or_none()
