"""Core CricketDB domain services and new feature computations for Flask."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from urllib.parse import quote_plus

import httpx
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from cricket_app.config import Config
from cricket_app.models import (
    BallByBall,
    BattingScorecard,
    BowlingScorecard,
    Innings,
    Match,
    NewsArticle,
    Player,
    PointsTable,
    SeriesSquad,
    Team,
    Tournament,
    Venue,
)


def build_ticket_search_url(
    team1: str | None, team2: str | None, tournament: str | None = None
) -> str:
    """Build dynamic Google ticket search URL using `urllib.parse.quote_plus`."""
    t1 = (team1 or "").strip() or "Cricket"
    t2 = (team2 or "").strip() or "Team"
    tourney = (tournament or "").strip()
    if tourney:
        query = f"{t1} vs {t2} {tourney} cricket match tickets"
    else:
        query = f"{t1} vs {t2} cricket match tickets"
    return f"https://www.google.com/search?q={quote_plus(query)}"


def _overs_to_balls(overs_val: Any) -> int:
    if overs_val is None or overs_val == "":
        return 0
    try:
        s = str(overs_val).strip()
        if "." in s:
            w, f = s.split(".", 1)
            return int(w or 0) * 6 + min(max(int(f[:1] or 0), 0), 5)
        return int(float(s)) * 6
    except (TypeError, ValueError):
        return 0


def _balls_to_overs_str(total_balls: int) -> str:
    if total_balls <= 0:
        return "0.0"
    overs, rem = divmod(total_balls, 6)
    return f"{overs}.{rem}"


def _format_overs_str(overs_val: Any) -> str:
    if overs_val is None or overs_val == "":
        return "0.0"
    if isinstance(overs_val, Decimal):
        overs_val = float(overs_val)
    if isinstance(overs_val, (int, float)):
        return f"{overs_val:.1f}"
    return str(overs_val)


def _format_innings_score(inn: Innings) -> str:
    overs_str = _format_overs_str(inn.overs)
    if overs_str != "0.0":
        return f"{inn.total_runs}/{inn.wickets} ({overs_str} ov)"
    return f"{inn.total_runs}/{inn.wickets}"


def serialize_match_summary(
    match: Match, innings_list: list[Innings] | None = None
) -> dict[str, Any]:
    """Build a match summary dictionary with formatted scores and ticketUrl."""
    t1_name = match.team1.name if match.team1 else "TBD"
    t1_code = match.team1.code if match.team1 else "TBD"
    t2_name = match.team2.name if match.team2 else "TBD"
    t2_code = match.team2.code if match.team2 else "TBD"
    tourney_name = match.tournament.name if match.tournament else None

    t1_score = match.team1_score
    t2_score = match.team2_score
    if (not t1_score or not t2_score) and innings_list:
        t1_parts = [
            _format_innings_score(i)
            for i in innings_list
            if i.batting_team_id == match.team1_id
        ]
        t2_parts = [
            _format_innings_score(i)
            for i in innings_list
            if i.batting_team_id == match.team2_id
        ]
        if not t1_score and t1_parts:
            t1_score = " & ".join(t1_parts)
        if not t2_score and t2_parts:
            t2_score = " & ".join(t2_parts)

    venue_display = match.venue_name
    if not venue_display and match.venue:
        venue_display = (
            f"{match.venue.name}, {match.venue.city}"
            if match.venue.city
            else match.venue.name
        )

    total_votes = (match.team1_votes or 0) + (match.team2_votes or 0)
    t1_pct = round(((match.team1_votes or 0) / total_votes) * 100) if total_votes > 0 else 50
    t2_pct = 100 - t1_pct if total_votes > 0 else 50

    return {
        "id": match.id,
        "externalId": match.external_id,
        "title": match.title,
        "matchNumber": match.match_number,
        "format": match.format,
        "tournamentId": match.tournament_id,
        "tournamentName": tourney_name,
        "team1Id": match.team1_id,
        "team1Name": t1_name,
        "team1Code": t1_code,
        "team1Color": match.team1.primary_color if match.team1 else "#2563eb",
        "team1Score": t1_score,
        "team2Id": match.team2_id,
        "team2Name": t2_name,
        "team2Code": t2_code,
        "team2Color": match.team2.primary_color if match.team2 else "#eab308",
        "team2Score": t2_score,
        "status": (match.status or "UPCOMING").upper(),
        "statusText": match.status_text or match.result or match.status,
        "result": match.result,
        "tossSummary": match.toss_summary,
        "manOfTheMatch": match.man_of_the_match,
        "venue": venue_display,
        "matchDate": match.match_date.isoformat() if match.match_date else None,
        "matchDateFormatted": (
            match.match_date.strftime("%b %d, %Y %H:%M")
            if match.match_date
            else "Schedule TBA"
        ),
        "viewCount": match.view_count or 0,
        "ticketUrl": build_ticket_search_url(t1_name, t2_name, tourney_name),
        "team1Votes": match.team1_votes or 0,
        "team2Votes": match.team2_votes or 0,
        "team1VotePct": t1_pct,
        "team2VotePct": t2_pct,
        "totalVotes": total_votes,
    }


def list_matches(
    db: Session, status: str = "ALL", search: str | None = None
) -> list[dict[str, Any]]:
    """Return matches filtered by status and search, sorted LIVE -> UPCOMING -> COMPLETED."""
    matches = db.execute(select(Match)).scalars().all()
    if not matches:
        return []

    innings_rows = db.execute(
        select(Innings).order_by(Innings.innings_number.asc())
    ).scalars().all()
    innings_by_match: dict[int, list[Innings]] = {}
    for inn in innings_rows:
        innings_by_match.setdefault(inn.match_id, []).append(inn)

    summaries = [
        serialize_match_summary(m, innings_by_match.get(m.id, [])) for m in matches
    ]

    status_filter = (status or "ALL").strip().upper()
    if status_filter != "ALL":
        summaries = [m for m in summaries if m["status"] == status_filter]

    if search and search.strip():
        q = search.strip().lower()
        summaries = [
            m
            for m in summaries
            if any(
                q in (val or "").lower()
                for val in (
                    m["title"],
                    m["team1Name"],
                    m["team1Code"],
                    m["team2Name"],
                    m["team2Code"],
                    m["tournamentName"],
                    m["venue"],
                    m["statusText"],
                    m["format"],
                )
            )
        ]

    priority = {"LIVE": 0, "UPCOMING": 1, "COMPLETED": 2}
    summaries.sort(key=lambda m: (priority.get(m["status"], 3), -m["id"]))
    return summaries


def increment_view_count(db: Session, match_id: int) -> dict[str, Any] | None:
    """Atomically increment view_count for a match and return updated count."""
    match = db.get(Match, match_id)
    if match is None:
        return None
    db.execute(
        text(
            "UPDATE matches SET view_count = COALESCE(view_count, 0) + 1 WHERE id = :id"
        ),
        {"id": match_id},
    )
    db.commit()
    db.refresh(match)
    return {"matchId": match.id, "viewCount": match.view_count}


def cast_match_vote(
    db: Session, match_id: int, team_slot: int
) -> dict[str, Any] | None:
    """Atomically record a fan predictor vote for team1 (1) or team2 (2)."""
    match = db.get(Match, match_id)
    if match is None:
        return None
    col = "team1_votes" if team_slot == 1 else "team2_votes"
    db.execute(
        text(f"UPDATE matches SET {col} = COALESCE({col}, 0) + 1 WHERE id = :id"),
        {"id": match_id},
    )
    db.commit()
    db.refresh(match)
    total = (match.team1_votes or 0) + (match.team2_votes or 0)
    t1_pct = round(((match.team1_votes or 0) / total) * 100) if total > 0 else 50
    t2_pct = 100 - t1_pct if total > 0 else 50
    return {
        "matchId": match.id,
        "team1Votes": match.team1_votes,
        "team2Votes": match.team2_votes,
        "team1VotePct": t1_pct,
        "team2VotePct": t2_pct,
        "totalVotes": total,
    }


def get_match_details(db: Session, match_id: int) -> dict[str, Any] | None:
    """Aggregate match summary, scorecards, ball-by-ball commentary, squads, and chart series."""
    match = db.get(Match, match_id)
    if match is None:
        return None

    innings_rows = (
        db.execute(
            select(Innings)
            .where(Innings.match_id == match_id)
            .order_by(Innings.innings_number.asc())
        )
        .scalars()
        .all()
    )
    if (
        not innings_rows
        and match.external_id
        and not match.external_id.startswith(("demo-", "hist-", "upc-", "ref-"))
    ):
        if _sync_cricapi_scorecard_for_match(db, match):
            innings_rows = (
                db.execute(
                    select(Innings)
                    .where(Innings.match_id == match_id)
                    .order_by(Innings.innings_number.asc())
                )
                .scalars()
                .all()
            )
    match_summary = serialize_match_summary(match, innings_rows)

    teams_map = {t.id: t for t in db.execute(select(Team)).scalars().all()}
    bat_rows = (
        db.execute(
            select(BattingScorecard)
            .where(BattingScorecard.match_id == match_id)
            .order_by(BattingScorecard.batting_order.asc())
        )
        .scalars()
        .all()
    )
    bowl_rows = (
        db.execute(
            select(BowlingScorecard)
            .where(BowlingScorecard.match_id == match_id)
            .order_by(BowlingScorecard.bowling_order.asc())
        )
        .scalars()
        .all()
    )
    balls = (
        db.execute(
            select(BallByBall)
            .where(BallByBall.match_id == match_id)
            .order_by(
                BallByBall.innings_number.desc(),
                BallByBall.over_number.desc(),
                BallByBall.ball_number.desc(),
                BallByBall.id.desc(),
            )
            .limit(40)
        )
        .scalars()
        .all()
    )

    bat_by_inn: dict[int, list[dict[str, Any]]] = {}
    for b in bat_rows:
        sr = round((b.runs / b.balls) * 100.0, 2) if b.balls > 0 else 0.0
        bat_by_inn.setdefault(b.innings_id, []).append(
            {
                "id": b.id,
                "playerId": b.player_id,
                "playerName": b.player_name,
                "battingOrder": b.batting_order,
                "runs": b.runs,
                "balls": b.balls,
                "fours": b.fours,
                "sixes": b.sixes,
                "strikeRate": sr,
                "dismissalText": b.dismissal_text or ("out" if b.is_out else "not out"),
                "isOut": b.is_out,
            }
        )

    bowl_by_inn: dict[int, list[dict[str, Any]]] = {}
    for bw in bowl_rows:
        legal_balls = _overs_to_balls(bw.overs)
        econ = round(bw.runs / (legal_balls / 6.0), 2) if legal_balls > 0 else 0.0
        bowl_by_inn.setdefault(bw.innings_id, []).append(
            {
                "id": bw.id,
                "playerId": bw.player_id,
                "playerName": bw.player_name,
                "bowlingOrder": bw.bowling_order,
                "overs": _format_overs_str(bw.overs),
                "maidens": bw.maidens,
                "runs": bw.runs,
                "wickets": bw.wickets,
                "economy": econ,
                "wides": bw.wides,
                "noBalls": bw.no_balls,
            }
        )

    innings_details: list[dict[str, Any]] = []
    for inn in innings_rows:
        bat_team = teams_map.get(inn.batting_team_id) if inn.batting_team_id else None
        bowl_team = teams_map.get(inn.bowling_team_id) if inn.bowling_team_id else None
        legal_balls = _overs_to_balls(inn.overs)
        rr = round(inn.total_runs / (legal_balls / 6.0), 2) if legal_balls > 0 else 0.0
        innings_details.append(
            {
                "id": inn.id,
                "inningsNumber": inn.innings_number,
                "battingTeamId": inn.batting_team_id,
                "battingTeamName": bat_team.name if bat_team else "Team",
                "battingTeamCode": bat_team.code if bat_team else "TBD",
                "bowlingTeamId": inn.bowling_team_id,
                "bowlingTeamName": bowl_team.name if bowl_team else "Team",
                "bowlingTeamCode": bowl_team.code if bowl_team else "TBD",
                "totalRuns": inn.total_runs,
                "wickets": inn.wickets,
                "overs": _format_overs_str(inn.overs),
                "extras": inn.extras,
                "runRate": rr,
                "isCompleted": inn.is_completed,
                "scoreSummary": _format_innings_score(inn),
                "battingScorecard": bat_by_inn.get(inn.id, []),
                "bowlingScorecard": bowl_by_inn.get(inn.id, []),
            }
        )

    recent_balls = [
        {
            "id": ball.id,
            "inningsNumber": ball.innings_number,
            "overNumber": ball.over_number,
            "ballNumber": ball.ball_number,
            "bowlerName": ball.bowler_name,
            "batsmanName": ball.batsman_name,
            "runs": ball.runs,
            "extras": ball.extras,
            "isWicket": ball.is_wicket,
            "isFour": ball.is_four,
            "isSix": ball.is_six,
            "commentary": ball.commentary,
        }
        for ball in balls
    ]

    # Build over-by-over chart data for interactive SVG analytics
    chart_series: dict[int, list[dict[str, int]]] = {}
    for inn in innings_details:
        inn_num = inn["inningsNumber"]
        inn_balls = [b for b in balls if b.innings_number == inn_num]
        over_totals: dict[int, dict[str, int]] = {}
        for b in inn_balls:
            bucket = over_totals.setdefault(b.over_number, {"runs": 0, "wickets": 0})
            bucket["runs"] += (b.runs or 0) + (b.extras or 0)
            if b.is_wicket:
                bucket["wickets"] += 1
        cumulative = 0
        points: list[dict[str, int]] = []
        for ov in sorted(over_totals.keys()):
            cumulative += over_totals[ov]["runs"]
            points.append(
                {
                    "over": ov,
                    "runs": over_totals[ov]["runs"],
                    "cumulative": cumulative,
                    "wickets": over_totals[ov]["wickets"],
                }
            )
        chart_series[inn_num] = points

    # Squads for both teams in the match
    squads = {
        "team1": [
            p
            for p in db.execute(
                select(Player).where(Player.team_id == match.team1_id)
            )
            .scalars()
            .all()
        ],
        "team2": [
            p
            for p in db.execute(
                select(Player).where(Player.team_id == match.team2_id)
            )
            .scalars()
            .all()
        ],
    }

    return {
        "match": match_summary,
        "innings": innings_details,
        "recentBalls": recent_balls,
        "chartSeries": chart_series,
        "squads": {
            "team1": [
                {"id": p.id, "name": p.name, "role": p.role, "battingStyle": p.batting_style}
                for p in squads["team1"]
            ],
            "team2": [
                {"id": p.id, "name": p.name, "role": p.role, "battingStyle": p.batting_style}
                for p in squads["team2"]
            ],
        },
    }


def get_player_profile(db: Session, player_id: int) -> dict[str, Any] | None:
    """Compute player biography and career batting/bowling statistics safely."""
    player = db.get(Player, player_id)
    if player is None:
        return None

    bat_rows = (
        db.execute(
            select(BattingScorecard).where(BattingScorecard.player_id == player_id)
        )
        .scalars()
        .all()
    )
    bowl_rows = (
        db.execute(
            select(BowlingScorecard).where(BowlingScorecard.player_id == player_id)
        )
        .scalars()
        .all()
    )

    match_ids = {b.match_id for b in bat_rows} | {bw.match_id for bw in bowl_rows}
    innings_batted = len(bat_rows)
    total_runs = sum(b.runs for b in bat_rows)
    total_balls = sum(b.balls for b in bat_rows)
    fours = sum(b.fours for b in bat_rows)
    sixes = sum(b.sixes for b in bat_rows)
    hundreds = sum(1 for b in bat_rows if b.runs >= 100)
    fifties = sum(1 for b in bat_rows if 50 <= b.runs < 100)
    not_outs = sum(1 for b in bat_rows if not b.is_out)

    highest_score = 0
    highest_not_out = False
    for b in bat_rows:
        if b.runs > highest_score or (b.runs == highest_score and not b.is_out):
            highest_score = b.runs
            highest_not_out = not b.is_out

    dismissals = max(innings_batted - not_outs, 0)
    batting_avg = round(total_runs / dismissals, 2) if dismissals > 0 else 0.0
    strike_rate = round((total_runs / total_balls) * 100.0, 2) if total_balls > 0 else 0.0
    highest_display = (
        f"{highest_score}*" if highest_not_out and innings_batted > 0 else str(highest_score)
    )

    innings_bowled = len(bowl_rows)
    total_bowled_balls = sum(_overs_to_balls(bw.overs) for bw in bowl_rows)
    runs_conceded = sum(bw.runs for bw in bowl_rows)
    wickets = sum(bw.wickets for bw in bowl_rows)
    five_w = sum(1 for bw in bowl_rows if bw.wickets >= 5)

    best_w, best_r = -1, 0
    for bw in bowl_rows:
        if bw.wickets > best_w or (bw.wickets == best_w and bw.runs < best_r):
            best_w, best_r = bw.wickets, bw.runs
    best_bowling = f"{best_w}/{best_r}" if innings_bowled > 0 and best_w >= 0 else "0/0"

    overs_dec = total_bowled_balls / 6.0
    bowling_avg = round(runs_conceded / wickets, 2) if wickets > 0 else 0.0
    economy_rate = round(runs_conceded / overs_dec, 2) if overs_dec > 0 else 0.0

    return {
        "id": player.id,
        "name": player.name,
        "fullName": player.full_name or player.name,
        "teamId": player.team_id,
        "teamName": player.team.name if player.team else None,
        "teamCode": player.team.code if player.team else "INT",
        "teamColor": player.team.primary_color if player.team else "#2563eb",
        "country": player.country,
        "role": player.role,
        "battingStyle": player.batting_style,
        "bowlingStyle": player.bowling_style,
        "dateOfBirth": player.date_of_birth.isoformat() if player.date_of_birth else None,
        "birthPlace": player.birth_place,
        "fantasyCredits": player.fantasy_credits,
        "bio": player.bio,
        "matchesPlayed": len(match_ids),
        "inningsBatted": innings_batted,
        "totalRuns": total_runs,
        "highestScore": highest_score,
        "highestScoreDisplay": highest_display,
        "notOuts": not_outs,
        "battingAverage": batting_avg,
        "strikeRate": strike_rate,
        "hundreds": hundreds,
        "fifties": fifties,
        "fours": fours,
        "sixes": sixes,
        "inningsBowled": innings_bowled,
        "oversBowled": _balls_to_overs_str(total_bowled_balls),
        "runsConceded": runs_conceded,
        "wickets": wickets,
        "bestBowlingFigures": best_bowling,
        "bowlingAverage": bowling_avg,
        "economyRate": economy_rate,
        "fiveWicketHauls": five_w,
    }


def list_players(
    db: Session,
    search: str | None = None,
    role: str | None = None,
    team_id: int | None = None,
) -> list[dict[str, Any]]:
    """Return searchable list of players with summary career numbers."""
    players = db.execute(select(Player).order_by(Player.name.asc())).scalars().all()
    profiles = [get_player_profile(db, p.id) for p in players]
    results = [p for p in profiles if p is not None]

    if role and role.strip().upper() != "ALL":
        target = role.strip().lower()
        results = [p for p in results if (p["role"] or "").lower() == target]

    if team_id:
        results = [p for p in results if p["teamId"] == team_id]

    if search and search.strip():
        q = search.strip().lower()
        results = [
            p
            for p in results
            if q in p["name"].lower()
            or q in (p["teamName"] or "").lower()
            or q in (p["role"] or "").lower()
        ]
    return results


def compare_players(
    db: Session, player1_id: int, player2_id: int
) -> dict[str, Any] | None:
    """Return side-by-side comparison payload for two players."""
    p1 = get_player_profile(db, player1_id)
    p2 = get_player_profile(db, player2_id)
    if p1 is None or p2 is None:
        return None
    return {"player1": p1, "player2": p2}


def get_points_table(
    db: Session, tournament_id: int | None = None
) -> list[dict[str, Any]]:
    """Return tournament points table ordered by points DESC and NRR DESC."""
    stmt = select(PointsTable)
    if tournament_id is not None:
        stmt = stmt.where(PointsTable.tournament_id == tournament_id)
    rows = (
        db.execute(
            stmt.order_by(
                PointsTable.points.desc(),
                PointsTable.nrr.desc(),
                PointsTable.won.desc(),
            )
        )
        .scalars()
        .all()
    )
    entries: list[dict[str, Any]] = []
    for pos, row in enumerate(rows, start=1):
        entries.append(
            {
                "id": row.id,
                "position": pos,
                "tournamentId": row.tournament_id,
                "tournamentName": row.tournament.name if row.tournament else None,
                "teamId": row.team_id,
                "teamName": row.team.name if row.team else "TBD",
                "teamCode": row.team.code if row.team else "TBD",
                "teamColor": row.team.primary_color if row.team else "#2563eb",
                "played": row.played,
                "won": row.won,
                "lost": row.lost,
                "tied": row.tied,
                "noResult": row.no_result,
                "points": row.points,
                "nrr": round(float(row.nrr or 0), 3),
                "qualified": pos <= 4,
            }
        )
    return entries


def list_news(db: Session, category: str | None = None) -> list[dict[str, Any]]:
    """Return cricket news articles, optionally filtered by category."""
    stmt = select(NewsArticle).order_by(NewsArticle.id.desc())
    if category and category.strip().upper() != "ALL":
        stmt = stmt.where(NewsArticle.category == category.strip())
    rows = db.execute(stmt).scalars().all()
    return [
        {
            "id": n.id,
            "title": n.title,
            "summary": n.summary,
            "content": n.content,
            "author": n.author,
            "category": n.category,
            "publishedAt": n.published_at.strftime("%b %d, %Y") if n.published_at else "Today",
        }
        for n in rows
    ]


def list_series_squads(db: Session) -> list[dict[str, Any]]:
    """Return tournaments grouped with team squads."""
    tournaments = db.execute(select(Tournament)).scalars().all()
    squad_rows = db.execute(select(SeriesSquad)).scalars().all()

    result: list[dict[str, Any]] = []
    for t in tournaments:
        teams_dict: dict[int, dict[str, Any]] = {}
        for sq in squad_rows:
            if sq.tournament_id != t.id or not sq.team or not sq.player:
                continue
            team_entry = teams_dict.setdefault(
                sq.team_id,
                {
                    "teamId": sq.team.id,
                    "teamName": sq.team.name,
                    "teamCode": sq.team.code,
                    "teamColor": sq.team.primary_color,
                    "players": [],
                },
            )
            team_entry["players"].append(
                {
                    "id": sq.player.id,
                    "name": sq.player.name,
                    "role": sq.role or sq.player.role,
                    "isCaptain": sq.is_captain,
                    "isWicketKeeper": sq.is_wicket_keeper,
                }
            )
        result.append(
            {
                "id": t.id,
                "name": t.name,
                "shortName": t.short_name,
                "season": t.season,
                "format": t.format,
                "teams": list(teams_dict.values()),
            }
        )
    return result


def validate_fantasy_xi(db: Session, player_ids: list[int]) -> dict[str, Any]:
    """Validate a user's Fantasy XI lineup against budget and role constraints."""
    unique_ids = list(dict.fromkeys(player_ids))
    players = (
        db.execute(select(Player).where(Player.id.in_(unique_ids))).scalars().all()
        if unique_ids
        else []
    )
    total_credits = round(sum(p.fantasy_credits for p in players), 1)
    role_counts = {"Wicketkeeper": 0, "Batsman": 0, "Allrounder": 0, "Bowler": 0}
    team_counts: dict[str, int] = {}

    for p in players:
        if p.role in role_counts:
            role_counts[p.role] += 1
        tcode = p.team.code if p.team else "INT"
        team_counts[tcode] = team_counts.get(tcode, 0) + 1

    errors: list[str] = []
    if len(players) != 11:
        errors.append(f"Select exactly 11 players (currently {len(players)}).")
    if total_credits > 100.0:
        errors.append(f"Credit budget exceeded: {total_credits}/100.0 credits.")
    if role_counts["Wicketkeeper"] < 1:
        errors.append("Pick at least 1 Wicketkeeper.")
    if role_counts["Batsman"] < 3:
        errors.append("Pick at least 3 Batsmen.")
    if role_counts["Allrounder"] < 1:
        errors.append("Pick at least 1 Allrounder.")
    if role_counts["Bowler"] < 3:
        errors.append("Pick at least 3 Bowlers.")
    for tcode, cnt in team_counts.items():
        if cnt > 7:
            errors.append(f"Maximum 7 players allowed from {tcode} (picked {cnt}).")

    return {
        "valid": len(errors) == 0,
        "count": len(players),
        "totalCredits": total_credits,
        "remainingCredits": round(100.0 - total_credits, 1),
        "roleCounts": role_counts,
        "errors": errors,
        "players": [
            {
                "id": p.id,
                "name": p.name,
                "role": p.role,
                "teamCode": p.team.code if p.team else "INT",
                "credits": p.fantasy_credits,
            }
            for p in players
        ],
    }


