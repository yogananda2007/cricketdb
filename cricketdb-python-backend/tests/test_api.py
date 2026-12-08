"""Comprehensive tests for CricketDB FastAPI backend."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.database import Base, build_engine, get_db, schema_inspector
from app.main import create_app
from app.models import (
    BallByBall,
    BattingScorecard,
    BowlingScorecard,
    Innings,
    Match,
    Player,
    PointsTable,
    Team,
    Tournament,
    Venue,
)
from app.services.sync_service import SyncService


@pytest.fixture()
def test_db_session():
    """Create an isolated in-memory SQLite database with CricketDB schema and seed data."""
    engine = build_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(bind=engine)
    schema_inspector.invalidate(engine)
    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=engine, expire_on_commit=False
    )

    db = TestingSessionLocal()
    try:
        # Seed teams, venue, tournament, players, matches, scorecards, balls, points table
        ind = Team(name="India", short_name="IND", code="IND", country="India")
        aus = Team(name="Australia", short_name="AUS", code="AUS", country="Australia")
        eng = Team(name="England", short_name="ENG", code="ENG", country="England")
        db.add_all([ind, aus, eng])
        db.flush()

        venue = Venue(name="Wankhede Stadium", city="Mumbai", country="India")
        tourney = Tournament(name="Champions Series 2026", short_name="CS26", format="ODI")
        db.add_all([venue, tourney])
        db.flush()

        kohli = Player(
            name="Virat Kohli",
            full_name="Virat Kohli",
            team_id=ind.id,
            country="India",
            role="Batsman",
            batting_style="Right-hand bat",
        )
        bumrah = Player(
            name="Jasprit Bumrah",
            full_name="Jasprit Bumrah",
            team_id=ind.id,
            country="India",
            role="Bowler",
            bowling_style="Right-arm fast",
        )
        rookie = Player(
            name="Debut Player",
            full_name="Debut Player",
            team_id=ind.id,
            country="India",
            role="Allrounder",
        )
        db.add_all([kohli, bumrah, rookie])
        db.flush()

        # Match 1: LIVE with score derived from innings (direct score columns empty!)
        m_live = Match(
            external_id="m-live-1",
            title="India vs Australia, 1st ODI",
            format="ODI",
            tournament_id=tourney.id,
            venue_id=venue.id,
            team1_id=ind.id,
            team2_id=aus.id,
            team1_score=None,
            team2_score=None,
            status="LIVE",
            status_text="India need 42 runs in 30 balls",
            match_date=datetime(2026, 12, 8, 14, 0, 0),
            view_count=10,
        )
        # Match 2: COMPLETED with partial innings (no scorecards yet)
        m_comp = Match(
            external_id="m-comp-2",
            title="Australia vs England, 2nd ODI",
            format="ODI",
            tournament_id=tourney.id,
            venue_id=venue.id,
            team1_id=aus.id,
            team2_id=eng.id,
            team1_score="280/8 (50.0 ov)",
            team2_score="265/9 (50.0 ov)",
            status="COMPLETED",
            status_text="Australia won by 15 runs",
            result="Australia won by 15 runs",
            match_date=datetime(2026, 12, 5, 14, 0, 0),
            view_count=25,
        )
        # Match 3: UPCOMING with zero innings
        m_upc = Match(
            external_id="m-upc-3",
            title="India vs England, 3rd ODI",
            format="ODI",
            tournament_id=tourney.id,
            venue_id=venue.id,
            team1_id=ind.id,
            team2_id=eng.id,
            status="UPCOMING",
            status_text="Starts Dec 12",
            match_date=datetime(2026, 12, 12, 14, 0, 0),
            view_count=0,
        )
        db.add_all([m_live, m_comp, m_upc])
        db.flush()

        inn1 = Innings(
            match_id=m_live.id,
            innings_number=1,
            batting_team_id=aus.id,
            bowling_team_id=ind.id,
            total_runs=290,
            wickets=7,
            overs=Decimal("50.0"),
        )
        inn2 = Innings(
            match_id=m_live.id,
            innings_number=2,
            batting_team_id=ind.id,
            bowling_team_id=aus.id,
            total_runs=249,
            wickets=3,
            overs=Decimal("45.0"),
        )
        # Partial innings on m_comp with no scorecards
        inn_partial = Innings(
            match_id=m_comp.id,
            innings_number=1,
            batting_team_id=aus.id,
            bowling_team_id=eng.id,
            total_runs=280,
            wickets=8,
            overs=Decimal("50.0"),
        )
        db.add_all([inn1, inn2, inn_partial])
        db.flush()

        db.add_all(
            [
                BattingScorecard(
                    innings_id=inn2.id,
                    match_id=m_live.id,
                    player_id=kohli.id,
                    player_name="Virat Kohli",
                    batting_order=1,
                    runs=112,
                    balls=98,
                    fours=10,
                    sixes=2,
                    dismissal_text="not out",
                    is_out=False,
                ),
                BattingScorecard(
                    innings_id=inn1.id,
                    match_id=m_live.id,
                    player_id=rookie.id,
                    player_name="Debut Player",
                    batting_order=2,
                    runs=15,
                    balls=0,  # edge case: 0 balls faced
                    fours=1,
                    sixes=0,
                    dismissal_text="not out",
                    is_out=False,
                ),
                BowlingScorecard(
                    innings_id=inn1.id,
                    match_id=m_live.id,
                    player_id=bumrah.id,
                    player_name="Jasprit Bumrah",
                    bowling_order=1,
                    overs=Decimal("10.0"),
                    maidens=1,
                    runs=42,
                    wickets=3,
                ),
            ]
        )

        db.add(
            BallByBall(
                match_id=m_live.id,
                innings_id=inn2.id,
                innings_number=2,
                over_number=44,
                ball_number=6,
                bowler_name="Pat Cummins",
                batsman_id=kohli.id,
                batsman_name="Virat Kohli",
                runs=4,
                is_wicket=False,
                is_four=True,
                commentary="Crisp cover drive to the boundary!",
            )
        )

        db.add_all(
            [
                PointsTable(
                    tournament_id=tourney.id,
                    team_id=aus.id,
                    played=2,
                    won=1,
                    lost=1,
                    points=2,
                    nrr=Decimal("0.450"),
                ),
                PointsTable(
                    tournament_id=tourney.id,
                    team_id=ind.id,
                    played=2,
                    won=1,
                    lost=1,
                    points=2,
                    nrr=Decimal("0.820"),
                ),
                PointsTable(
                    tournament_id=tourney.id,
                    team_id=eng.id,
                    played=2,
                    won=0,
                    lost=2,
                    points=0,
                    nrr=Decimal("-1.250"),
                ),
            ]
        )
        db.commit()
        yield db
    finally:
        db.close()
        engine.dispose()


@pytest.fixture()
def client(test_db_session: Session):
    """FastAPI TestClient wired to the isolated test DB session."""
    app = create_app()

    def override_get_db():
        yield test_db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c


def test_health_and_cors(client: TestClient):
    resp = client.get("/api/health", headers={"Origin": "http://localhost:4200"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "UP"
    assert body["database"] == "UP"
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:4200"


def test_list_matches_filtering_scores_and_ticket_url(client: TestClient):
    resp = client.get("/api/matches")
    assert resp.status_code == 200
    matches = resp.json()
    assert len(matches) == 3
    # LIVE match sorted first and score computed from innings
    live = matches[0]
    assert live["status"] == "LIVE"
    assert live["team1Code"] == "IND"
    assert live["team2Code"] == "AUS"
    assert live["team1Score"] == "249/3 (45.0 ov)"
    assert live["team2Score"] == "290/7 (50.0 ov)"
    assert "India+vs+Australia+Champions+Series+2026+cricket+match+tickets" in live["ticketUrl"]

    # Status filter
    resp_upc = client.get("/api/matches?status=UPCOMING")
    assert resp_upc.status_code == 200
    assert len(resp_upc.json()) == 1
    assert resp_upc.json()[0]["status"] == "UPCOMING"

    # Search filter
    resp_search = client.get("/api/matches?status=ALL&search=ENG")
    assert resp_search.status_code == 200
    assert len(resp_search.json()) == 2


def test_atomic_view_count_increment(client: TestClient):
    resp = client.post("/api/matches/1/view")
    assert resp.status_code == 200
    assert resp.json() == {"matchId": 1, "viewCount": 11}

    resp2 = client.post("/api/matches/1/view")
    assert resp2.status_code == 200
    assert resp2.json() == {"matchId": 1, "viewCount": 12}

    resp_404 = client.post("/api/matches/9999/view")
    assert resp_404.status_code == 404


def test_match_details_full_and_partial_no_500(client: TestClient):
    # Full live match
    resp = client.get("/api/matches/1/details")
    assert resp.status_code == 200
    data = resp.json()
    assert data["match"]["id"] == 1
    assert len(data["innings"]) == 2
    assert len(data["innings"][1]["battingScorecard"]) == 1
    assert data["innings"][1]["battingScorecard"][0]["playerName"] == "Virat Kohli"
    assert len(data["innings"][0]["bowlingScorecard"]) == 1
    assert len(data["recentBalls"]) == 1
    assert data["recentBalls"][0]["isFour"] is True

    # Partial innings without scorecards (Match 2)
    resp_partial = client.get("/api/matches/2/details")
    assert resp_partial.status_code == 200
    partial_data = resp_partial.json()
    assert len(partial_data["innings"]) == 1
    assert partial_data["innings"][0]["battingScorecard"] == []
    assert partial_data["recentBalls"] == []

    # Upcoming match with zero innings (Match 3)
    resp_upc = client.get("/api/matches/3/details")
    assert resp_upc.status_code == 200
    assert resp_upc.json()["innings"] == []


def test_player_profile_and_div_by_zero_safety(client: TestClient):
    # Not-out centurion (0 dismissals -> battingAverage safe 0.0, highestScoreDisplay = "112*")
    resp_kohli = client.get("/api/players/1/profile")
    assert resp_kohli.status_code == 200
    k = resp_kohli.json()
    assert k["name"] == "Virat Kohli"
    assert k["matchesPlayed"] == 1
    assert k["totalRuns"] == 112
    assert k["highestScore"] == 112
    assert k["highestScoreDisplay"] == "112*"
    assert k["battingAverage"] == 0.0
    assert k["hundreds"] == 1
    assert k["strikeRate"] == 114.29

    # Bowler stats
    resp_bumrah = client.get("/api/players/2/profile")
    assert resp_bumrah.status_code == 200
    b = resp_bumrah.json()
    assert b["wickets"] == 3
    assert b["bestBowlingFigures"] == "3/42"
    assert b["economyRate"] == 4.2
    assert b["bowlingAverage"] == 14.0

    # Zero balls faced & zero overs bowled edge case
    resp_rookie = client.get("/api/players/3/profile")
    assert resp_rookie.status_code == 200
    r = resp_rookie.json()
    assert r["strikeRate"] == 0.0
    assert r["battingAverage"] == 0.0
    assert r["economyRate"] == 0.0


def test_points_table_ordering(client: TestClient):
    resp = client.get("/api/points-table")
    assert resp.status_code == 200
    rows = resp.json()
    assert len(rows) == 3
    # Both IND and AUS have 2 points; IND has higher NRR (0.820 > 0.450)
    assert rows[0]["teamCode"] == "IND"
    assert rows[0]["position"] == 1
    assert rows[1]["teamCode"] == "AUS"
    assert rows[1]["position"] == 2
    assert rows[2]["teamCode"] == "ENG"
    assert rows[2]["position"] == 3


def test_sync_service_resilience_and_idempotency(test_db_session: Session):
    # 1. Without API key and without fallback -> SKIPPED, no fake matches created
    svc = SyncService(
        settings=Settings(
            database_url="sqlite:///:memory:",
            cricket_api_key="",
            sync_seed_on_empty=False,
        )
    )
    res_skip = svc.sync_matches(test_db_session, allow_fallback=False)
    assert res_skip.status == "SKIPPED"
    assert res_skip.syncedCount == 0

    # 2. Explicit fallback -> seeds ONLY non-live fixtures and is idempotent on second run
    res_seed1 = svc.sync_matches(test_db_session, allow_fallback=True)
    assert res_seed1.status == "FALLBACK_SEEDED"
    assert res_seed1.syncedCount == 3
    res_seed2 = svc.sync_matches(test_db_session, allow_fallback=True)
    assert res_seed2.syncedCount == 0
    assert res_seed2.updatedCount == 3

    # Ensure zero seeded matches were fabricated as LIVE
    live_seeded = test_db_session.execute(
        text("SELECT COUNT(*) FROM matches WHERE external_id LIKE 'ref-%' AND status = 'LIVE'")
    ).scalar()
    assert live_seeded == 0

    # 3. External API timeout resilience
    svc_with_key = SyncService(
        settings=Settings(
            database_url="sqlite:///:memory:",
            cricket_api_key="demo-key",
            cricket_api_base_url="https://api.cricapi.com/v1",
        )
    )
    with patch("app.services.sync_service.httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.get.side_effect = (
            httpx.ReadTimeout("timed out")
        )
        res_timeout = svc_with_key.sync_matches(test_db_session)
        assert res_timeout.status == "TIMEOUT"
        assert res_timeout.syncedCount == 0

    # 4. Real CricAPI format with reversed teamInfo and "Kuwait,Jersey Inning 1"
    from unittest.mock import MagicMock

    ok_resp = MagicMock(status_code=200)
    ok_resp.json.return_value = {
        "status": "success",
        "data": [
            {
                "id": "ext-kw-jer-1",
                "name": "Kuwait vs Jersey, 7th Match, ICC Qualifier 2026",
                "matchType": "t20",
                "status": "Jersey won by 4 wkts",
                "venue": "Kirtipur",
                "dateTimeGMT": "2026-12-07T03:15:00",
                "teams": ["Kuwait", "Jersey"],
                "teamInfo": [
                    {"name": "Jersey", "shortname": "JER"},
                    {"name": "Kuwait", "shortname": "KUW"},
                ],
                "score": [
                    {"r": 175, "w": 7, "o": 50, "inning": "kuwait Inning 1"},
                    {"r": 178, "w": 6, "o": 39.3, "inning": "Kuwait,Jersey Inning 1"},
                ],
                "series_id": "ser-1",
                "matchStarted": True,
                "matchEnded": True,
            }
        ],
    }
    with patch("app.services.sync_service.httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.get.return_value = ok_resp
        res_ok = svc_with_key.sync_matches(test_db_session)
        assert res_ok.status == "SUCCESS"
        assert res_ok.syncedCount == 1


def test_defensive_schema_fallback_without_optional_tables_or_views():
    """Ensure endpoints work without 500s when optional tables/views are absent or columns vary."""
    engine = build_engine("sqlite:///:memory:", echo=False)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE teams (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    code TEXT
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE matches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT,
                    team1_id INTEGER,
                    team2_id INTEGER,
                    venue_name TEXT,
                    match_status TEXT,
                    status_note TEXT,
                    view_count INTEGER DEFAULT 0
                )
                """
            )
        )
        conn.execute(
            text("INSERT INTO teams (id, name, code) VALUES (1, 'Mumbai Indians', 'MI'), (2, 'Chennai Super Kings', 'CSK')")
        )
        conn.execute(
            text(
                "INSERT INTO matches (id, title, team1_id, team2_id, venue_name, match_status, status_note) "
                "VALUES (1, 'MI vs CSK', 1, 2, 'Wankhede Stadium', 'FINISHED', 'MI won by 4 wickets')"
            )
        )

    schema_inspector.invalidate(engine)
    LocalSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = LocalSession()
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    try:
        with TestClient(app) as c:
            res_list = c.get("/api/matches")
            assert res_list.status_code == 200
            items = res_list.json()
            assert len(items) == 1
            assert items[0]["team1Code"] == "MI"
            assert items[0]["status"] == "COMPLETED"
            assert items[0]["statusText"] == "MI won by 4 wickets"

            res_details = c.get("/api/matches/1/details")
            assert res_details.status_code == 200
            assert res_details.json()["innings"] == []
            assert res_details.json()["recentBalls"] == []

            res_pts = c.get("/api/points-table")
            assert res_pts.status_code == 200
            assert res_pts.json() == []
    finally:
        db.close()
        engine.dispose()
