"""Idempotent initial database seeder for CricketDB Flask Web."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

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


def seed_database_if_empty(db: Session) -> bool:
    """Seed realistic cricket showcase data if no teams/matches exist yet."""
    existing_count = db.execute(select(func.count(Match.id))).scalar() or 0
    if existing_count > 0:
        return False

    # 1. Teams
    teams = {
        "IND": Team(name="India", short_name="IND", code="IND", country="India", primary_color="#1d4ed8"),
        "AUS": Team(name="Australia", short_name="AUS", code="AUS", country="Australia", primary_color="#eab308"),
        "ENG": Team(name="England", short_name="ENG", code="ENG", country="England", primary_color="#dc2626"),
        "SA": Team(name="South Africa", short_name="SA", code="SA", country="South Africa", primary_color="#15803d"),
        "NZ": Team(name="New Zealand", short_name="NZ", code="NZ", country="New Zealand", primary_color="#334155"),
        "SL": Team(name="Sri Lanka", short_name="SL", code="SL", country="Sri Lanka", primary_color="#0369a1"),
    }
    db.add_all(teams.values())
    db.flush()

    # 2. Venues
    wankhede = Venue(name="Wankhede Stadium", city="Mumbai", country="India", capacity=33108, pitch_type="Batting friendly")
    mcg = Venue(name="Melbourne Cricket Ground", city="Melbourne", country="Australia", capacity=100024, pitch_type="True bounce")
    lords = Venue(name="Lord's Cricket Ground", city="London", country="England", capacity=31100, pitch_type="Seam & swing")
    oval = Venue(name="Kensington Oval", city="Bridgetown", country="Barbados", capacity=28000, pitch_type="Balanced")
    db.add_all([wankhede, mcg, lords, oval])
    db.flush()

    # 3. Tournaments
    champions_cup = Tournament(
        name="ICC Champions Cup 2026",
        short_name="CC26",
        season="2026",
        format="ODI",
        is_active=True,
    )
    t20_classic = Tournament(
        name="World T20 Legends Showcase",
        short_name="WT20S",
        season="2026",
        format="T20I",
        is_active=True,
    )
    db.add_all([champions_cup, t20_classic])
    db.flush()

    # 4. Players (rich set for Profiles, Comparison, and Fantasy XI Builder)
    players_data = [
        ("kohli", "Virat Kohli", "IND", "India", "Batsman", "Right-hand bat", "Right-arm medium", date(1988, 11, 5), "Delhi", 10.5, "Modern ODI chase master and former India captain with elite consistency across formats."),
        ("rohit", "Rohit Sharma", "IND", "India", "Batsman", "Right-hand bat", "Right-arm offbreak", date(1987, 4, 30), "Nagpur", 10.0, "Explosive opening batter known for effortless timing and record ODI double centuries."),
        ("pant", "Rishabh Pant", "IND", "India", "Wicketkeeper", "Left-hand bat", None, date(1997, 10, 4), "Roorkee", 9.0, "Fearless left-handed wicketkeeper-batter capable of turning games in a single session."),
        ("hardik", "Hardik Pandya", "IND", "India", "Allrounder", "Right-hand bat", "Right-arm fast-medium", date(1993, 10, 11), "Surat", 9.5, "Dynamic pace-bowling allrounder providing late-overs power hitting and crucial breakthroughs."),
        ("bumrah", "Jasprit Bumrah", "IND", "India", "Bowler", "Right-hand bat", "Right-arm fast", date(1993, 12, 6), "Ahmedabad", 10.0, "Premier all-format pace spearhead renowned for lethal yorkers and deceptive slower balls."),
        ("jadeja", "Ravindra Jadeja", "IND", "India", "Allrounder", "Left-hand bat", "Slow left-arm orthodox", date(1988, 12, 6), "NavagamGhed", 9.0, "Three-dimensional left-arm spinning allrounder and athletic boundary fielder."),
        ("smith", "Steve Smith", "AUS", "Australia", "Batsman", "Right-hand bat", "Legbreak googly", date(1989, 6, 2), "Sydney", 9.5, "Unorthodox run machine and tactician excelling under pressure in big tournaments."),
        ("head", "Travis Head", "AUS", "Australia", "Batsman", "Left-hand bat", "Right-arm offbreak", date(1993, 12, 29), "Adelaide", 9.5, "Aggressive left-hander known for counter-attacking hundreds in tournament finals."),
        ("inglis", "Josh Inglis", "AUS", "Australia", "Wicketkeeper", "Right-hand bat", None, date(1995, 3, 4), "Leeds", 8.0, "Crisp stroke-maker and sharp gloveman across white-ball formats."),
        ("cummins", "Pat Cummins", "AUS", "Australia", "Bowler", "Right-hand bat", "Right-arm fast", date(1993, 5, 8), "Westmead", 9.5, "Australian skipper and relentless fast bowler with high-leverage wicket-taking ability."),
        ("starc", "Mitchell Starc", "AUS", "Australia", "Bowler", "Left-hand bat", "Left-arm fast", date(1990, 1, 30), "Baulkham Hills", 9.0, "Express left-arm quick capable of swinging the new ball at 145+ km/h."),
        ("maxwell", "Glenn Maxwell", "AUS", "Australia", "Allrounder", "Right-hand bat", "Right-arm offbreak", date(1988, 10, 14), "Kew", 9.0, "360-degree middle-order game-changer and handy off-spin option."),
        ("root", "Joe Root", "ENG", "England", "Batsman", "Right-hand bat", "Right-arm offbreak", date(1990, 12, 30), "Sheffield", 9.5, "Classy anchor and England's all-time leading Test and white-ball run-scorer."),
        ("buttler", "Jos Buttler", "ENG", "England", "Wicketkeeper", "Right-hand bat", None, date(1990, 9, 8), "Taunton", 9.5, "Innovative white-ball captain and destructive finisher against pace and spin."),
        ("archer", "Jofra Archer", "ENG", "England", "Bowler", "Right-hand bat", "Right-arm fast", date(1995, 4, 1), "Bridgetown", 8.5, "High-pace strike bowler with steep bounce and pinpoint death bowling."),
        ("rabada", "Kagiso Rabada", "SA", "South Africa", "Bowler", "Left-hand bat", "Right-arm fast", date(1995, 5, 25), "Johannesburg", 9.0, "South Africa's pace leader combining pace, seam movement, and strike rate."),
        ("klassen", "Heinrich Klaasen", "SA", "South Africa", "Wicketkeeper", "Right-hand bat", None, date(1991, 7, 30), "Pretoria", 9.0, "Explosive middle-order power hitter dominant against spin bowling."),
        ("kane", "Kane Williamson", "NZ", "New Zealand", "Batsman", "Right-hand bat", "Right-arm offbreak", date(1990, 8, 8), "Tauranga", 9.5, "Composed New Zealand batter and master of tempo in multi-team events."),
    ]
    players: dict[str, Player] = {}
    for key, name, tcode, country, role, bat_style, bowl_style, dob, bplace, credits, bio in players_data:
        p = Player(
            external_id=f"player-{key}",
            name=name,
            full_name=name,
            team_id=teams[tcode].id,
            country=country,
            role=role,
            batting_style=bat_style,
            bowling_style=bowl_style,
            date_of_birth=dob,
            birth_place=bplace,
            fantasy_credits=credits,
            bio=bio,
        )
        players[key] = p
        db.add(p)
    db.flush()

    # 5. Matches (1 Demo Live Showcase, 2 Completed Classics, 2 Upcoming Fixtures)
    m_live = Match(
        external_id="demo-live-cc26-sf1",
        title="India vs Australia - Semi-Final Showcase",
        match_number="Semi-Final 1",
        format="T20I",
        tournament_id=t20_classic.id,
        venue_id=wankhede.id,
        venue_name="Wankhede Stadium, Mumbai",
        team1_id=teams["IND"].id,
        team2_id=teams["AUS"].id,
        team1_score=None,  # Computed dynamically from innings!
        team2_score=None,
        status="LIVE",
        status_text="India need 24 runs in 18 balls (Demo Live Showcase)",
        toss_summary="India won the toss and elected to bowl",
        match_date=datetime(2026, 12, 8, 19, 30, 0),
        view_count=1428,
        team1_votes=68,
        team2_votes=32,
    )
    m_comp1 = Match(
        external_id="hist-t20wc24-final",
        title="India vs South Africa, T20 World Cup 2024 Final",
        match_number="Final",
        format="T20I",
        tournament_id=t20_classic.id,
        venue_id=oval.id,
        venue_name="Kensington Oval, Bridgetown",
        team1_id=teams["IND"].id,
        team2_id=teams["SA"].id,
        team1_score="176/7 (20.0 ov)",
        team2_score="169/8 (20.0 ov)",
        status="COMPLETED",
        status_text="India won by 7 runs",
        result="India won by 7 runs",
        toss_summary="India won the toss and elected to bat",
        man_of_the_match="Virat Kohli",
        match_date=datetime(2024, 6, 29, 14, 30, 0),
        view_count=5920,
        team1_votes=55,
        team2_votes=45,
    )
    m_comp2 = Match(
        external_id="hist-cc26-m2",
        title="Australia vs England, Group A Match 4",
        match_number="Match 4",
        format="ODI",
        tournament_id=champions_cup.id,
        venue_id=lords.id,
        venue_name="Lord's Cricket Ground, London",
        team1_id=teams["AUS"].id,
        team2_id=teams["ENG"].id,
        team1_score="312/6 (50.0 ov)",
        team2_score="289/9 (50.0 ov)",
        status="COMPLETED",
        status_text="Australia won by 23 runs",
        result="Australia won by 23 runs",
        toss_summary="England won the toss and elected to bowl",
        man_of_the_match="Travis Head",
        match_date=datetime(2026, 11, 28, 10, 30, 0),
        view_count=2140,
        team1_votes=51,
        team2_votes=49,
    )
    m_upc1 = Match(
        external_id="upc-cc26-m7",
        title="India vs England, Group A Match 7",
        match_number="Match 7",
        format="ODI",
        tournament_id=champions_cup.id,
        venue_id=wankhede.id,
        venue_name="Wankhede Stadium, Mumbai",
        team1_id=teams["IND"].id,
        team2_id=teams["ENG"].id,
        status="UPCOMING",
        status_text="Starts Dec 14, 14:00 IST",
        match_date=datetime(2026, 12, 14, 14, 0, 0),
        view_count=412,
        team1_votes=64,
        team2_votes=36,
    )
    m_upc2 = Match(
        external_id="upc-cc26-m8",
        title="Australia vs New Zealand, Trans-Tasman Clash",
        match_number="Match 8",
        format="ODI",
        tournament_id=champions_cup.id,
        venue_id=mcg.id,
        venue_name="Melbourne Cricket Ground, Melbourne",
        team1_id=teams["AUS"].id,
        team2_id=teams["NZ"].id,
        status="UPCOMING",
        status_text="Starts Dec 18, 09:00 IST",
        match_date=datetime(2026, 12, 18, 9, 0, 0),
        view_count=318,
        team1_votes=58,
        team2_votes=42,
    )
    db.add_all([m_live, m_comp1, m_comp2, m_upc1, m_upc2])
    db.flush()

    # 6. Innings & Scorecards for Match 1 (Live Showcase) and Match 2 & 3
    live_inn1 = Innings(
        match_id=m_live.id, innings_number=1,
        batting_team_id=teams["AUS"].id, bowling_team_id=teams["IND"].id,
        total_runs=188, wickets=6, overs=Decimal("20.0"), extras=8, is_completed=True,
    )
    live_inn2 = Innings(
        match_id=m_live.id, innings_number=2,
        batting_team_id=teams["IND"].id, bowling_team_id=teams["AUS"].id,
        total_runs=165, wickets=3, overs=Decimal("17.0"), extras=5, is_completed=False,
    )
    comp1_inn1 = Innings(
        match_id=m_comp1.id, innings_number=1,
        batting_team_id=teams["IND"].id, bowling_team_id=teams["SA"].id,
        total_runs=176, wickets=7, overs=Decimal("20.0"), extras=6, is_completed=True,
    )
    comp1_inn2 = Innings(
        match_id=m_comp1.id, innings_number=2,
        batting_team_id=teams["SA"].id, bowling_team_id=teams["IND"].id,
        total_runs=169, wickets=8, overs=Decimal("20.0"), extras=7, is_completed=True,
    )
    comp2_inn1 = Innings(
        match_id=m_comp2.id, innings_number=1,
        batting_team_id=teams["AUS"].id, bowling_team_id=teams["ENG"].id,
        total_runs=312, wickets=6, overs=Decimal("50.0"), extras=14, is_completed=True,
    )
    comp2_inn2 = Innings(
        match_id=m_comp2.id, innings_number=2,
        batting_team_id=teams["ENG"].id, bowling_team_id=teams["AUS"].id,
        total_runs=289, wickets=9, overs=Decimal("50.0"), extras=11, is_completed=True,
    )
    db.add_all([live_inn1, live_inn2, comp1_inn1, comp1_inn2, comp2_inn1, comp2_inn2])
    db.flush()

    # Batting scorecards
    db.add_all([
        # Live Match Innings 1 (AUS)
        BattingScorecard(innings_id=live_inn1.id, match_id=m_live.id, player_id=players["head"].id, player_name="Travis Head", batting_order=1, runs=64, balls=36, fours=7, sixes=3, dismissal_text="c Pant b Bumrah", is_out=True),
        BattingScorecard(innings_id=live_inn1.id, match_id=m_live.id, player_id=players["smith"].id, player_name="Steve Smith", batting_order=2, runs=42, balls=33, fours=4, sixes=1, dismissal_text="b Jadeja", is_out=True),
        BattingScorecard(innings_id=live_inn1.id, match_id=m_live.id, player_id=players["maxwell"].id, player_name="Glenn Maxwell", batting_order=3, runs=49, balls=24, fours=4, sixes=4, dismissal_text="c Kohli b Hardik", is_out=True),
        BattingScorecard(innings_id=live_inn1.id, match_id=m_live.id, player_id=players["inglis"].id, player_name="Josh Inglis", batting_order=4, runs=25, balls=17, fours=2, sixes=1, dismissal_text="not out", is_out=False),
        # Live Match Innings 2 (IND)
        BattingScorecard(innings_id=live_inn2.id, match_id=m_live.id, player_id=players["rohit"].id, player_name="Rohit Sharma", batting_order=1, runs=54, balls=31, fours=5, sixes=4, dismissal_text="c Inglis b Starc", is_out=True),
        BattingScorecard(innings_id=live_inn2.id, match_id=m_live.id, player_id=players["kohli"].id, player_name="Virat Kohli", batting_order=2, runs=68, balls=43, fours=7, sixes=2, dismissal_text="not out", is_out=False),
        BattingScorecard(innings_id=live_inn2.id, match_id=m_live.id, player_id=players["pant"].id, player_name="Rishabh Pant", batting_order=3, runs=21, balls=14, fours=2, sixes=1, dismissal_text="b Cummins", is_out=True),
        BattingScorecard(innings_id=live_inn2.id, match_id=m_live.id, player_id=players["hardik"].id, player_name="Hardik Pandya", batting_order=4, runs=17, balls=10, fours=1, sixes=1, dismissal_text="not out", is_out=False),
        # Completed Match 1 (IND vs SA)
        BattingScorecard(innings_id=comp1_inn1.id, match_id=m_comp1.id, player_id=players["kohli"].id, player_name="Virat Kohli", batting_order=1, runs=76, balls=59, fours=6, sixes=2, dismissal_text="c Rabada b Jansen", is_out=True),
        BattingScorecard(innings_id=comp1_inn1.id, match_id=m_comp1.id, player_id=players["rohit"].id, player_name="Rohit Sharma", batting_order=2, runs=9, balls=5, fours=2, sixes=0, dismissal_text="c Klaasen b Maharaj", is_out=True),
        BattingScorecard(innings_id=comp1_inn2.id, match_id=m_comp1.id, player_id=players["klassen"].id, player_name="Heinrich Klaasen", batting_order=1, runs=52, balls=27, fours=2, sixes=5, dismissal_text="c Pant b Hardik", is_out=True),
        # Completed Match 2 (AUS vs ENG)
        BattingScorecard(innings_id=comp2_inn1.id, match_id=m_comp2.id, player_id=players["head"].id, player_name="Travis Head", batting_order=1, runs=118, balls=94, fours=12, sixes=4, dismissal_text="c Buttler b Archer", is_out=True),
        BattingScorecard(innings_id=comp2_inn1.id, match_id=m_comp2.id, player_id=players["smith"].id, player_name="Steve Smith", batting_order=2, runs=82, balls=89, fours=7, sixes=0, dismissal_text="not out", is_out=False),
        BattingScorecard(innings_id=comp2_inn2.id, match_id=m_comp2.id, player_id=players["root"].id, player_name="Joe Root", batting_order=1, runs=94, balls=98, fours=8, sixes=1, dismissal_text="b Cummins", is_out=True),
        BattingScorecard(innings_id=comp2_inn2.id, match_id=m_comp2.id, player_id=players["buttler"].id, player_name="Jos Buttler", batting_order=2, runs=66, balls=48, fours=5, sixes=3, dismissal_text="c Smith b Starc", is_out=True),
    ])

    # Bowling scorecards
    db.add_all([
        BowlingScorecard(innings_id=live_inn1.id, match_id=m_live.id, player_id=players["bumrah"].id, player_name="Jasprit Bumrah", bowling_order=1, overs=Decimal("4.0"), maidens=0, runs=24, wickets=2),
        BowlingScorecard(innings_id=live_inn1.id, match_id=m_live.id, player_id=players["hardik"].id, player_name="Hardik Pandya", bowling_order=2, overs=Decimal("4.0"), maidens=0, runs=38, wickets=2),
        BowlingScorecard(innings_id=live_inn1.id, match_id=m_live.id, player_id=players["jadeja"].id, player_name="Ravindra Jadeja", bowling_order=3, overs=Decimal("4.0"), maidens=0, runs=31, wickets=1),
        BowlingScorecard(innings_id=live_inn2.id, match_id=m_live.id, player_id=players["cummins"].id, player_name="Pat Cummins", bowling_order=1, overs=Decimal("4.0"), maidens=0, runs=34, wickets=1),
        BowlingScorecard(innings_id=live_inn2.id, match_id=m_live.id, player_id=players["starc"].id, player_name="Mitchell Starc", bowling_order=2, overs=Decimal("3.0"), maidens=0, runs=31, wickets=1),
        BowlingScorecard(innings_id=comp1_inn2.id, match_id=m_comp1.id, player_id=players["bumrah"].id, player_name="Jasprit Bumrah", bowling_order=1, overs=Decimal("4.0"), maidens=0, runs=18, wickets=2),
        BowlingScorecard(innings_id=comp1_inn2.id, match_id=m_comp1.id, player_id=players["hardik"].id, player_name="Hardik Pandya", bowling_order=2, overs=Decimal("3.0"), maidens=0, runs=20, wickets=3),
        BowlingScorecard(innings_id=comp1_inn1.id, match_id=m_comp1.id, player_id=players["rabada"].id, player_name="Kagiso Rabada", bowling_order=1, overs=Decimal("4.0"), maidens=0, runs=36, wickets=1),
        BowlingScorecard(innings_id=comp2_inn1.id, match_id=m_comp2.id, player_id=players["archer"].id, player_name="Jofra Archer", bowling_order=1, overs=Decimal("10.0"), maidens=0, runs=58, wickets=3),
        BowlingScorecard(innings_id=comp2_inn2.id, match_id=m_comp2.id, player_id=players["cummins"].id, player_name="Pat Cummins", bowling_order=1, overs=Decimal("10.0"), maidens=1, runs=49, wickets=3),
        BowlingScorecard(innings_id=comp2_inn2.id, match_id=m_comp2.id, player_id=players["starc"].id, player_name="Mitchell Starc", bowling_order=2, overs=Decimal("10.0"), maidens=0, runs=54, wickets=4),
    ])

    # 7. Ball-by-Ball Commentary & Over Progression for Live Match (powering commentary + worm/manhattan chart)
    balls = [
        # Innings 1 sample overs for chart progression
        BallByBall(match_id=m_live.id, innings_number=1, over_number=1, ball_number=4, bowler_name="Jasprit Bumrah", batsman_name="Travis Head", runs=4, is_four=True, commentary="Short of a length, punched cleanly past point for four."),
        BallByBall(match_id=m_live.id, innings_number=1, over_number=3, ball_number=2, bowler_name="Hardik Pandya", batsman_name="Travis Head", runs=6, is_six=True, commentary="Picked up off the hips and deposited deep into the stands!"),
        BallByBall(match_id=m_live.id, innings_number=1, over_number=6, ball_number=5, bowler_name="Ravindra Jadeja", batsman_name="Steve Smith", runs=4, is_four=True, commentary="Inside-out lofted drive over extra cover."),
        BallByBall(match_id=m_live.id, innings_number=1, over_number=10, ball_number=3, bowler_name="Ravindra Jadeja", batsman_name="Steve Smith", runs=0, is_wicket=True, commentary="OUT! Arm ball skids through and castles the off stump!"),
        BallByBall(match_id=m_live.id, innings_number=1, over_number=15, ball_number=1, bowler_name="Hardik Pandya", batsman_name="Glenn Maxwell", runs=6, is_six=True, commentary="Switch-hit over backward point for a massive six!"),
        BallByBall(match_id=m_live.id, innings_number=1, over_number=19, ball_number=6, bowler_name="Jasprit Bumrah", batsman_name="Travis Head", runs=0, is_wicket=True, commentary="OUT! Seams away late, edge carried safely to Pant!"),
        # Innings 2 recent overs
        BallByBall(match_id=m_live.id, innings_number=2, over_number=14, ball_number=3, bowler_name="Pat Cummins", batsman_name="Rishabh Pant", runs=0, is_wicket=True, commentary="OUT! Heavy cutter jags back and clips the top of off!"),
        BallByBall(match_id=m_live.id, innings_number=2, over_number=15, ball_number=5, bowler_name="Glenn Maxwell", batsman_name="Virat Kohli", runs=4, is_four=True, commentary="Trademark whip through mid-wicket, races to the rope."),
        BallByBall(match_id=m_live.id, innings_number=2, over_number=16, ball_number=2, bowler_name="Mitchell Starc", batsman_name="Hardik Pandya", runs=6, is_six=True, commentary="Full slot ball launched straight down the ground for 94 meters!"),
        BallByBall(match_id=m_live.id, innings_number=2, over_number=16, ball_number=4, bowler_name="Mitchell Starc", batsman_name="Virat Kohli", runs=4, is_four=True, commentary="Glorious lofted extra-cover drive, one bounce over the cushions."),
        BallByBall(match_id=m_live.id, innings_number=2, over_number=16, ball_number=6, bowler_name="Mitchell Starc", batsman_name="Virat Kohli", runs=2, commentary="Wristy flick into the deep square pocket, sprints back for two."),
        BallByBall(match_id=m_live.id, innings_number=2, over_number=17, ball_number=1, bowler_name="Pat Cummins", batsman_name="Hardik Pandya", runs=1, commentary="Hard length outside off, steered down to third man."),
        BallByBall(match_id=m_live.id, innings_number=2, over_number=17, ball_number=2, bowler_name="Pat Cummins", batsman_name="Virat Kohli", runs=4, is_four=True, commentary="Walks across and threads the gap behind square for four!"),
    ]
    db.add_all(balls)

    # 8. Points Table (ICC Champions Cup 2026)
    db.add_all([
        PointsTable(tournament_id=champions_cup.id, team_id=teams["IND"].id, played=4, won=4, lost=0, points=8, nrr=Decimal("1.482")),
        PointsTable(tournament_id=champions_cup.id, team_id=teams["AUS"].id, played=4, won=3, lost=1, points=6, nrr=Decimal("0.915")),
        PointsTable(tournament_id=champions_cup.id, team_id=teams["SA"].id, played=4, won=2, lost=2, points=4, nrr=Decimal("0.240")),
        PointsTable(tournament_id=champions_cup.id, team_id=teams["NZ"].id, played=4, won=2, lost=2, points=4, nrr=Decimal("-0.115")),
        PointsTable(tournament_id=champions_cup.id, team_id=teams["ENG"].id, played=4, won=1, lost=3, points=2, nrr=Decimal("-0.680")),
        PointsTable(tournament_id=champions_cup.id, team_id=teams["SL"].id, played=4, won=0, lost=4, points=0, nrr=Decimal("-1.540")),
    ])

    # 9. Series Squads
    for key in ("kohli", "rohit", "pant", "hardik", "bumrah", "jadeja"):
        db.add(SeriesSquad(
            tournament_id=champions_cup.id,
            team_id=teams["IND"].id,
            player_id=players[key].id,
            role=players[key].role,
            is_captain=(key == "rohit"),
            is_wicket_keeper=(key == "pant"),
        ))
    for key in ("head", "smith", "inglis", "cummins", "starc", "maxwell"):
        db.add(SeriesSquad(
            tournament_id=champions_cup.id,
            team_id=teams["AUS"].id,
            player_id=players[key].id,
            role=players[key].role,
            is_captain=(key == "cummins"),
            is_wicket_keeper=(key == "inglis"),
        ))

    # 10. Cricket News Articles
    db.add_all([
        NewsArticle(
            title="Kohli & Hardik Anchor Tense Run Chase at Wankhede Showcase",
            summary="Chasing 189 under lights, India rode on Virat Kohli's unbeaten 68 to stay ahead in the final three overs.",
            content="Under electric floodlights in Mumbai, India's chase caught fire after Rohit Sharma's 31-ball 54 set the tempo inside the powerplay. Virat Kohli anchored the middle overs with clinical placement before Hardik Pandya struck crucial boundaries against pace.",
            author="CricketDB Editorial",
            category="Match Report",
        ),
        NewsArticle(
            title="Inside the Numbers: Why Death-Over Economy Decides White-Ball Finals",
            summary="A look at how Jasprit Bumrah and Mitchell Starc separate contenders from champions in overs 16 to 20.",
            content="Data from recent multi-team tournaments reveals that teams conceding under 8.5 runs per over in the final four overs win nearly 74% of close defenses. Pace variation and hard lengths into the pitch remain the highest-leverage weapons.",
            author="Analytics Desk",
            category="Stats Spotlight",
        ),
        NewsArticle(
            title="Champions Cup 2026: Qualification Scenarios Ahead of Final Round",
            summary="With India and Australia surging ahead on Net Run Rate, South Africa and New Zealand battle for the remaining semi-final spot.",
            content="With one round of group fixtures remaining, Net Run Rate could prove decisive between South Africa (+0.240) and New Zealand (-0.115). England must win big against India to keep mathematical hopes alive.",
            author="Tournament Wire",
            category="Series Preview",
        ),
    ])

    db.commit()
    return True