def _extract_cricapi_scores(
    score_items: list[dict[str, Any]] | None,
    team1_name: str,
    team2_name: str,
) -> tuple[str | None, str | None]:
    """Extract formatted team1/team2 scores from CricAPI `score` array."""
    if not score_items:
        return None, None

    t1_parts: list[str] = []
    t2_parts: list[str] = []
    t1_lower = team1_name.lower()
    t2_lower = team2_name.lower()

    for idx, entry in enumerate(score_items):
        runs = entry.get("r")
        if runs is None:
            continue
        wkts = entry.get("w")
        overs = entry.get("o")
        formatted = f"{runs}/{wkts if wkts is not None else 0}"
        if overs is not None:
            formatted += f" ({overs} ov)"

        raw_inning = str(entry.get("inning") or "").lower()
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


def _find_team_info(team_info: list[dict[str, Any]], team_name: str) -> dict[str, Any]:
    target = team_name.strip().lower()
    for info in team_info:
        if isinstance(info, dict) and str(info.get("name") or "").strip().lower() == target:
            return info
    return {}


def _extract_series_name(item: dict[str, Any]) -> str:
    if item.get("seriesName"):
        return str(item["seriesName"]).strip()
    raw_name = str(item.get("name") or "")
    parts = [p.strip() for p in raw_name.split(",") if p.strip()]
    if len(parts) >= 3:
        return ", ".join(parts[2:])
    return "International Cricket"


