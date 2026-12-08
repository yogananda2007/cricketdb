"""Repository for matches, teams, venues, tournaments, innings, scorecards, and commentary."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import schema_inspector
from app.repositories.schema_utils import (
    filter_existing_columns,
    pick_value,
    safe_fetch_all,
    safe_int,
    safe_str,
)

logger = logging.getLogger(__name__)


def normalize_match_status(raw_status: str | None) -> str:
    """Normalize diverse status strings into LIVE, UPCOMING, or COMPLETED."""
    if not raw_status:
        return "UPCOMING"
    upper = raw_status.strip().upper()
    if upper in {
        "LIVE",
        "IN_PROGRESS",
        "IN PROGRESS",
        "STARTED",
        "PLAYING",
        "STUMPS",
        "TEA",
        "LUNCH",
        "BREAK",
        "INNINGS BREAK",
        "RAIN DELAY",
    } or "LIVE" in upper:
        return "LIVE"
    if upper in {
        "COMPLETED",
        "FINISHED",
        "RESULT",
        "ENDED",
        "FINAL",
        "ABANDONED",
        "NO RESULT",
        "NO_RESULT",
        "CANCELLED",
        "DRAWN",
        "TIED",
    }:
        return "COMPLETED"
    if upper in {"UPCOMING", "SCHEDULED", "FIXTURE", "NOT_STARTED", "NOT STARTED", "NS"}:
        return "UPCOMING"
    return upper


class MatchRepository:
    """Data access layer for match center queries, atomic counters, and upserts."""

    def get_teams_map(self, db: Session) -> dict[int, dict[str, Any]]:
        """Return mapping of team_id -> team row dictionary."""
        rows = safe_fetch_all(db, "teams")
        result: dict[int, dict[str, Any]] = {}
        for row in rows:
            tid = safe_int(pick_value(row, "id", "team_id"), 0)
            if tid > 0:
                result[tid] = row
        return result

    def get_venues_map(self, db: Session) -> dict[int, dict[str, Any]]:
        """Return mapping of venue_id -> venue row dictionary."""
        rows = safe_fetch_all(db, "venues")
        result: dict[int, dict[str, Any]] = {}
        for row in rows:
            vid = safe_int(pick_value(row, "id", "venue_id"), 0)
            if vid > 0:
                result[vid] = row
        return result

    def get_tournaments_map(self, db: Session) -> dict[int, dict[str, Any]]:
        """Return mapping of tournament_id -> tournament/series row dictionary."""
        table = schema_inspector.resolve_table(db, "tournaments", "series")
        if not table:
            return {}
        rows = safe_fetch_all(db, table)
        result: dict[int, dict[str, Any]] = {}
        for row in rows:
            tid = safe_int(pick_value(row, "id", "tournament_id", "series_id"), 0)
            if tid > 0:
                result[tid] = row
        return result

    def get_players_map(self, db: Session) -> dict[int, dict[str, Any]]:
        """Return mapping of player_id -> player row dictionary."""
        rows = safe_fetch_all(db, "players")
        result: dict[int, dict[str, Any]] = {}
        for row in rows:
            pid = safe_int(pick_value(row, "id", "player_id"), 0)
            if pid > 0:
                result[pid] = row
        return result

    def list_raw_matches(self, db: Session) -> list[dict[str, Any]]:
        """Fetch raw match rows from `matches` (and supplement from `vw_match_center` if present)."""
        matches = safe_fetch_all(db, "matches")
        if matches:
            return matches
        # Fallback if only the SQL view exists in a read-only database
        return safe_fetch_all(db, "vw_match_center")

    def get_raw_match_by_id(self, db: Session, match_id: int) -> dict[str, Any] | None:
        """Fetch a single match row by primary key id."""
        if schema_inspector.has_relation(db, "matches"):
            id_col = schema_inspector.pick_column(db, "matches", "id", "match_id")
            if id_col:
                rows = safe_fetch_all(
                    db,
                    "matches",
                    where_clause=f"{id_col} = :match_id",
                    params={"match_id": match_id},
                    limit=1,
                )
                if rows:
                    return rows[0]

        if schema_inspector.has_relation(db, "vw_match_center"):
            id_col = schema_inspector.pick_column(
                db, "vw_match_center", "id", "match_id"
            )
            if id_col:
                rows = safe_fetch_all(
                    db,
                    "vw_match_center",
                    where_clause=f"{id_col} = :match_id",
                    params={"match_id": match_id},
                    limit=1,
                )
                if rows:
                    return rows[0]
        return None

    def get_innings_for_matches(
        self, db: Session, match_ids: list[int]
    ) -> dict[int, list[dict[str, Any]]]:
        """Fetch innings rows grouped by match_id for one or more matches."""
        if not match_ids or not schema_inspector.has_relation(db, "innings"):
            return {}
        match_col = schema_inspector.pick_column(db, "innings", "match_id")
        if not match_col:
            return {}

        placeholders = ", ".join(f":m_{idx}" for idx in range(len(match_ids)))
        params = {f"m_{idx}": mid for idx, mid in enumerate(match_ids)}

        order_col = schema_inspector.pick_column(
            db, "innings", "innings_number", "inning_number", "id"
        )
        rows = safe_fetch_all(
            db,
            "innings",
            where_clause=f"{match_col} IN ({placeholders})",
            params=params,
            order_by=f"{order_col} ASC" if order_col else None,
        )

        grouped: dict[int, list[dict[str, Any]]] = {}
        for row in rows:
            mid = safe_int(pick_value(row, "match_id"), 0)
            if mid > 0:
                grouped.setdefault(mid, []).append(row)
        return grouped

    def get_batting_scorecard_rows(
        self, db: Session, match_id: int, innings_ids: list[int]
    ) -> list[dict[str, Any]]:
        """Fetch batting scorecard rows for a match or its innings."""
        if not schema_inspector.has_relation(db, "batting_scorecard"):
            return []

        match_col = schema_inspector.pick_column(db, "batting_scorecard", "match_id")
        inn_col = schema_inspector.pick_column(
            db, "batting_scorecard", "innings_id", "inning_id"
        )
        order_col = schema_inspector.pick_column(
            db, "batting_scorecard", "batting_order", "order_no", "id"
        )
        order_sql = f"{order_col} ASC" if order_col else None

        if inn_col and innings_ids:
            placeholders = ", ".join(f":i_{idx}" for idx in range(len(innings_ids)))
            params: dict[str, Any] = {
                f"i_{idx}": iid for idx, iid in enumerate(innings_ids)
            }
            where = f"{inn_col} IN ({placeholders})"
            if match_col:
                where = f"({where} OR {match_col} = :match_id)"
                params["match_id"] = match_id
            return safe_fetch_all(
                db,
                "batting_scorecard",
                where_clause=where,
                params=params,
                order_by=order_sql,
            )

        if match_col:
            return safe_fetch_all(
                db,
                "batting_scorecard",
                where_clause=f"{match_col} = :match_id",
                params={"match_id": match_id},
                order_by=order_sql,
            )
        return []

    def get_bowling_scorecard_rows(
        self, db: Session, match_id: int, innings_ids: list[int]
    ) -> list[dict[str, Any]]:
        """Fetch bowling scorecard rows for a match or its innings."""
        if not schema_inspector.has_relation(db, "bowling_scorecard"):
            return []

        match_col = schema_inspector.pick_column(db, "bowling_scorecard", "match_id")
        inn_col = schema_inspector.pick_column(
            db, "bowling_scorecard", "innings_id", "inning_id"
        )
        order_col = schema_inspector.pick_column(
            db, "bowling_scorecard", "bowling_order", "order_no", "id"
        )
        order_sql = f"{order_col} ASC" if order_col else None

        if inn_col and innings_ids:
            placeholders = ", ".join(f":i_{idx}" for idx in range(len(innings_ids)))
            params: dict[str, Any] = {
                f"i_{idx}": iid for idx, iid in enumerate(innings_ids)
            }
            where = f"{inn_col} IN ({placeholders})"
            if match_col:
                where = f"({where} OR {match_col} = :match_id)"
                params["match_id"] = match_id
            return safe_fetch_all(
                db,
                "bowling_scorecard",
                where_clause=where,
                params=params,
                order_by=order_sql,
            )

        if match_col:
            return safe_fetch_all(
                db,
                "bowling_scorecard",
                where_clause=f"{match_col} = :match_id",
                params={"match_id": match_id},
                order_by=order_sql,
            )
        return []

    def get_recent_balls(
        self, db: Session, match_id: int, limit: int = 30
    ) -> list[dict[str, Any]]:
        """Fetch most recent ball-by-ball commentary entries for a match."""
        if not schema_inspector.has_relation(db, "ball_by_ball"):
            return []

        match_col = schema_inspector.pick_column(db, "ball_by_ball", "match_id")
        if not match_col:
            return []

        cols = schema_inspector.get_columns(db, "ball_by_ball")
        order_parts: list[str] = []
        for col in ("innings_number", "over_number", "ball_number", "id"):
            if col in cols:
                order_parts.append(f"{col} DESC")
        order_sql = ", ".join(order_parts) if order_parts else None

        return safe_fetch_all(
            db,
            "ball_by_ball",
            where_clause=f"{match_col} = :match_id",
            params={"match_id": match_id},
            order_by=order_sql,
            limit=limit,
        )

    def increment_view_count(self, db: Session, match_id: int) -> int | None:
        """Atomically increment view_count in MySQL and return the updated value."""
        if not schema_inspector.has_relation(db, "matches"):
            return None

        id_col = schema_inspector.pick_column(db, "matches", "id", "match_id") or "id"
        view_col = (
            schema_inspector.pick_column(db, "matches", "view_count", "views")
            or "view_count"
        )

        # Verify match exists before updating
        existing = safe_fetch_all(
            db,
            "matches",
            where_clause=f"{id_col} = :id",
            params={"id": match_id},
            limit=1,
        )
        if not existing:
            return None

        try:
            db.execute(
                text(
                    f"UPDATE matches SET {view_col} = COALESCE({view_col}, 0) + 1 "
                    f"WHERE {id_col} = :id"
                ),
                {"id": match_id},
            )
            db.commit()
            updated = db.execute(
                text(f"SELECT COALESCE({view_col}, 0) AS vc FROM matches WHERE {id_col} = :id"),
                {"id": match_id},
            ).mappings().first()
            return safe_int(updated["vc"] if updated else 0, 0)
        except SQLAlchemyError as exc:
            db.rollback()
            logger.error("Failed to increment view_count for match %s: %s", match_id, exc)
            raise

    def upsert_tournament(
        self,
        db: Session,
        name: str,
        external_id: str | None = None,
        short_name: str | None = None,
        format_name: str | None = None,
    ) -> int | None:
        """Idempotently upsert a tournament and return its ID."""
        table = schema_inspector.resolve_table(db, "tournaments", "series")
        if not table or not name:
            return None

        existing = None
        if external_id and schema_inspector.pick_column(db, table, "external_id"):
            rows = safe_fetch_all(
                db,
                table,
                where_clause="external_id = :ext_id",
                params={"ext_id": external_id},
                limit=1,
            )
            existing = rows[0] if rows else None

        if not existing:
            rows = safe_fetch_all(
                db,
                table,
                where_clause="LOWER(name) = LOWER(:name)",
                params={"name": name.strip()},
                limit=1,
            )
            existing = rows[0] if rows else None

        if existing:
            return safe_int(pick_value(existing, "id", "tournament_id", "series_id"))

        payload = filter_existing_columns(
            db,
            table,
            {
                "external_id": external_id,
                "name": name.strip(),
                "short_name": short_name or name[:30].strip(),
                "format": format_name,
                "is_active": True,
            },
        )
        cols_sql = ", ".join(payload.keys())
        vals_sql = ", ".join(f":{k}" for k in payload.keys())
        result = db.execute(
            text(f"INSERT INTO {table} ({cols_sql}) VALUES ({vals_sql})"), payload
        )
        db.flush()
        return safe_int(result.lastrowid)

    def upsert_team(
        self,
        db: Session,
        name: str,
        short_name: str | None = None,
        external_id: str | None = None,
        logo_url: str | None = None,
        country: str | None = None,
    ) -> int:
        """Idempotently upsert a team and return its ID."""
        clean_name = name.strip()
        code = (short_name or clean_name[:3]).strip().upper()[:20]

        existing = None
        if external_id and schema_inspector.pick_column(db, "teams", "external_id"):
            rows = safe_fetch_all(
                db,
                "teams",
                where_clause="external_id = :ext_id",
                params={"ext_id": external_id},
                limit=1,
            )
            existing = rows[0] if rows else None

        if not existing:
            rows = safe_fetch_all(
                db,
                "teams",
                where_clause="LOWER(name) = LOWER(:name)",
                params={"name": clean_name},
                limit=1,
            )
            existing = rows[0] if rows else None

        if existing:
            team_id = safe_int(pick_value(existing, "id", "team_id"))
            updates = filter_existing_columns(
                db,
                "teams",
                {
                    k: v
                    for k, v in {
                        "external_id": external_id
                        if not pick_value(existing, "external_id")
                        else None,
                        "short_name": code
                        if not pick_value(existing, "short_name")
                        else None,
                        "code": code if not pick_value(existing, "code") else None,
                        "logo_url": logo_url
                        if logo_url and not pick_value(existing, "logo_url")
                        else None,
                    }.items()
                    if v is not None
                },
            )
            if updates:
                set_sql = ", ".join(f"{k} = :{k}" for k in updates.keys())
                updates["id"] = team_id
                db.execute(
                    text(f"UPDATE teams SET {set_sql} WHERE id = :id"), updates
                )
            return team_id

        payload = filter_existing_columns(
            db,
            "teams",
            {
                "external_id": external_id,
                "name": clean_name,
                "short_name": code,
                "code": code,
                "country": country,
                "logo_url": logo_url,
            },
        )
        cols_sql = ", ".join(payload.keys())
        vals_sql = ", ".join(f":{k}" for k in payload.keys())
        result = db.execute(
            text(f"INSERT INTO teams ({cols_sql}) VALUES ({vals_sql})"), payload
        )
        db.flush()
        return safe_int(result.lastrowid)

    def upsert_venue(
        self,
        db: Session,
        name: str | None,
        city: str | None = None,
        country: str | None = None,
    ) -> int | None:
        """Idempotently upsert a venue if name is provided."""
        clean_name = safe_str(name)
        if not clean_name or not schema_inspector.has_relation(db, "venues"):
            return None

        rows = safe_fetch_all(
            db,
            "venues",
            where_clause="LOWER(name) = LOWER(:name)",
            params={"name": clean_name},
            limit=1,
        )
        if rows:
            return safe_int(pick_value(rows[0], "id", "venue_id"))

        payload = filter_existing_columns(
            db,
            "venues",
            {
                "name": clean_name,
                "city": city,
                "country": country,
            },
        )
        cols_sql = ", ".join(payload.keys())
        vals_sql = ", ".join(f":{k}" for k in payload.keys())
        result = db.execute(
            text(f"INSERT INTO venues ({cols_sql}) VALUES ({vals_sql})"), payload
        )
        db.flush()
        return safe_int(result.lastrowid)

    def upsert_match(
        self,
        db: Session,
        *,
        external_id: str | None,
        title: str,
        match_format: str | None,
        tournament_id: int | None,
        venue_id: int | None,
        venue_name: str | None,
        team1_id: int,
        team2_id: int,
        team1_score: str | None,
        team2_score: str | None,
        status: str,
        status_text: str | None,
        result_text: str | None,
        match_date: datetime | None,
    ) -> tuple[int, bool]:
        """Idempotently insert or update a match; returns `(match_id, created)`."""
        existing = None
        if external_id and schema_inspector.pick_column(db, "matches", "external_id"):
            rows = safe_fetch_all(
                db,
                "matches",
                where_clause="external_id = :ext_id",
                params={"ext_id": external_id},
                limit=1,
            )
            existing = rows[0] if rows else None

        if not existing and match_date is not None:
            rows = safe_fetch_all(
                db,
                "matches",
                where_clause=(
                    "team1_id = :t1 AND team2_id = :t2 AND DATE(match_date) = DATE(:mdate)"
                ),
                params={"t1": team1_id, "t2": team2_id, "mdate": match_date},
                limit=1,
            )
            existing = rows[0] if rows else None

        if not existing and title:
            rows = safe_fetch_all(
                db,
                "matches",
                where_clause="LOWER(title) = LOWER(:title) AND team1_id = :t1 AND team2_id = :t2",
                params={"title": title, "t1": team1_id, "t2": team2_id},
                limit=1,
            )
            existing = rows[0] if rows else None

        normalized_status = normalize_match_status(status)

        if existing:
            match_id = safe_int(pick_value(existing, "id", "match_id"))
            updates = filter_existing_columns(
                db,
                "matches",
                {
                    k: v
                    for k, v in {
                        "external_id": external_id,
                        "title": title,
                        "format": match_format,
                        "tournament_id": tournament_id,
                        "venue_id": venue_id,
                        "venue_name": venue_name,
                        "team1_score": team1_score,
                        "team2_score": team2_score,
                        "status": normalized_status,
                        "status_text": status_text,
                        "result": result_text,
                        "match_date": match_date,
                    }.items()
                    if v is not None
                },
            )
            if updates:
                set_sql = ", ".join(f"{k} = :{k}" for k in updates.keys())
                updates["id"] = match_id
                db.execute(
                    text(f"UPDATE matches SET {set_sql} WHERE id = :id"), updates
                )
            return match_id, False

        payload = filter_existing_columns(
            db,
            "matches",
            {
                "external_id": external_id,
                "title": title,
                "format": match_format,
                "tournament_id": tournament_id,
                "venue_id": venue_id,
                "venue_name": venue_name,
                "team1_id": team1_id,
                "team2_id": team2_id,
                "team1_score": team1_score,
                "team2_score": team2_score,
                "status": normalized_status,
                "status_text": status_text,
                "result": result_text,
                "match_date": match_date,
                "view_count": 0,
            },
        )
        cols_sql = ", ".join(payload.keys())
        vals_sql = ", ".join(f":{k}" for k in payload.keys())
        res = db.execute(
            text(f"INSERT INTO matches ({cols_sql}) VALUES ({vals_sql})"), payload
        )
        db.flush()
        return safe_int(res.lastrowid), True
