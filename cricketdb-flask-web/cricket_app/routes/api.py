"""REST JSON API endpoints for CricketDB Flask Web."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from sqlalchemy import text

from cricket_app.database import db_manager
from cricket_app.services import cricket_service

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.get("/health")
def health():
    db = db_manager.get_session()
    try:
        db.execute(text("SELECT 1"))
        db_status = "UP"
    except Exception:
        db_status = "DOWN"
    return jsonify({"status": "UP", "database": db_status})


@api_bp.get("/matches")
def get_matches():
    db = db_manager.get_session()
    status = request.args.get("status", "ALL")
    search = request.args.get("search")
    return jsonify(cricket_service.list_matches(db, status=status, search=search))


@api_bp.post("/matches/sync")
def sync_matches():
    db = db_manager.get_session()
    return jsonify(cricket_service.sync_external_matches(db))


@api_bp.post("/matches/<int:match_id>/view")
def increment_view(match_id: int):
    db = db_manager.get_session()
    res = cricket_service.increment_view_count(db, match_id)
    if res is None:
        return jsonify({"error": "Match not found"}), 404
    return jsonify(res)


@api_bp.post("/matches/<int:match_id>/vote")
def vote_match(match_id: int):
    db = db_manager.get_session()
    payload = request.get_json(silent=True) or {}
    team_slot = int(payload.get("team", 1))
    if team_slot not in (1, 2):
        return jsonify({"error": "team must be 1 or 2"}), 400
    res = cricket_service.cast_match_vote(db, match_id, team_slot)
    if res is None:
        return jsonify({"error": "Match not found"}), 404
    return jsonify(res)


@api_bp.get("/matches/<int:match_id>/details")
def match_details(match_id: int):
    db = db_manager.get_session()
    details = cricket_service.get_match_details(db, match_id)
    if details is None:
        return jsonify({"error": "Match not found"}), 404
    return jsonify(details)


@api_bp.get("/players")
def get_players():
    db = db_manager.get_session()
    search = request.args.get("search")
    role = request.args.get("role")
    team_id = request.args.get("teamId", type=int)
    return jsonify(
        cricket_service.list_players(db, search=search, role=role, team_id=team_id)
    )


@api_bp.get("/players/<int:player_id>/profile")
def player_profile(player_id: int):
    db = db_manager.get_session()
    profile = cricket_service.get_player_profile(db, player_id)
    if profile is None:
        return jsonify({"error": "Player not found"}), 404
    return jsonify(profile)


@api_bp.get("/compare")
def compare_players():
    db = db_manager.get_session()
    p1 = request.args.get("p1", type=int)
    p2 = request.args.get("p2", type=int)
    if not p1 or not p2:
        return jsonify({"error": "Both p1 and p2 query parameters are required"}), 400
    comp = cricket_service.compare_players(db, p1, p2)
    if comp is None:
        return jsonify({"error": "One or both players not found"}), 404
    return jsonify(comp)


@api_bp.get("/points-table")
def points_table():
    db = db_manager.get_session()
    tournament_id = request.args.get("tournamentId", type=int)
    return jsonify(cricket_service.get_points_table(db, tournament_id=tournament_id))


@api_bp.get("/news")
def get_news():
    db = db_manager.get_session()
    category = request.args.get("category")
    return jsonify(cricket_service.list_news(db, category=category))


@api_bp.post("/fantasy/validate")
def validate_fantasy():
    db = db_manager.get_session()
    payload = request.get_json(silent=True) or {}
    player_ids = [int(pid) for pid in payload.get("playerIds", [])]
    return jsonify(cricket_service.validate_fantasy_xi(db, player_ids))
