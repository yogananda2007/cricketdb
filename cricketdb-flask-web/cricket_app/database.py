"""SQLAlchemy 2.0 database engine and session lifecycle for Flask."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, scoped_session, sessionmaker
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    """Declarative base for CricketDB Flask ORM models."""


def create_db_engine(database_url: str) -> Engine:
    """Create a configured SQLAlchemy engine for SQLite or MySQL 8.0."""
    if database_url.startswith("sqlite"):
        kwargs: dict[str, Any] = {
            "connect_args": {"check_same_thread": False},
        }
        if ":memory:" in database_url:
            kwargs["poolclass"] = StaticPool
        return create_engine(database_url, **kwargs)

    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_recycle=1800,
        pool_size=10,
        max_overflow=20,
    )


class DatabaseManager:
    """Holds engine and scoped_session bound to the current Flask app."""

    def __init__(self) -> None:
        self.engine: Engine | None = None
        self.session_factory: sessionmaker[Session] | None = None
        self.Session: scoped_session[Session] | None = None

    def init_app(self, database_url: str) -> None:
        self.engine = create_db_engine(database_url)
        self.session_factory = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=self.engine,
            expire_on_commit=False,
        )
        self.Session = scoped_session(self.session_factory)

    def create_tables(self) -> None:
        if self.engine is not None:
            Base.metadata.create_all(bind=self.engine)

    def get_session(self) -> Session:
        if self.Session is None:
            raise RuntimeError("DatabaseManager has not been initialized.")
        return self.Session()

    def remove_session(self) -> None:
        if self.Session is not None:
            self.Session.remove()


db_manager = DatabaseManager()
