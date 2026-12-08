"""Business logic for match listing, details aggregation, views, and points table."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import HTTPException, status as http_status
from sqlalchemy.orm import Session

from app.repositories.match_repository import MatchRepository, normalize_match_status
from app.repositories.points_table_repository import PointsTableRepository
from app.repositories.schema_utils import (
    format_overs_str,
    overs_to_decimal_balls,
    pick_value,
    safe_bool,
    safe_float,
    safe_int,
    safe_str,
)
from app.schemas.match import (
    BallByBallItem,
    BattingScorecardItem,
    BowlingScorecardItem,
    InningsDetailResponse,
    MatchDetailsResponse,
    MatchSummaryResponse,
    MatchViewResponse,
)
from app.schemas.points_table import PointsTableEntryResponse
from app.services.ticket_service import build_ticket_search_url


def _format_innings_score_text(innings_row: dict[str, Any]) -> str:
    """Format a single innings row into '185/4 (18.2 ov)' or '312 all out'."""
    runs = safe_int(pick_value(innings_row, "total_runs", "runs", "score"), 0)
    wickets = safe_int(pick_value(innings_row, "wickets", "wkts"), 0)
    overs_raw = pick_value(innings_row, "overs", "overs_bowled")
    overs_str = format_overs_str(overs_raw)
    if overs_raw is not None and overs_str != "0.0":
        return f"{runs}/{wickets} ({overs_str} ov)"
    return f"{runs}/{wickets}"


def _derive_team_code(team_row: dict[str, Any] | None, fallback_name: str) -> str:
    """Resolve short team code from team row or derive 3-letter abbreviation."""
    code = safe_str(
        pick_value(team_row, "short_name", "code", "team_code", "abbreviation")
    )
    if code:
        return code.upper()
    words = [w for w in fallback_name.split() if w]
    if len(words) >= 2:
        return "".join(w[0] for w in words[:3]).upper()
    return fallback_name[:3].upper() if fallback_name else "TBD"


class MatchService:
    """Service layer orchestrating match center operations and points table standings."""

    def __init__(
        self,
        match_repo: MatchRepository | None = None,
        points_repo: PointsTableRepository | None = None,
    ) -> None:
        self.match_repo = match_repo or MatchRepository()
        self.points_repo = points_repo or PointsTableRepository()

    def _build_match_summary(
        self,
        row: dict[str, Any],
        teams_map: dict[int, dict[str, Any]],
        venues_map: dict[int, dict[str, Any]],
        tournaments_map: dict[int, dict[str, Any]],
        innings_list: list[dict[str, Any]],
    ) -> MatchSummaryResponse:
        match_id = safe_int(pick_value(row, "id", "match_id"))
        team1_id = safe_int(pick_value(row, "team1_id", "home_team_id", "team_1_id"), 0) or None
        team2_id = safe_int(pick_value(row, "team2_id", "away_team_id", "team_2_id"), 0) or None
        venue_id = safe_int(pick_value(row, "venue_id"), 0) or None
        tournament_id = (
            safe_int(pick_value(row, "tournament_id", "series_id"), 0) or None
        )

        team1_row = teams_map.get(team1_id) if team1_id else None
        team2_row = teams_map.get(team2_id) if team2_id else None
        venue_row = venues_map.get(venue_id) if venue_id else None
        tournament_row = tournaments_map.get(tournament_id) if tournament_id else None

        team1_name = (
            safe_str(pick_value(team1_row, "name", "team_name"))
            or safe_str(pick_value(row, "team1_name", "home_team_name"))
            or "TBD"
        )
        team2_name = (
            safe_str(pick_value(team2_row, "name", "team_name"))
            or safe_str(pick_value(row, "team2_name", "away_team_name"))
            or "TBD"
        )
        team1_code = (
            safe_str(pick_value(row, "team1_code", "team1_short_name"))
            or _derive_team_code(team1_row, team1_name)
        )
        team2_code = (
            safe_str(pick_value(row, "team2_code", "team2_short_name"))
            or _derive_team_code(team2_row, team2_name)
        )

        tournament_name = (
            safe_str(pick_value(tournament_row, "name", "title", "series_name"))
            or safe_str(pick_value(row, "tournament_name", "series_name"))
        )

        venue_name = (
            safe_str(pick_value(row, "venue_name", "venue"))
            or safe_str(pick_value(venue_row, "name", "stadium_name"))
        )
        venue_city = safe_str(pick_value(row, "venue_city")) or safe_str(
            pick_value(venue_row, "city")
        )
        if venue_name and venue_city and venue_city.lower() not in venue_name.lower():
            venue_display = f"{venue_name}, {venue_city}"
        else:
            venue_display = venue_name

        # Direct scores first; otherwise build formatted scores from innings
        team1_score = safe_str(pick_value(row, "team1_score", "score1", "home_score"))
        team2_score = safe_str(pick_value(row, "team2_score", "score2", "away_score"))

        if (not team1_score or not team2_score) and innings_list:
            t1_innings: list[str] = []
            t2_innings: list[str] = []
            for inn in innings_list:
                bat_tid = safe_int(pick_value(inn, "batting_team_id", "team_id"), 0)
                score_str = _format_innings_score_text(inn)
                if team1_id and bat_tid == team1_id:
                    t1_innings.append(score_str)
                elif team2_id and bat_tid == team2_id:
                    t2_innings.append(score_str)
            if not team1_score and t1_innings:
                team1_score = " & ".join(t1_innings)
            if not team2_score and t2_innings:
                team2_score = " & ".join(t2_innings)

        raw_status = safe_str(pick_value(row, "status", "match_status"))
        normalized_status = normalize_match_status(raw_status)
        result_text = safe_str(pick_value(row, "result", "result_text"))
        status_text = (
            safe_str(pick_value(row, "status_text", "status_note"))
            or result_text
            or normalized_status.title()
        )

        title = (
            safe_str(pick_value(row, "title", "match_title", "name"))
            or f"{team1_name} vs {team2_name}"
        )

        ticket_url = build_ticket_search_url(team1_name, team2_name, tournament_name)

        return MatchSummaryResponse(
            id=match_id,
            externalId=safe_str(pick_value(row, "external_id")),
            title=title,
            matchNumber=safe_str(pick_value(row, "match_number", "match_no")),
            format=safe_str(pick_value(row, "format", "match_format", "match_type")),
            tournamentId=tournament_id,
            tournamentName=tournament_name,
            team1Id=team1_id,
            team1Name=team1_name,
            team1Code=team1_code,
            team1Score=team1_score,
            team1LogoUrl=safe_str(pick_value(team1_row, "logo_url")),
            team2Id=team2_id,
            team2Name=team2_name,
            team2Code=team2_code,
            team2Score=team2_score,
            team2LogoUrl=safe_str(pick_value(team2_row, "logo_url")),
            status=normalized_status,
            statusText=status_text,
            result=result_text,
            venue=venue_display,
            venueCity=venue_city,
            matchDate=pick_value(row, "match_date", "start_time", "date_time_gmt"),
            viewCount=safe_int(pick_value(row, "view_count", "views"), 0),
            ticketUrl=ticket_url,
        )

    @staticmethod
    def _sort_key(item: MatchSummaryResponse) -> tuple[int, float, int]:
        priority_map = {"LIVE": 0, "UPCOMING": 1, "COMPLETED": 2}
        prio = priority_map.get(item.status, 3)
        ts = 0.0
        if isinstance(item.matchDate, datetime):
            ts = item.matchDate.timestamp()
        elif isinstance(item.matchDate, str) and item.matchDate:
            try:
                ts = datetime.fromisoformat(item.matchDate.replace("Z", "+00:00")).timestamp()
            except ValueError:
                ts = 0.0
        # UPCOMING sorted soonest first; COMPLETED sorted newest first
        date_order = ts if item.status == "UPCOMING" else -ts
        return (prio, date_order, -item.id)

    def list_matches(
        self,
        db: Session,
        status: str = "ALL",
        search: str | None = None,
    ) -> list[MatchSummaryResponse]:
        """List matches with optional status filter and keyword search."""
        raw_matches = self.match_repo.list_raw_matches(db)
        if not raw_matches:
            return []

        match_ids = [
            safe_int(pick_value(r, "id", "match_id"), 0) for r in raw_matches
        ]
        match_ids = [mid for mid in match_ids if mid > 0]

        teams_map = self.match_repo.get_teams_map(db)
        venues_map = self.match_repo.get_venues_map(db)
        tournaments_map = self.match_repo.get_tournaments_map(db)
        innings_by_match = self.match_repo.get_innings_for_matches(db, match_ids)

        summaries = [
            self._build_match_summary(
                row=row,
                teams_map=teams_map,
                venues_map=venues_map,
                tournaments_map=tournaments_map,
                innings_list=innings_by_match.get(
                    safe_int(pick_value(row, "id", "match_id"), 0), []
                ),
            )
            for row in raw_matches
        ]

        status_filter = (status or "ALL").strip().upper()
        if status_filter and status_filter != "ALL":
            normalized_target = normalize_match_status(status_filter)
            summaries = [m for m in summaries if m.status == normalized_target]

        if search and search.strip():
            term = search.strip().lower()
            summaries = [
                m
                for m in summaries
                if any(
                    term in (field or "").lower()
                    for field in (
                        m.title,
                        m.team1Name,
                        m.team1Code,
                        m.team2Name,
                        m.team2Code,
                        m.tournamentName,
                        m.venue,
                        m.statusText,
                        m.result,
                        m.format,
                    )
                )
            ]

        summaries.sort(key=self._sort_key)
        return summaries

    def increment_view_count(self, db: Session, match_id: int) -> MatchViewResponse:
        """Atomically increment view count for a match or raise 404."""
        updated = self.match_repo.increment_view_count(db, match_id)
        if updated is None:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail=f"Match with id {match_id} not found",
            )
        return MatchViewResponse(matchId=match_id, viewCount=updated)

    def get_match_details(self, db: Session, match_id: int) -> MatchDetailsResponse:
        """Aggregate match summary, innings scorecards, and recent ball-by-ball commentary."""
        raw_match = self.match_repo.get_raw_match_by_id(db, match_id)
        if raw_match is None:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail=f"Match with id {match_id} not found",
            )

        teams_map = self.match_repo.get_teams_map(db)
        venues_map = self.match_repo.get_venues_map(db)
        tournaments_map = self.match_repo.get_tournaments_map(db)
        players_map = self.match_repo.get_players_map(db)

        innings_rows = self.match_repo.get_innings_for_matches(db, [match_id]).get(
            match_id, []
        )
        innings_ids = [
            safe_int(pick_value(inn, "id", "innings_id"), 0) for inn in innings_rows
        ]
        innings_ids = [iid for iid in innings_ids if iid > 0]

        batting_rows = self.match_repo.get_batting_scorecard_rows(
            db, match_id, innings_ids
        )
        bowling_rows = self.match_repo.get_bowling_scorecard_rows(
            db, match_id, innings_ids
        )
        ball_rows = self.match_repo.get_recent_balls(db, match_id, limit=30)

        match_summary = self._build_match_summary(
            row=raw_match,
            teams_map=teams_map,
            venues_map=venues_map,
            tournaments_map=tournaments_map,
            innings_list=innings_rows,
        )

        # Group batting and bowling rows by innings_id
        bat_by_inn: dict[int, list[BattingScorecardItem]] = {}
        for idx, b_row in enumerate(batting_rows, start=1):
            inn_id = safe_int(pick_value(b_row, "innings_id", "inning_id"), 0)
            pid = safe_int(pick_value(b_row, "player_id", "batsman_id"), 0) or None
            p_row = players_map.get(pid) if pid else None
            player_name = (
                safe_str(pick_value(b_row, "player_name", "batsman_name"))
                or safe_str(pick_value(p_row, "name", "full_name"))
                or "Unknown Batter"
            )
            runs = safe_int(pick_value(b_row, "runs", "runs_scored"), 0)
            balls = safe_int(pick_value(b_row, "balls", "balls_faced"), 0)
            sr_val = pick_value(b_row, "strike_rate")
            if sr_val is None:
                sr = round((runs / balls) * 100.0, 2) if balls > 0 else 0.0
            else:
                sr = round(safe_float(sr_val, 0.0), 2)

            dismissal = safe_str(
                pick_value(b_row, "dismissal_text", "how_out", "out_desc")
            )
            is_out_raw = pick_value(b_row, "is_out", "out_flag")
            if is_out_raw is not None:
                is_out = safe_bool(is_out_raw)
            else:
                is_out = bool(dismissal and dismissal.lower() != "not out")

            item = BattingScorecardItem(
                id=safe_int(pick_value(b_row, "id"), 0) or None,
                playerId=pid,
                playerName=player_name,
                battingOrder=safe_int(
                    pick_value(b_row, "batting_order", "order_no"), idx
                ),
                runs=runs,
                balls=balls,
                fours=safe_int(pick_value(b_row, "fours", "num_4s"), 0),
                sixes=safe_int(pick_value(b_row, "sixes", "num_6s"), 0),
                strikeRate=sr,
                dismissalText=dismissal or ("out" if is_out else "not out"),
                isOut=is_out,
                isCaptain=safe_bool(pick_value(b_row, "is_captain"), False),
                isWicketKeeper=safe_bool(pick_value(b_row, "is_wicket_keeper"), False),
            )
            bat_by_inn.setdefault(inn_id, []).append(item)

        bowl_by_inn: dict[int, list[BowlingScorecardItem]] = {}
        for idx, bw_row in enumerate(bowling_rows, start=1):
            inn_id = safe_int(pick_value(bw_row, "innings_id", "inning_id"), 0)
            pid = safe_int(pick_value(bw_row, "player_id", "bowler_id"), 0) or None
            p_row = players_map.get(pid) if pid else None
            player_name = (
                safe_str(pick_value(bw_row, "player_name", "bowler_name"))
                or safe_str(pick_value(p_row, "name", "full_name"))
                or "Unknown Bowler"
            )
            overs_raw = pick_value(bw_row, "overs", "overs_bowled")
            overs_str = format_overs_str(overs_raw)
            runs = safe_int(pick_value(bw_row, "runs", "runs_conceded"), 0)
            wickets = safe_int(pick_value(bw_row, "wickets", "wickets_taken"), 0)

            econ_val = pick_value(bw_row, "economy", "economy_rate")
            if econ_val is None:
                legal_balls = overs_to_decimal_balls(overs_raw)
                econ = (
                    round(runs / (legal_balls / 6.0), 2) if legal_balls > 0 else 0.0
                )
            else:
                econ = round(safe_float(econ_val, 0.0), 2)

            item = BowlingScorecardItem(
                id=safe_int(pick_value(bw_row, "id"), 0) or None,
                playerId=pid,
                playerName=player_name,
                bowlingOrder=safe_int(
                    pick_value(bw_row, "bowling_order", "order_no"), idx
                ),
                overs=overs_str,
                maidens=safe_int(pick_value(bw_row, "maidens"), 0),
                runs=runs,
                wickets=wickets,
                economy=econ,
                wides=safe_int(pick_value(bw_row, "wides"), 0),
                noBalls=safe_int(pick_value(bw_row, "no_balls"), 0),
                dotBalls=safe_int(pick_value(bw_row, "dot_balls"), 0),
            )
            bowl_by_inn.setdefault(inn_id, []).append(item)

        innings_details: list[InningsDetailResponse] = []
        for idx, inn in enumerate(innings_rows, start=1):
            inn_id = safe_int(pick_value(inn, "id", "innings_id"), idx)
            bat_tid = safe_int(pick_value(inn, "batting_team_id", "team_id"), 0) or None
            bowl_tid = safe_int(pick_value(inn, "bowling_team_id"), 0) or None
            bat_team = teams_map.get(bat_tid) if bat_tid else None
            bowl_team = teams_map.get(bowl_tid) if bowl_tid else None

            bat_items = bat_by_inn.get(inn_id, [])
            bowl_items = bowl_by_inn.get(inn_id, [])

            total_runs = safe_int(pick_value(inn, "total_runs", "runs", "score"), 0)
            wickets = safe_int(pick_value(inn, "wickets", "wkts"), 0)
            extras = safe_int(pick_value(inn, "extras"), 0)

            # Defensive fallback if innings row is partially populated
            if total_runs == 0 and bat_items:
                total_runs = sum(b.runs for b in bat_items) + extras
            if wickets == 0 and bat_items:
                wickets = sum(1 for b in bat_items if b.isOut)

            overs_raw = pick_value(inn, "overs", "overs_bowled")
            overs_str = format_overs_str(overs_raw)
            rr_raw = pick_value(inn, "run_rate")
            if rr_raw is None:
                legal_balls = overs_to_decimal_balls(overs_raw)
                run_rate = (
                    round(total_runs / (legal_balls / 6.0), 2)
                    if legal_balls > 0
                    else 0.0
                )
            else:
                run_rate = round(safe_float(rr_raw, 0.0), 2)

            bat_name = safe_str(pick_value(bat_team, "name", "team_name"))
            bowl_name = safe_str(pick_value(bowl_team, "name", "team_name"))

            innings_details.append(
                InningsDetailResponse(
                    id=inn_id,
                    inningsNumber=safe_int(
                        pick_value(inn, "innings_number", "inning_number"), idx
                    ),
                    battingTeamId=bat_tid,
                    battingTeamName=bat_name,
                    battingTeamCode=(
                        _derive_team_code(bat_team, bat_name) if bat_name else None
                    ),
                    bowlingTeamId=bowl_tid,
                    bowlingTeamName=bowl_name,
                    bowlingTeamCode=(
                        _derive_team_code(bowl_team, bowl_name) if bowl_name else None
                    ),
                    totalRuns=total_runs,
                    wickets=wickets,
                    overs=overs_str,
                    extras=extras,
                    wides=safe_int(pick_value(inn, "wides"), 0),
                    noBalls=safe_int(pick_value(inn, "no_balls"), 0),
                    byes=safe_int(pick_value(inn, "byes"), 0),
                    legByes=safe_int(pick_value(inn, "leg_byes"), 0),
                    runRate=run_rate,
                    target=safe_int(pick_value(inn, "target"), 0) or None,
                    isDeclared=safe_bool(pick_value(inn, "is_declared"), False),
                    isCompleted=safe_bool(pick_value(inn, "is_completed"), False),
                    scoreSummary=f"{total_runs}/{wickets} ({overs_str} ov)",
                    battingScorecard=bat_items,
                    bowlingScorecard=bowl_items,
                )
            )

        # Fallback: if scorecards exist linked only by match_id without innings rows
        if not innings_details and (bat_by_inn or bowl_by_inn):
            fallback_bat = [item for items in bat_by_inn.values() for item in items]
            fallback_bowl = [item for items in bowl_by_inn.values() for item in items]
            total_runs = sum(b.runs for b in fallback_bat)
            wickets = sum(1 for b in fallback_bat if b.isOut)
            innings_details.append(
                InningsDetailResponse(
                    id=0,
                    inningsNumber=1,
                    battingTeamId=match_summary.team1Id,
                    battingTeamName=match_summary.team1Name,
                    battingTeamCode=match_summary.team1Code,
                    bowlingTeamId=match_summary.team2Id,
                    bowlingTeamName=match_summary.team2Name,
                    bowlingTeamCode=match_summary.team2Code,
                    totalRuns=total_runs,
                    wickets=wickets,
                    overs="0.0",
                    scoreSummary=f"{total_runs}/{wickets} (0.0 ov)",
                    battingScorecard=fallback_bat,
                    bowlingScorecard=fallback_bowl,
                )
            )

        recent_balls: list[BallByBallItem] = []
        for b in ball_rows:
            bowler_id = safe_int(pick_value(b, "bowler_id"), 0) or None
            batsman_id = safe_int(pick_value(b, "batsman_id", "batter_id"), 0) or None
            bowler_row = players_map.get(bowler_id) if bowler_id else None
            batsman_row = players_map.get(batsman_id) if batsman_id else None

            bowler_name = (
                safe_str(pick_value(b, "bowler_name"))
                or safe_str(pick_value(bowler_row, "name", "full_name"))
            )
            batsman_name = (
                safe_str(pick_value(b, "batsman_name", "batter_name"))
                or safe_str(pick_value(batsman_row, "name", "full_name"))
            )
            runs = safe_int(pick_value(b, "runs", "runs_scored"), 0)

            recent_balls.append(
                BallByBallItem(
                    id=safe_int(pick_value(b, "id"), 0) or None,
                    inningsNumber=safe_int(
                        pick_value(b, "innings_number", "inning_number"), 1
                    ),
                    overNumber=safe_int(pick_value(b, "over_number", "over_no"), 0),
                    ballNumber=safe_int(pick_value(b, "ball_number", "ball_no"), 1),
                    bowlerId=bowler_id,
                    bowlerName=bowler_name,
                    batsmanId=batsman_id,
                    batsmanName=batsman_name,
                    runs=runs,
                    extras=safe_int(pick_value(b, "extras", "extra_runs"), 0),
                    extraType=safe_str(pick_value(b, "extra_type")),
                    isWicket=safe_bool(pick_value(b, "is_wicket", "wicket"), False),
                    wicketType=safe_str(pick_value(b, "wicket_type")),
                    isFour=safe_bool(pick_value(b, "is_four"), runs == 4),
                    isSix=safe_bool(pick_value(b, "is_six"), runs == 6),
                    commentary=safe_str(pick_value(b, "commentary", "text")),
                )
            )

        return MatchDetailsResponse(
            match=match_summary,
            innings=innings_details,
            recentBalls=recent_balls,
        )

    def get_points_table(
        self, db: Session, tournament_id: int | None = None
    ) -> list[PointsTableEntryResponse]:
        """Return tournament standings ordered by points descending and NRR descending."""
        rows = self.points_repo.list_entries(db, tournament_id=tournament_id)
        if not rows:
            return []

        teams_map = self.match_repo.get_teams_map(db)
        tournaments_map = self.match_repo.get_tournaments_map(db)

        entries: list[PointsTableEntryResponse] = []
        for idx, row in enumerate(rows, start=1):
            tid = safe_int(pick_value(row, "team_id"), 0) or None
            tourney_id = (
                safe_int(pick_value(row, "tournament_id", "series_id"), 0) or None
            )
            team_row = teams_map.get(tid) if tid else None
            tourney_row = tournaments_map.get(tourney_id) if tourney_id else None

            team_name = (
                safe_str(pick_value(team_row, "name", "team_name"))
                or safe_str(pick_value(row, "team_name"))
                or "Unknown Team"
            )
            team_code = (
                safe_str(pick_value(row, "team_code"))
                or _derive_team_code(team_row, team_name)
            )
            tournament_name = (
                safe_str(pick_value(tourney_row, "name", "title"))
                or safe_str(pick_value(row, "tournament_name", "series_name"))
            )

            entries.append(
                PointsTableEntryResponse(
                    id=safe_int(pick_value(row, "id"), idx),
                    tournamentId=tourney_id,
                    tournamentName=tournament_name,
                    groupName=safe_str(pick_value(row, "group_name")),
                    position=safe_int(pick_value(row, "position", "rank"), 0) or None,
                    teamId=tid,
                    teamName=team_name,
                    teamCode=team_code,
                    teamLogoUrl=safe_str(pick_value(team_row, "logo_url")),
                    played=safe_int(pick_value(row, "played", "matches_played"), 0),
                    won=safe_int(pick_value(row, "won", "wins"), 0),
                    lost=safe_int(pick_value(row, "lost", "losses"), 0),
                    tied=safe_int(pick_value(row, "tied", "ties"), 0),
                    noResult=safe_int(pick_value(row, "no_result", "nr"), 0),
                    points=safe_int(pick_value(row, "points", "pts"), 0),
                    nrr=round(
                        safe_float(pick_value(row, "nrr", "net_run_rate"), 0.0), 3
                    ),
                )
            )

        entries.sort(key=lambda e: (-e.points, -e.nrr, -e.won, e.teamName))
        for pos, entry in enumerate(entries, start=1):
            if entry.position is None:
                entry.position = pos
        return entries
