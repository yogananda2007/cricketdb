"""FastAPI application entrypoint, CORS, health checks, startup sync, and routers."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from typing import Any

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import (
    Base,
    SessionLocal,
    check_database_health,
    engine,
    get_db,
    schema_inspector,
)
from app.routers import matches, players, points_table
from app.services.sync_service import SyncService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def _periodic_sync_loop(interval_seconds: int) -> None:
    """Background sync loop running every `interval_seconds` when startup sync is enabled."""
    sync_service = SyncService()
    while True:
        await asyncio.sleep(interval_seconds)
        db = SessionLocal()
        try:
            summary = await asyncio.to_thread(sync_service.sync_matches, db, False)
            logger.info("Periodic sync finished: %s", summary.model_dump())
        except Exception as exc:  # pragma: no cover - defensive guard
            logger.warning("Periodic sync error: %s", exc)
        finally:
            db.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Manage startup schema inspection, optional sync, and clean shutdown."""
    settings = get_settings()

    if settings.auto_create_tables:
        try:
            Base.metadata.create_all(bind=engine)
            schema_inspector.invalidate(engine)
        except SQLAlchemyError as exc:
            logger.warning("Auto table creation skipped due to DB error: %s", exc)

    # Warm schema cache safely without failing startup on transient DB errors
    try:
        has_matches = schema_inspector.has_relation(engine, "matches")
        logger.info("Schema inspection completed (matches table present=%s)", has_matches)
    except Exception as exc:  # pragma: no cover - defensive guard
        logger.warning("Initial schema inspection skipped: %s", exc)

    sync_task: asyncio.Task[Any] | None = None
    if settings.startup_sync_enabled:
        db = SessionLocal()
        try:
            summary = await asyncio.to_thread(SyncService().sync_matches, db, False)
            logger.info("Startup sync completed: %s", summary.model_dump())
        except Exception as exc:
            logger.warning("Startup sync failed safely: %s", exc)
        finally:
            db.close()

        if settings.sync_interval_seconds > 0:
            sync_task = asyncio.create_task(
                _periodic_sync_loop(settings.sync_interval_seconds)
            )

    try:
        yield
    finally:
        if sync_task is not None:
            sync_task.cancel()
            with suppress(asyncio.CancelledError):
                await sync_task
        engine.dispose()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "CricketDB REST API powered by FastAPI, SQLAlchemy 2.0, Pydantic v2, "
            "and PyMySQL for MySQL 8.0."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["Health"])
    @app.get("/api/health", tags=["Health"])
    def health_check(db: Session = Depends(get_db)) -> dict[str, Any]:
        """Return application and MySQL database connectivity health status."""
        db_ok = check_database_health(db)
        return {
            "status": "UP",
            "database": "UP" if db_ok else "DOWN",
            "version": settings.app_version,
        }

    app.include_router(matches.router, prefix="/api")
    app.include_router(players.router, prefix="/api")
    app.include_router(points_table.router, prefix="/api")

    return app


app = create_app()