def _upsert_cricapi_player(
    db: Session, player_obj: dict[str, Any] | None, team_id: int | None
) -> Player | None:
    if not isinstance(player_obj, dict) or not player_obj.get("name"):
        return None
    ext_id = str(player_obj.get("id") or "").strip() or None
    name = str(player_obj["name"]).strip()
    existing = None
    if ext_id:
        existing = db.execute(
            select(Player).where(Player.external_id == ext_id)
        ).scalar_one_or_none()
    if existing is None:
        existing = db.execute(
            select(Player).where(Player.name == name)
        ).scalar_one_or_none()
    if existing is not None:
        return existing
    created = Player(
        external_id=ext_id,
        name=name,
        full_name=name,
        team_id=team_id,
        role="Cricketer",
    )
    db.add(created)
    db.flush()
    return created


def _sync_cricapi_scorecard_for_match(db: Session, match: Match) -> bool:
    """Fetch and cache full innings scorecards from CricAPI `match_scorecard` on demand."""
    api_key = (os.getenv("CRICKET_API_KEY") or Config.CRICKET_API_KEY or "").strip()
    base_url = (
        os.getenv("CRICKET_API_BASE_URL") or Config.CRICKET_API_BASE_URL or ""
    ).strip().rstrip("/")
    if not api_key or not base_url or not match.external_id:
        return False

    try:
        with httpx.Client(timeout=Config.CRICKET_API_TIMEOUT_SECONDS) as client:
            resp = client.get(
                f"{base_url}/match_scorecard",
                params={"apikey": api_key, "id": match.external_id},
            )
        if resp.status_code >= 400:
            return False
        payload = resp.json()
        if payload.get("status") != "success":
            return False
        data = payload.get("data") or {}
    except (httpx.HTTPError, ValueError):
        return False

    if data.get("tossWinner"):
        choice = data.get("tossChoice") or "bat"
        match.toss_summary = f"{data['tossWinner']} won the toss and elected to {choice}"
    if data.get("matchWinner"):
        match.result = data.get("status") or f"{data['matchWinner']} won"

    scorecard_list = data.get("scorecard") or []
    score_arr = data.get("score") or []
    if not scorecard_list:
        return False

    t1_name = (match.team1.name if match.team1 else "").lower()
    t2_name = (match.team2.name if match.team2 else "").lower()

    for idx, inn_data in enumerate(scorecard_list, start=1):
        raw_inning = str(inn_data.get("inning") or "").lower()
        inning_team = raw_inning.split(" inning")[0].split(",")[-1].strip()
        if inning_team and (inning_team == t1_name or t1_name in inning_team):
            bat_tid, bowl_tid = match.team1_id, match.team2_id
        elif inning_team and (inning_team == t2_name or t2_name in inning_team):
            bat_tid, bowl_tid = match.team2_id, match.team1_id
        else:
            bat_tid, bowl_tid = (
                (match.team1_id, match.team2_id)
                if idx % 2 == 1
                else (match.team2_id, match.team1_id)
            )

        score_entry = score_arr[idx - 1] if idx - 1 < len(score_arr) else {}
        batting_items = inn_data.get("batting") or []
        bowling_items = inn_data.get("bowling") or []

        total_runs = int(
            score_entry.get("r")
            if score_entry.get("r") is not None
            else sum(int(b.get("r") or 0) for b in batting_items)
        )
        wickets = int(
            score_entry.get("w")
            if score_entry.get("w") is not None
            else sum(
                1
                for b in batting_items
                if (b.get("dismissal-text") or "").lower() not in {"", "not out"}
            )
        )
        overs_val = Decimal(str(score_entry.get("o") or 0))

        inn = Innings(
            match_id=match.id,
            innings_number=idx,
            batting_team_id=bat_tid,
            bowling_team_id=bowl_tid,
            total_runs=total_runs,
            wickets=wickets,
            overs=overs_val,
            is_completed=bool(data.get("matchEnded")),
        )
        db.add(inn)
        db.flush()

        for b_order, b in enumerate(batting_items, start=1):
            batsman = b.get("batsman") or {}
            player = _upsert_cricapi_player(db, batsman, bat_tid)
            dismissal_txt = str(b.get("dismissal-text") or "not out").strip()
            is_out = dismissal_txt.lower() != "not out"
            db.add(
                BattingScorecard(
                    innings_id=inn.id,
                    match_id=match.id,
                    player_id=player.id if player else None,
                    player_name=str(batsman.get("name") or "Batter"),
                    batting_order=b_order,
                    runs=int(b.get("r") or 0),
                    balls=int(b.get("b") or 0),
                    fours=int(b.get("4s") or 0),
                    sixes=int(b.get("6s") or 0),
                    dismissal_text=dismissal_txt,
                    is_out=is_out,
                )
            )

        for bw_order, bw in enumerate(bowling_items, start=1):
            bowler = bw.get("bowler") or {}
            player = _upsert_cricapi_player(db, bowler, bowl_tid)
            db.add(
                BowlingScorecard(
                    innings_id=inn.id,
                    match_id=match.id,
                    player_id=player.id if player else None,
                    player_name=str(bowler.get("name") or "Bowler"),
                    bowling_order=bw_order,
                    overs=Decimal(str(bw.get("o") or 0)),
                    maidens=int(bw.get("m") or 0),
                    runs=int(bw.get("r") or 0),
                    wickets=int(bw.get("w") or 0),
                    wides=int(bw.get("wd") or 0),
                    no_balls=int(bw.get("nb") or 0),
                )
            )

    db.commit()
    return True


