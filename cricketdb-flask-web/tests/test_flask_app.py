"""Tests for CricketDB Flask web pages and REST APIs."""

from __future__ import annotations

import pytest

from cricket_app import create_app


@pytest.fixture()
def client():
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_URL": "sqlite:///:memory:",
            "AUTO_SEED_DB": True,
        }
    )
    with app.test_client() as test_client:
        yield test_client


def test_web_pages_render_200(client):
    for path in (
        "/",
        "/?status=LIVE",
        "/matches/1",
        "/players",
        "/players/1",
        "/compare?p1=1&p2=2",
        "/points-table",
        "/news",
        "/series",
        "/fantasy",
    ):
        resp = client.get(path)
        assert resp.status_code == 200, f"Failed on {path}"


def test_api_matches_and_ticket_url(client):
    resp = client.get("/api/matches?status=ALL")
    assert resp.status_code == 200
    matches = resp.get_json()
    assert len(matches) >= 5
    live = matches[0]
    assert live["status"] == "LIVE"
    assert live["team1Score"] == "165/3 (17.0 ov)"
    assert live["team2Score"] == "188/6 (20.0 ov)"
    assert "cricket+match+tickets" in live["ticketUrl"]


def test_api_match_details_vote_and_view_count(client):
    view_res = client.post("/api/matches/1/view")
    assert view_res.status_code == 200
    initial_views = view_res.get_json()["viewCount"]

    view_res2 = client.post("/api/matches/1/view")
    assert view_res2.get_json()["viewCount"] == initial_views + 1

    vote_res = client.post("/api/matches/1/vote", json={"team": 1})
    assert vote_res.status_code == 200
    assert vote_res.get_json()["totalVotes"] > 0

    details = client.get("/api/matches/1/details")
    assert details.status_code == 200
    body = details.get_json()
    assert len(body["innings"]) == 2
    assert len(body["recentBalls"]) > 0
    assert "chartSeries" in body


def test_api_player_profile_compare_points_and_fantasy(client):
    profile = client.get("/api/players/1/profile").get_json()
    assert profile["name"] == "Virat Kohli"
    assert profile["totalRuns"] > 0

    comp = client.get("/api/compare?p1=1&p2=5").get_json()
    assert comp["player1"]["name"] == "Virat Kohli"
    assert comp["player2"]["name"] == "Jasprit Bumrah"

    pts = client.get("/api/points-table").get_json()
    assert pts[0]["points"] >= pts[1]["points"]

    # Validate Fantasy XI rules (invalid with 2 players, valid with balanced 11 within 100 cr)
    bad = client.post("/api/fantasy/validate", json={"playerIds": [1, 2]}).get_json()
    assert bad["valid"] is False

    # Pick 11 balanced players under 100 credits:
    # WKs: pant(3), inglis(9) | BAT: rohit(2), head(8), root(13), kane(18)
    # AR: hardik(4), jadeja(6), maxwell(12) | BOWL: starc(11), archer(15), rabada(16)
    all_players = client.get("/api/players").get_json()
    by_role = {"Wicketkeeper": [], "Batsman": [], "Allrounder": [], "Bowler": []}
    for p in sorted(all_players, key=lambda x: x["fantasyCredits"]):
        by_role[p["role"]].append(p["id"])
    picked = (
        by_role["Wicketkeeper"][:1]
        + by_role["Batsman"][:4]
        + by_role["Allrounder"][:2]
        + by_role["Bowler"][:4]
    )
    good = client.post("/api/fantasy/validate", json={"playerIds": picked}).get_json()
    assert good["count"] == 11
    assert good["valid"] is True, good["errors"]
