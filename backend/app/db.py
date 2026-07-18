"""Synchronous SQLAlchemy 2.0 database engine and session management.

Uses synchronous psycopg3 (postgresql+psycopg://...) intentionally for Windows
stability with FastAPI sync routes and background tasks.
"""

from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """SQLAlchemy declarative base for all ORM models."""


def _make_engine():
    settings = get_settings()
    return create_engine(
        settings.database_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        future=True,
    )


engine = _make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db() -> None:
    """Ensure all ORM tables and incremental columns exist in PostgreSQL."""
    # Import models so metadata is populated before create_all.
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        conn.execute(
            text(
                "ALTER TABLE candidate_profiles "
                "ADD COLUMN IF NOT EXISTS cv_format VARCHAR(32) NOT NULL DEFAULT 'text'"
            )
        )
        conn.execute(
            text(
                "ALTER TABLE candidate_profiles "
                "ADD COLUMN IF NOT EXISTS raw_cv_source TEXT"
            )
        )


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_connection() -> tuple[bool, str | None]:
    """Run SELECT 1 against PostgreSQL to report health."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, None
    except Exception as exc:  # pragma: no cover - surfaced in /api/health
        return False, str(exc)
