"""SQLAlchemy 2.0 database engine, session management, and defensive schema inspection."""

from __future__ import annotations

import logging
import threading
from collections.abc import Generator
from typing import Any

from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Declarative base for all CricketDB SQLAlchemy 2.0 ORM models."""


def build_engine(database_url: str | None = None, echo: bool | None = None) -> Engine:
    """Create a configured SQLAlchemy engine for MySQL 8.0 (or SQLite for tests)."""
    settings = get_settings()
    url = database_url or settings.database_url
    echo_flag = settings.db_echo if echo is None else echo

    if url.startswith("sqlite"):
        connect_args: dict[str, Any] = {"check_same_thread": False}
        kwargs: dict[str, Any] = {
            "connect_args": connect_args,
            "echo": echo_flag,
        }
        if ":memory:" in url:
            kwargs["poolclass"] = StaticPool
        return create_engine(url, **kwargs)

    return create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=settings.db_pool_recycle,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        echo=echo_flag,
    )


engine = build_engine()
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that provides a scoped database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class SchemaInspector:
    """Thread-safe inspector caching existing MySQL tables, views, and columns.

    Prevents startup or query crashes when an existing `cricketdb` schema has
    optional tables/views omitted or uses minor column naming variations.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._cache: dict[int, dict[str, Any]] = {}

    def invalidate(self, bind: Engine | None = None) -> None:
        """Clear cached metadata for a bind or all binds."""
        with self._lock:
            if bind is None:
                self._cache.clear()
            else:
                self._cache.pop(id(bind), None)

    def _get_bind_cache(self, bind: Engine) -> dict[str, Any]:
        key = id(bind)
        with self._lock:
            if key in self._cache:
                return self._cache[key]

        tables: set[str] = set()
        views: set[str] = set()
        columns: dict[str, set[str]] = {}

        try:
            inspector = inspect(bind)
            tables = {t.lower() for t in inspector.get_table_names()}
            try:
                views = {v.lower() for v in inspector.get_view_names()}
            except (NotImplementedError, SQLAlchemyError):
                views = set()

            for name in tables | views:
                try:
                    cols = inspector.get_columns(name)
                    columns[name] = {str(col["name"]).lower() for col in cols}
                except SQLAlchemyError:
                    columns[name] = set()
        except SQLAlchemyError as exc:
            logger.warning("Schema inspection failed; falling back gracefully: %s", exc)

        entry = {"tables": tables, "views": views, "columns": columns}
        with self._lock:
            self._cache[key] = entry
        return entry

    @staticmethod
    def _extract_engine(session_or_engine: Session | Engine) -> Engine:
        if isinstance(session_or_engine, Engine):
            return session_or_engine
        bind = session_or_engine.get_bind()
        if isinstance(bind, Engine):
            return bind
        return bind.engine

    def has_table(self, db: Session | Engine, table_name: str) -> bool:
        """Return True if the table exists in the connected database."""
        bind = self._extract_engine(db)
        cache = self._get_bind_cache(bind)
        return table_name.lower() in cache["tables"]

    def has_view(self, db: Session | Engine, view_name: str) -> bool:
        """Return True if the SQL view exists in the connected database."""
        bind = self._extract_engine(db)
        cache = self._get_bind_cache(bind)
        return view_name.lower() in cache["views"]

    def has_relation(self, db: Session | Engine, name: str) -> bool:
        """Return True if either a table or view with `name` exists."""
        return self.has_table(db, name) or self.has_view(db, name)

    def resolve_table(self, db: Session | Engine, *candidates: str) -> str | None:
        """Return the first candidate table or view name that exists."""
        for candidate in candidates:
            if self.has_relation(db, candidate):
                return candidate
        return None

    def get_columns(self, db: Session | Engine, relation_name: str) -> set[str]:
        """Return lowercase column names for a table or view, or empty set if missing."""
        bind = self._extract_engine(db)
        cache = self._get_bind_cache(bind)
        name_lower = relation_name.lower()
        if name_lower not in cache["columns"]:
            try:
                inspector = inspect(bind)
                cols = inspector.get_columns(relation_name)
                col_set = {str(col["name"]).lower() for col in cols}
                with self._lock:
                    cache["columns"][name_lower] = col_set
            except SQLAlchemyError:
                return set()
        return cache["columns"].get(name_lower, set())

    def pick_column(
        self, db: Session | Engine, relation_name: str, *candidates: str
    ) -> str | None:
        """Return the first candidate column name present on `relation_name`."""
        cols = self.get_columns(db, relation_name)
        for candidate in candidates:
            if candidate.lower() in cols:
                return candidate
        return None


schema_inspector = SchemaInspector()


def check_database_health(db: Session) -> bool:
    """Verify database connectivity using a lightweight SELECT 1 query."""
    try:
        db.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError as exc:
        logger.error("Database health check failed: %s", exc)
        return False
