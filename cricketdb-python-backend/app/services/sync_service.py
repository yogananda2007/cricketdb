"""External cricket API synchronization service with resilient error handling."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.repositories.match_repository import MatchRepository, normalize_match_status
from app.repositories.schema_utils import safe_str
from app.schemas.match import SyncSummaryResponse

logger = logging.getLogger(__name__)


# Strictly non-live reference fixtures used ONLY when seed fallback is explicitly enabled/invoked.
# Never fabricates ongoing IPL or Border-Gavaskar Trophy matches as LIVE.
REFERENCE_SEED_FIXTURES: list[dict[str, Any]] = [
    {
        "external_id": "ref-icc-wc2011-final",
        "title": "India vs Sri Lanka, ICC Cricket World Cup 2011 Final",
        "format": "ODI",
        "tournament_name": "ICC Cricket World Cup 2011",
        "venue_name": "Wankhede Stadium",
        "venue_city": "Mumbai",
        "team1": {"name": "India", "short_name": "IND", "country": "India"},
        "team2": {"name": "Sri Lanka", "short_name": "SL", "country": "Sri Lanka"},
        "team1_score": "277/4 (48.2 ov)",
        "team2_score": "274/6 (50.0 ov)",
        "status": "COMPLETED",
        "status_text": "India won by 6 wickets",
        "result": "India won by 6 wickets",
        "match_date": "2011-04-02T09:00:00Z",
    },
    {
        "external_id": "ref-icc-t20wc2024-final",
        "title": "India vs South Africa, ICC Men's T20 World Cup 2024 Final",
        "format": "T20I",
        "tournament_name": "ICC Men's T20 World Cup 2024",
        "venue_name": "Kensington Oval",
        "venue_city": "Bridgetown",
        "team1": {"name": "India", "short_name": "IND", "country": "India"},
        "team2": {"name": "South Africa", "short_name": "SA", "country": "South Africa"},
        "team1_score": "176/7 (20.0 ov)",
        "team2_score": "169/8 (20.0 ov)",
        "status": "COMPLETED",
        "status_text": "India won by 7 runs",
        "result": "India won by 7 runs",
        "match_date": "2024-06-29T14:30:00Z",
    },
    {
        "external_id": "ref-upcoming-bilateral-demo",
        "title": "Australia vs England, Scheduled Test Fixture",
        "format": "TEST",
        "tournament_name": "International Test Series",
        "venue_name": "Melbourne Cricket Ground",
        "venue_city": "Melbourne",
        "team1": {"name": "Australia", "short_name": "AUS", "country": "Australia"},
        "team2": {"name": "England", "short_name": "ENG", "country": "England"},
        "team1_score": None,
        "team2_score": None,
        "status": "UPCOMING",
        "status_text": "Scheduled fixture",
        "result": None,
        "match_date": "2026-12-26T23:30:00Z",
    },
]


def _parse_datetime(raw: Any) -> datetime | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, datetime):
        return raw
    try:
        text_val = str(raw).strip()
        if text_val.endswith("Z"):
            text_val = text_val[:-1] + "+00:00"
        dt = datetime.fromisoformat(text_val)
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    except ValueError:
        return None


def _extract_cricapi_scores(
    score_items: list[dict[str, Any]] | None,
    team1_name: str,
    team2_name: str,
) -> tuple[str | None, str | None]:
    """Extract formatted team1/team2 score strings from CricAPI `score` array."""
    if not score_items:
        return None, None

    t1_parts: list[str] = []
    t2_parts: list[str] = []
    t1_lower = team1_name.lower()
    t2_lower = team2_name.lower()

    for idx, entry in enumerate(score_items):
        runs = entry.get("r")
        wkts = entry.get("w")
        overs = entry.get("o")
        raw_inning = str(entry.get("inning") or "").lower()
        if runs is None:
            continue
        formatted = f"{runs}/{wkts if wkts is not None else 0}"
        if overs is not None:
            formatted += f" ({overs} ov)"

        # CricAPI formats 2nd innings like "Kuwait,Jersey Inning 1"; take the last comma segment.
        inning_team = raw_inning.split(" inning")[0].split(",")[-1].strip()

        if inning_team and (inning_team == t1_lower or t1_lower in inning_team):
            t1_parts.append(formatted)
        elif inning_team and (inning_team == t2_lower or t2_lower in inning_team):
            t2_parts.append(formatted)
        elif idx % 2 == 0:
            t1_parts.append(formatted)
        else:
            t2_parts.append(formatted)

    return (
        " & ".join(t1_parts) if t1_parts else None,
        " & ".join(t2_parts) if t2_parts else None,
    )


class SyncService:
    """Synchronizes fixtures and live scores from an external cricket REST API."""

    def __init__(
        self,
        match_repo: MatchRepository | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.match_repo = match_repo or MatchRepository()
        self.settings = settings or get_settings()

    def _fetch_external_matches(self) -> tuple[list[dict[str, Any]], str | None]:
        """Call external cricket API with timeout & rate-limit handling.

        Returns `(items, error_status)` where `error_status` is None on success.
        """
        api_key = (self.settings.cricket_api_key or "").strip()
        base_url = (self.settings.cricket_api_base_url or "").strip().rstrip("/")
        if not api_key or not base_url:
            return [], "NO_API_KEY"

        url = f"{base_url}/currentMatches"
        try:
            with httpx.Client(
                timeout=self.settings.cricket_api_timeout_seconds
            ) as client:
                resp = client.get(url, params={"apikey": api_key, "offset": 0})
        except httpx.TimeoutException:
            logger.warning("External cricket API timed out at %s", url)
            return [], "TIMEOUT"
        except httpx.HTTPError as exc:
            logger.warning("External cricket API network error: %s", exc)
            return [], "API_ERROR"

        if resp.status_code == 429:
            logger.warning("External cricket API rate limit hit (HTTP 429)")
            return [], "RATE_LIMITED"
        if resp.status_code >= 400:
            logger.warning(
                "External cricket API returned HTTP %s", resp.status_code
            )
            return [], "API_ERROR"

        try:
            payload = resp.json()
        except ValueError:
            logger.warning("External cricket API returned invalid JSON")
            return [], "INVALID_RESPONSE"

        if isinstance(payload, dict) and payload.get("status") == "failure":
            reason = str(payload.get("reason") or "External API failure")
            if "limit" in reason.lower() or "hits" in reason.lower():
                return [], "RATE_LIMITED"
            logger.warning("External cricket API returned failure status: %s", reason)
            return [], "API_ERROR"

        if isinstance(payload, list):
            return payload, None
        if isinstance(payload, dict):
            data = payload.get("data") or payload.get("matches") or []
            if isinstance(data, list):
                return data, None
        return [], None

    def _normalize_external_item(self, item: dict[str, Any]) -> dict[str, Any] | None:
        """Convert CricAPI or generic match JSON object into internal upsert dict."""
        teams = item.get("teams") or []
        team_info = item.get("teamInfo") or []

        team1_name = (
            safe_str(teams[0])
            if len(teams) > 0
            else safe_str(item.get("team1Name") or item.get("team1"))
        )
        team2_name = (
            safe_str(teams[1])
            if len(teams) > 1
            else safe_str(item.get("team2Name") or item.get("team2"))
        )
        if not team1_name or not team2_name:
            return None

        def _find_team_info(target_name: str) -> dict[str, Any]:
            target = target_name.strip().lower()
            for info in team_info:
                if isinstance(info, dict) and str(info.get("name") or "").strip().lower() == target:
                    return info
            return {}

        t1_info = _find_team_info(team1_name)
        t2_info = _find_team_info(team2_name)

        t1_score, t2_score = _extract_cricapi_scores(
            item.get("score"), team1_name, team2_name
        )
        if not t1_score:
            t1_score = safe_str(item.get("team1Score"))
        if not t2_score:
            t2_score = safe_str(item.get("team2Score"))

        match_started = bool(item.get("matchStarted"))
        match_ended = bool(item.get("matchEnded"))
        raw_status = safe_str(item.get("matchStatus"))
        if not raw_status:
            if match_ended:
                raw_status = "COMPLETED"
            elif match_started:
                raw_status = "LIVE"
            else:
                raw_status = "UPCOMING"

        status_text = safe_str(item.get("status"))
        result_text = status_text if normalize_match_status(raw_status) == "COMPLETED" else None

        series_name = safe_str(item.get("seriesName") or item.get("tournamentName"))
        if not series_name:
            raw_title = str(item.get("name") or "")
            parts = [p.strip() for p in raw_title.split(",") if p.strip()]
            series_name = ", ".join(parts[2:]) if len(parts) >= 3 else "International Cricket"

        return {
            "external_id": safe_str(item.get("id") or item.get("externalId")),
            "title": safe_str(item.get("name") or item.get("title"))
            or f"{team1_name} vs {team2_name}",
            "format": safe_str(item.get("matchType") or item.get("format")),
            "tournament_external_id": safe_str(item.get("series_id")),
            "tournament_name": series_name,
            "venue_name": safe_str(item.get("venue")),
            "venue_city": safe_str(item.get("city")),
            "team1": {
                "name": team1_name,
                "short_name": safe_str(t1_info.get("shortname")),
                "logo_url": safe_str(t1_info.get("img")),
            },
            "team2": {
                "name": team2_name,
                "short_name": safe_str(t2_info.get("shortname")),
                "logo_url": safe_str(t2_info.get("img")),
            },
            "team1_score": t1_score,
            "team2_score": t2_score,
            "status": normalize_match_status(raw_status),
            "status_text": status_text,
            "result": result_text,
            "match_date": item.get("dateTimeGMT") or item.get("date"),
        }

    def _upsert_batch(
        self, db: Session, normalized_items: list[dict[str, Any]]
    ) -> tuple[int, int]:
        synced_count = 0
        updated_count = 0

        for entry in normalized_items:
            tourney_id = self.match_repo.upsert_tournament(
                db,
                name=entry.get("tournament_name") or "Cricket Series",
                external_id=entry.get("tournament_external_id"),
                format_name=entry.get("format"),
            )
            t1_data = entry["team1"]
            t2_data = entry["team2"]
            team1_id = self.match_repo.upsert_team(
                db,
                name=t1_data["name"],
                short_name=t1_data.get("short_name"),
                logo_url=t1_data.get("logo_url"),
                country=t1_data.get("country"),
            )
            team2_id = self.match_repo.upsert_team(
                db,
                name=t2_data["name"],
                short_name=t2_data.get("short_name"),
                logo_url=t2_data.get("logo_url"),
                country=t2_data.get("country"),
            )
            venue_id = self.match_repo.upsert_venue(
                db,
                name=entry.get("venue_name"),
                city=entry.get("venue_city"),
            )

            _, created = self.match_repo.upsert_match(
                db,
                external_id=entry.get("external_id"),
                title=entry["title"],
                match_format=entry.get("format"),
                tournament_id=tourney_id,
                venue_id=venue_id,
                venue_name=entry.get("venue_name"),
                team1_id=team1_id,
                team2_id=team2_id,
                team1_score=entry.get("team1_score"),
                team2_score=entry.get("team2_score"),
                status=entry["status"],
                status_text=entry.get("status_text"),
                result_text=entry.get("result"),
                match_date=_parse_datetime(entry.get("match_date")),
            )
            if created:
                synced_count += 1
            else:
                updated_count += 1

        db.commit()
        return synced_count, updated_count

    def sync_matches(
        self, db: Session, allow_fallback: bool = False
    ) -> SyncSummaryResponse:
        """Synchronize matches from external API with optional non-live seed fallback."""
        raw_items, error_status = self._fetch_external_matches()

        normalized: list[dict[str, Any]] = []
        for raw in raw_items:
            parsed = self._normalize_external_item(raw)
            if parsed is not None:
                normalized.append(parsed)

        if normalized:
            try:
                synced_count, updated_count = self._upsert_batch(db, normalized)
                return SyncSummaryResponse(
                    syncedCount=synced_count,
                    updatedCount=updated_count,
                    status="SUCCESS",
                    message=f"Synced {synced_count} new and updated {updated_count} matches from external API.",
                    source="external_api",
                )
            except SQLAlchemyError as exc:
                db.rollback()
                logger.error("Database upsert failed during external sync: %s", exc)
                return SyncSummaryResponse(
                    syncedCount=0,
                    updatedCount=0,
                    status="DB_ERROR",
                    message="Failed to persist synced matches to database.",
                    source="external_api",
                )

        should_seed = allow_fallback or self.settings.sync_seed_on_empty
        if should_seed:
            try:
                synced_count, updated_count = self._upsert_batch(
                    db, REFERENCE_SEED_FIXTURES
                )
                return SyncSummaryResponse(
                    syncedCount=synced_count,
                    updatedCount=updated_count,
                    status="FALLBACK_SEEDED",
                    message=(
                        "External API unavailable or empty; seeded non-live reference fixtures."
                    ),
                    source="seed_fallback",
                )
            except SQLAlchemyError as exc:
                db.rollback()
                logger.error("Seed fallback upsert failed: %s", exc)
                return SyncSummaryResponse(
                    syncedCount=0,
                    updatedCount=0,
                    status="DB_ERROR",
                    message="Seed fallback failed while writing to database.",
                    source="seed_fallback",
                )

        if error_status == "NO_API_KEY":
            return SyncSummaryResponse(
                syncedCount=0,
                updatedCount=0,
                status="SKIPPED",
                message="CRICKET_API_KEY is not configured; skipped external sync.",
                source="none",
            )
        if error_status in {"TIMEOUT", "RATE_LIMITED", "API_ERROR", "INVALID_RESPONSE"}:
            return SyncSummaryResponse(
                syncedCount=0,
                updatedCount=0,
                status=error_status,
                message=f"External cricket API sync ended with status {error_status}.",
                source="external_api",
            )

        return SyncSummaryResponse(
            syncedCount=0,
            updatedCount=0,
            status="EMPTY",
            message="External cricket API returned no matches.",
            source="external_api",
        )
