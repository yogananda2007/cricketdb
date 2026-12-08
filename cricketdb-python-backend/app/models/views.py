"""Read-only SQL view helpers for `vw_match_center` and `vw_player_career_stats`."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import schema_inspector

logger = logging.getLogger(__name__)

VIEW_MATCH_CENTER = "vw_match_center"
VIEW_PLAYER_CAREER_STATS = "vw_player_career_stats"


def fetch_match_center_view(db: Session) -> list[dict[str, Any]] | None:
    """Read rows from `vw_match_center` if the SQL view exists; otherwise return None."""
    if not schema_inspector.has_relation(db, VIEW_MATCH_CENTER):
        return None
    try:
        rows = db.execute(text(f"SELECT * FROM {VIEW_MATCH_CENTER}")).mappings().all()
        return [dict(row) for row in rows]
    except SQLAlchemyError as exc:
        logger.warning("Failed reading %s view; using table fallback: %s", VIEW_MATCH_CENTER, exc)
        return None


def fetch_player_career_stats_view(
    db: Session, player_id: int
) -> dict[str, Any] | None:
    """Read a player's career row from `vw_player_career_stats` if present."""
    if not schema_inspector.has_relation(db, VIEW_PLAYER_CAREER_STATS):
        return None

    id_col = schema_inspector.pick_column(
        db, VIEW_PLAYER_CAREER_STATS, "player_id", "id"
    )
    if not id_col:
        return None

    try:
        row = (
            db.execute(
                text(
                    f"SELECT * FROM {VIEW_PLAYER_CAREER_STATS} "
                    f"WHERE {id_col} = :player_id LIMIT 1"
                ),
                {"player_id": player_id},
            )
            .mappings()
            .first()
        )
        return dict(row) if row is not None else None
    except SQLAlchemyError as exc:
        logger.warning(
            "Failed reading %s view; using scorecard computation fallback: %s",
            VIEW_PLAYER_CAREER_STATS,
            exc,
        )
        return None
