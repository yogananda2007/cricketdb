"""Repository for player profiles and career scorecard aggregation."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.database import schema_inspector
from app.models.views import fetch_player_career_stats_view
from app.repositories.schema_utils import pick_value, safe_fetch_all, safe_int


class PlayerRepository:
    """Data access layer for player bio, SQL career stats view, and scorecard rows."""

    def get_player_by_id(self, db: Session, player_id: int) -> dict[str, Any] | None:
        """Fetch a player row by ID."""
        if not schema_inspector.has_relation(db, "players"):
            return None
        id_col = schema_inspector.pick_column(db, "players", "id", "player_id")
        if not id_col:
            return None
        rows = safe_fetch_all(
            db,
            "players",
            where_clause=f"{id_col} = :player_id",
            params={"player_id": player_id},
            limit=1,
        )
        return rows[0] if rows else None

    def get_team_by_id(self, db: Session, team_id: int) -> dict[str, Any] | None:
        """Fetch a player's team row by team ID."""
        if not team_id or not schema_inspector.has_relation(db, "teams"):
            return None
        id_col = schema_inspector.pick_column(db, "teams", "id", "team_id") or "id"
        rows = safe_fetch_all(
            db,
            "teams",
            where_clause=f"{id_col} = :team_id",
            params={"team_id": team_id},
            limit=1,
        )
        return rows[0] if rows else None

    def get_career_view_stats(
        self, db: Session, player_id: int
    ) -> dict[str, Any] | None:
        """Read pre-aggregated career stats from `vw_player_career_stats` if available."""
        return fetch_player_career_stats_view(db, player_id)

    def get_batting_rows(self, db: Session, player_id: int) -> list[dict[str, Any]]:
        """Fetch all batting_scorecard rows for a player."""
        if not schema_inspector.has_relation(db, "batting_scorecard"):
            return []
        pid_col = schema_inspector.pick_column(
            db, "batting_scorecard", "player_id", "batsman_id"
        )
        if not pid_col:
            return []
        return safe_fetch_all(
            db,
            "batting_scorecard",
            where_clause=f"{pid_col} = :player_id",
            params={"player_id": player_id},
        )

    def get_bowling_rows(self, db: Session, player_id: int) -> list[dict[str, Any]]:
        """Fetch all bowling_scorecard rows for a player."""
        if not schema_inspector.has_relation(db, "bowling_scorecard"):
            return []
        pid_col = schema_inspector.pick_column(
            db, "bowling_scorecard", "player_id", "bowler_id"
        )
        if not pid_col:
            return []
        return safe_fetch_all(
            db,
            "bowling_scorecard",
            where_clause=f"{pid_col} = :player_id",
            params={"player_id": player_id},
        )

    def get_innings_match_map(
        self, db: Session, innings_ids: list[int]
    ) -> dict[int, int]:
        """Resolve innings_id -> match_id when scorecard rows omit match_id."""
        if not innings_ids or not schema_inspector.has_relation(db, "innings"):
            return {}
        id_col = schema_inspector.pick_column(db, "innings", "id", "innings_id") or "id"
        match_col = schema_inspector.pick_column(db, "innings", "match_id")
        if not match_col:
            return {}
        placeholders = ", ".join(f":i_{idx}" for idx in range(len(innings_ids)))
        params = {f"i_{idx}": iid for idx, iid in enumerate(innings_ids)}
        rows = safe_fetch_all(
            db,
            "innings",
            where_clause=f"{id_col} IN ({placeholders})",
            params=params,
        )
        mapping: dict[int, int] = {}
        for row in rows:
            iid = safe_int(pick_value(row, "id", "innings_id"), 0)
            mid = safe_int(pick_value(row, "match_id"), 0)
            if iid > 0 and mid > 0:
                mapping[iid] = mid
        return mapping
