"""Business logic for player profile and career statistics computation."""

from __future__ import annotations

from fastapi import HTTPException, status as http_status
from sqlalchemy.orm import Session

from app.repositories.player_repository import PlayerRepository
from app.repositories.schema_utils import (
    balls_to_overs_str,
    overs_to_decimal_balls,
    pick_value,
    safe_bool,
    safe_float,
    safe_int,
    safe_str,
)
from app.schemas.player import PlayerProfileResponse


class PlayerService:
    """Service layer computing player biography and career batting/bowling stats."""

    def __init__(self, player_repo: PlayerRepository | None = None) -> None:
        self.player_repo = player_repo or PlayerRepository()

    def get_player_profile(self, db: Session, player_id: int) -> PlayerProfileResponse:
        """Compute full player profile and career statistics safely (no div-by-zero)."""
        player_row = self.player_repo.get_player_by_id(db, player_id)
        if player_row is None:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail=f"Player with id {player_id} not found",
            )

        team_id = safe_int(pick_value(player_row, "team_id"), 0) or None
        team_row = self.player_repo.get_team_by_id(db, team_id) if team_id else None
        team_name = safe_str(pick_value(team_row, "name", "team_name"))
        team_code = safe_str(pick_value(team_row, "short_name", "code", "team_code"))
        if not team_code and team_name:
            team_code = team_name[:3].upper()

        batting_rows = self.player_repo.get_batting_rows(db, player_id)
        bowling_rows = self.player_repo.get_bowling_rows(db, player_id)
        view_stats = self.player_repo.get_career_view_stats(db, player_id)

        # Resolve match_ids across scorecards (falling back via innings_id if match_id is absent)
        innings_ids_to_resolve: list[int] = []
        match_ids: set[int] = set()
        for row in batting_rows + bowling_rows:
            mid = safe_int(pick_value(row, "match_id"), 0)
            if mid > 0:
                match_ids.add(mid)
            else:
                iid = safe_int(pick_value(row, "innings_id", "inning_id"), 0)
                if iid > 0:
                    innings_ids_to_resolve.append(iid)

        if innings_ids_to_resolve:
            inn_map = self.player_repo.get_innings_match_map(
                db, list(set(innings_ids_to_resolve))
            )
            match_ids.update(inn_map.values())

        # Batting aggregation
        innings_batted = len(batting_rows)
        total_runs = 0
        total_balls_faced = 0
        fours = 0
        sixes = 0
        hundreds = 0
        fifties = 0
        not_outs = 0
        highest_score = 0
        highest_not_out = False

        for b_row in batting_rows:
            runs = safe_int(pick_value(b_row, "runs", "runs_scored"), 0)
            balls = safe_int(pick_value(b_row, "balls", "balls_faced"), 0)
            dismissal = safe_str(pick_value(b_row, "dismissal_text", "how_out"))
            is_out_raw = pick_value(b_row, "is_out", "out_flag")
            if is_out_raw is not None:
                is_out = safe_bool(is_out_raw)
            else:
                is_out = bool(dismissal and dismissal.lower() != "not out")

            total_runs += runs
            total_balls_faced += balls
            fours += safe_int(pick_value(b_row, "fours", "num_4s"), 0)
            sixes += safe_int(pick_value(b_row, "sixes", "num_6s"), 0)

            if runs >= 100:
                hundreds += 1
            elif runs >= 50:
                fifties += 1

            if not is_out:
                not_outs += 1

            if runs > highest_score or (runs == highest_score and not is_out):
                highest_score = runs
                highest_not_out = not is_out

        dismissals = max(innings_batted - not_outs, 0)
        batting_average = (
            round(total_runs / dismissals, 2) if dismissals > 0 else 0.0
        )
        strike_rate = (
            round((total_runs / total_balls_faced) * 100.0, 2)
            if total_balls_faced > 0
            else 0.0
        )
        highest_score_display = (
            f"{highest_score}*"
            if highest_not_out and innings_batted > 0
            else str(highest_score)
        )

        # Bowling aggregation
        innings_bowled = len(bowling_rows)
        total_bowled_balls = 0
        runs_conceded = 0
        total_wickets = 0
        five_wicket_hauls = 0
        best_wickets = -1
        best_runs = 0

        for bw_row in bowling_rows:
            overs_val = pick_value(bw_row, "overs", "overs_bowled")
            total_bowled_balls += overs_to_decimal_balls(overs_val)
            rc = safe_int(pick_value(bw_row, "runs", "runs_conceded"), 0)
            wk = safe_int(pick_value(bw_row, "wickets", "wickets_taken"), 0)

            runs_conceded += rc
            total_wickets += wk
            if wk >= 5:
                five_wicket_hauls += 1

            if wk > best_wickets or (wk == best_wickets and rc < best_runs):
                best_wickets = wk
                best_runs = rc

        best_bowling_figures = (
            f"{best_wickets}/{best_runs}" if innings_bowled > 0 and best_wickets >= 0 else "0/0"
        )
        overs_bowled_str = balls_to_overs_str(total_bowled_balls)
        bowling_average = (
            round(runs_conceded / total_wickets, 2) if total_wickets > 0 else 0.0
        )
        overs_decimal = total_bowled_balls / 6.0
        economy_rate = (
            round(runs_conceded / overs_decimal, 2) if overs_decimal > 0 else 0.0
        )

        matches_played = len(match_ids)

        # Fallback to vw_player_career_stats if scorecards are empty and the view has values
        if view_stats and innings_batted == 0 and innings_bowled == 0:
            matches_played = safe_int(
                pick_value(view_stats, "matches_played", "matches"), matches_played
            )
            total_runs = safe_int(
                pick_value(view_stats, "total_runs", "runs"), total_runs
            )
            highest_score = safe_int(
                pick_value(view_stats, "highest_score", "high_score"), highest_score
            )
            highest_score_display = str(highest_score)
            batting_average = round(
                safe_float(pick_value(view_stats, "batting_average", "bat_avg"), 0.0), 2
            )
            strike_rate = round(
                safe_float(pick_value(view_stats, "strike_rate", "sr"), 0.0), 2
            )
            total_wickets = safe_int(
                pick_value(view_stats, "wickets", "total_wickets"), total_wickets
            )
            best_bowling_figures = (
                safe_str(pick_value(view_stats, "best_bowling_figures", "best_bowling"))
                or best_bowling_figures
            )
            economy_rate = round(
                safe_float(pick_value(view_stats, "economy_rate", "economy"), 0.0), 2
            )

        return PlayerProfileResponse(
            id=safe_int(pick_value(player_row, "id", "player_id")),
            externalId=safe_str(pick_value(player_row, "external_id")),
            name=safe_str(pick_value(player_row, "name")) or "Unknown Player",
            fullName=safe_str(pick_value(player_row, "full_name")),
            teamId=team_id,
            teamName=team_name,
            teamCode=team_code,
            country=safe_str(pick_value(player_row, "country", "nationality")),
            role=safe_str(pick_value(player_row, "role", "playing_role")),
            battingStyle=safe_str(pick_value(player_row, "batting_style")),
            bowlingStyle=safe_str(pick_value(player_row, "bowling_style")),
            dateOfBirth=pick_value(player_row, "date_of_birth", "dob"),
            birthPlace=safe_str(pick_value(player_row, "birth_place")),
            imageUrl=safe_str(pick_value(player_row, "image_url", "avatar_url")),
            bio=safe_str(pick_value(player_row, "bio", "biography")),
            matchesPlayed=matches_played,
            inningsBatted=innings_batted,
            totalRuns=total_runs,
            highestScore=highest_score,
            highestScoreDisplay=highest_score_display,
            notOuts=not_outs,
            battingAverage=batting_average,
            strikeRate=strike_rate,
            hundreds=hundreds,
            fifties=fifties,
            fours=fours,
            sixes=sixes,
            inningsBowled=innings_bowled,
            oversBowled=overs_bowled_str,
            runsConceded=runs_conceded,
            wickets=total_wickets,
            bestBowlingFigures=best_bowling_figures,
            bowlingAverage=bowling_average,
            economyRate=economy_rate,
            fiveWicketHauls=five_wicket_hauls,
        )
