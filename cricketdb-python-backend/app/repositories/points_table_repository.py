"""Repository for tournament points table standings."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.database import schema_inspector
from app.repositories.schema_utils import safe_fetch_all


class PointsTableRepository:
    """Data access layer for tournament standings ordered by points and NRR."""

    def list_entries(
        self, db: Session, tournament_id: int | None = None
    ) -> list[dict[str, Any]]:
        """Fetch raw points_table rows, optionally filtered by tournament_id."""
        if not schema_inspector.has_relation(db, "points_table"):
            return []

        where_clause: str | None = None
        params: dict[str, Any] = {}
        if tournament_id is not None:
            t_col = schema_inspector.pick_column(
                db, "points_table", "tournament_id", "series_id"
            )
            if t_col:
                where_clause = f"{t_col} = :tournament_id"
                params["tournament_id"] = tournament_id

        cols = schema_inspector.get_columns(db, "points_table")
        order_parts: list[str] = []
        pts_col = "points" if "points" in cols else ("pts" if "pts" in cols else None)
        nrr_col = (
            "nrr" if "nrr" in cols else ("net_run_rate" if "net_run_rate" in cols else None)
        )
        if pts_col:
            order_parts.append(f"{pts_col} DESC")
        if nrr_col:
            order_parts.append(f"{nrr_col} DESC")
        if "won" in cols:
            order_parts.append("won DESC")

        return safe_fetch_all(
            db,
            "points_table",
            where_clause=where_clause,
            params=params,
            order_by=", ".join(order_parts) if order_parts else None,
        )
