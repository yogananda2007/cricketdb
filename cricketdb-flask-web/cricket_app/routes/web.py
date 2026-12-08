"""Server-rendered HTML page routes for the CricketDB Flask web application."""

from __future__ import annotations

from flask import Blueprint, abort, render_template, request
from sqlalchemy import select

from cricket_app.database import db_manager
from cricket_app.models import Team, Tournament
from cricket_app.services import cricket_service

web_bp = Blueprint("web", __name__)


@web_bp.get("/")
def home():
    db = db_manager.get_session()
    status = request.args.get("status", "ALL")
    search = request.args.get("search", "").strip()
    matches = cricket_service.list_matches(db, status=status, search=search)
    standings = cricket_service.get_points_table(db)[:6]
    news = cricket_service.list_news(db)[:3]
    return render_template(
        "index.html",
        matches=matches,
        standings=standings,
        news=news,
        active_status=status.upper(),
        search_query=search,
    )


@web_bp.get("/matches/<int:match_id>")
def match_details(match_id: int):
    db = db_manager.get_session()
    cricket_service.increment_view_count(db, match_id)
    details = cricket_service.get_match_details(db, match_id)
    if details is None:
        abort(404)
    return render_template("match_details.html", details=details)


@web_bp.get("/players")
def players_directory():
    db = db_manager.get_session()
    search = request.args.get("search", "").strip()
    role = request.args.get("role", "ALL")
    team_id = request.args.get("team_id", type=int)
    players = cricket_service.list_players(db, search=search, role=role, team_id=team_id)
    teams = db.execute(select(Team).order_by(Team.name.asc())).scalars().all()
    return render_template(
        "players.html",
        players=players,
        teams=teams,
        active_role=role,
        active_team_id=team_id,
        search_query=search,
    )


@web_bp.get("/players/<int:player_id>")
def player_profile(player_id: int):
    db = db_manager.get_session()
    profile = cricket_service.get_player_profile(db, player_id)
    if profile is None:
        abort(404)
    return render_template("player_profile.html", player=profile)


@web_bp.get("/compare")
def compare_players_page():
    db = db_manager.get_session()
    all_players = cricket_service.list_players(db)
    p1_id = request.args.get("p1", type=int)
    p2_id = request.args.get("p2", type=int)
    if not p1_id and len(all_players) >= 1:
        p1_id = all_players[0]["id"]
    if not p2_id and len(all_players) >= 2:
        p2_id = all_players[1]["id"]
    comparison = (
        cricket_service.compare_players(db, p1_id, p2_id)
        if p1_id and p2_id
        else None
    )
    return render_template(
        "compare.html",
        all_players=all_players,
        comparison=comparison,
        p1_id=p1_id,
        p2_id=p2_id,
    )


@web_bp.get("/points-table")
def points_table_page():
    db = db_manager.get_session()
    tournament_id = request.args.get("tournamentId", type=int)
    tournaments = db.execute(select(Tournament)).scalars().all()
    standings = cricket_service.get_points_table(db, tournament_id=tournament_id)
    return render_template(
        "points_table.html",
        standings=standings,
        tournaments=tournaments,
        active_tournament_id=tournament_id,
    )


@web_bp.get("/news")
def news_page():
    db = db_manager.get_session()
    category = request.args.get("category", "ALL")
    articles = cricket_service.list_news(db, category=category)
    return render_template("news.html", articles=articles, active_category=category)


@web_bp.get("/series")
def series_page():
    db = db_manager.get_session()
    series_list = cricket_service.list_series_squads(db)
    return render_template("series.html", series_list=series_list)


@web_bp.get("/fantasy")
def fantasy_builder_page():
    db = db_manager.get_session()
    players = cricket_service.list_players(db)
    return render_template("fantasy.html", players=players)