def sync_external_matches(db: Session) -> dict[str, Any]:
    """Sync matches from configured external cricket API with timeout/rate-limit resilience."""
    api_key = (os.getenv("CRICKET_API_KEY") or Config.CRICKET_API_KEY or "").strip()
    base_url = (
        os.getenv("CRICKET_API_BASE_URL") or Config.CRICKET_API_BASE_URL or ""
    ).strip().rstrip("/")
    if not api_key or not base_url:
        return {
            "syncedCount": 0,
            "updatedCount": 0,
            "status": "SKIPPED",
            "message": "CRICKET_API_KEY not set; using local CricketDB fixtures.",
        }

    try:
        with httpx.Client(timeout=Config.CRICKET_API_TIMEOUT_SECONDS) as client:
            resp = client.get(
                f"{base_url}/currentMatches",
                params={"apikey": api_key, "offset": 0},
            )
    except httpx.TimeoutException:
        return {"syncedCount": 0, "updatedCount": 0, "status": "TIMEOUT", "message": "External API timed out."}
    except httpx.HTTPError as exc:
        return {"syncedCount": 0, "updatedCount": 0, "status": "API_ERROR", "message": str(exc)}

    if resp.status_code == 429:
        return {"syncedCount": 0, "updatedCount": 0, "status": "RATE_LIMITED", "message": "Rate limit exceeded."}
    if resp.status_code >= 400:
        return {"syncedCount": 0, "updatedCount": 0, "status": "API_ERROR", "message": f"HTTP {resp.status_code}"}

    payload = resp.json()
    if payload.get("status") == "failure":
        reason = str(payload.get("reason") or "External API error")
        status_code = "RATE_LIMITED" if "limit" in reason.lower() or "hits" in reason.lower() else "API_ERROR"
        return {"syncedCount": 0, "updatedCount": 0, "status": status_code, "message": reason}

    data = payload.get("data") or []
    synced, updated = 0, 0
    for item in data:
        teams_arr = item.get("teams") or []
        if len(teams_arr) < 2:
            continue
        ext_id = str(item.get("id") or "")
        t1_name, t2_name = str(teams_arr[0]).strip(), str(teams_arr[1]).strip()
        team_info = item.get("teamInfo") or []
        t1_info = _find_team_info(team_info, t1_name)
        t2_info = _find_team_info(team_info, t2_name)

        t1_code = str(t1_info.get("shortname") or t1_name[:3]).upper()[:20]
        t2_code = str(t2_info.get("shortname") or t2_name[:3]).upper()[:20]

        t1 = db.execute(select(Team).where(Team.name == t1_name)).scalar_one_or_none()
        if t1 is None:
            t1 = Team(
                name=t1_name,
                short_name=t1_code,
                code=t1_code,
                logo_url=t1_info.get("img"),
            )
            db.add(t1)
            db.flush()

        t2 = db.execute(select(Team).where(Team.name == t2_name)).scalar_one_or_none()
        if t2 is None:
            t2 = Team(
                name=t2_name,
                short_name=t2_code,
                code=t2_code,
                logo_url=t2_info.get("img"),
            )
            db.add(t2)
            db.flush()

        series_ext = str(item.get("series_id") or "").strip() or None
        series_name = _extract_series_name(item)
        tournament = None
        if series_ext:
            tournament = db.execute(
                select(Tournament).where(Tournament.external_id == series_ext)
            ).scalar_one_or_none()
        if tournament is None:
            tournament = db.execute(
                select(Tournament).where(Tournament.name == series_name)
            ).scalar_one_or_none()
        if tournament is None:
            tournament = Tournament(
                external_id=series_ext,
                name=series_name,
                short_name=series_name[:30],
                format=str(item.get("matchType") or "T20I").upper(),
            )
            db.add(tournament)
            db.flush()

        t1_score, t2_score = _extract_cricapi_scores(
            item.get("score"), t1_name, t2_name
        )

        status_val = (
            "COMPLETED"
            if item.get("matchEnded")
            else ("LIVE" if item.get("matchStarted") else "UPCOMING")
        )
        existing = (
            db.execute(select(Match).where(Match.external_id == ext_id)).scalar_one_or_none()
            if ext_id
            else None
        )
        raw_dt = item.get("dateTimeGMT")
        parsed_dt = None
        if raw_dt:
            try:
                parsed_dt = (
                    datetime.fromisoformat(str(raw_dt).replace("Z", "+00:00"))
                    .astimezone(timezone.utc)
                    .replace(tzinfo=None)
                )
            except ValueError:
                parsed_dt = None

        if existing:
            existing.status = status_val
            existing.status_text = item.get("status")
            if t1_score:
                existing.team1_score = t1_score
            if t2_score:
                existing.team2_score = t2_score
            if tournament:
                existing.tournament_id = tournament.id
            updated += 1
        else:
            db.add(
                Match(
                    external_id=ext_id or None,
                    title=item.get("name") or f"{t1_name} vs {t2_name}",
                    format=str(item.get("matchType") or "T20I").upper(),
                    tournament_id=tournament.id if tournament else None,
                    venue_name=item.get("venue"),
                    team1_id=t1.id,
                    team2_id=t2.id,
                    team1_score=t1_score,
                    team2_score=t2_score,
                    status=status_val,
                    status_text=item.get("status"),
                    result=item.get("status") if status_val == "COMPLETED" else None,
                    match_date=parsed_dt,
                )
            )
            synced += 1

    db.commit()
    return {
        "syncedCount": synced,
        "updatedCount": updated,
        "status": "SUCCESS",
        "message": f"Synced {synced} new and updated {updated} matches.",
    }
