"""SQLAlchemy 2.0 ORM models for CricketDB Flask web application."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from cricket_app.database import Base


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    external_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    short_name: Mapped[str] = mapped_column(String(20), nullable=False)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    country: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    primary_color: Mapped[str] = mapped_column(String(20), default="#2563eb")
    logo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)


class Venue(Base):
    __tablename__ = "venues"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    capacity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    pitch_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)


class Tournament(Base):
    __tablename__ = "tournaments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    external_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    short_name: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    season: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    format: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Player(Base):
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    external_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, nullable=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    team_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("teams.id", ondelete="SET NULL"), nullable=True
    )
    country: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    role: Mapped[str] = mapped_column(String(60), default="Batsman")
    batting_style: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    bowling_style: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    date_of_birth: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    birth_place: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    fantasy_credits: Mapped[float] = mapped_column(Float, default=8.5)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    team = relationship("Team", foreign_keys=[team_id], lazy="joined")


class Match(Base):
    __tablename__ = "matches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    external_id: Mapped[Optional[str]] = mapped_column(String(120), unique=True, nullable=True)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    match_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    format: Mapped[str] = mapped_column(String(30), default="T20I")
    tournament_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("tournaments.id", ondelete="SET NULL"), nullable=True
    )
    venue_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("venues.id", ondelete="SET NULL"), nullable=True
    )
    venue_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    team1_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False
    )
    team2_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False
    )
    team1_score: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    team2_score: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="UPCOMING", index=True)
    status_text: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    result: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    toss_summary: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    man_of_the_match: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    match_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    view_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    team1_votes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    team2_votes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    tournament = relationship("Tournament", foreign_keys=[tournament_id], lazy="joined")
    venue = relationship("Venue", foreign_keys=[venue_id], lazy="joined")
    team1 = relationship("Team", foreign_keys=[team1_id], lazy="joined")
    team2 = relationship("Team", foreign_keys=[team2_id], lazy="joined")


class Innings(Base):
    __tablename__ = "innings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    innings_number: Mapped[int] = mapped_column(Integer, default=1)
    batting_team_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("teams.id", ondelete="SET NULL"), nullable=True
    )
    bowling_team_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("teams.id", ondelete="SET NULL"), nullable=True
    )
    total_runs: Mapped[int] = mapped_column(Integer, default=0)
    wickets: Mapped[int] = mapped_column(Integer, default=0)
    overs: Mapped[Decimal] = mapped_column(Numeric(6, 1), default=Decimal("0.0"))
    extras: Mapped[int] = mapped_column(Integer, default=0)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False)


class BattingScorecard(Base):
    __tablename__ = "batting_scorecard"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    innings_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("innings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    match_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    player_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("players.id", ondelete="SET NULL"), nullable=True, index=True
    )
    player_name: Mapped[str] = mapped_column(String(150), nullable=False)
    batting_order: Mapped[int] = mapped_column(Integer, default=1)
    runs: Mapped[int] = mapped_column(Integer, default=0)
    balls: Mapped[int] = mapped_column(Integer, default=0)
    fours: Mapped[int] = mapped_column(Integer, default=0)
    sixes: Mapped[int] = mapped_column(Integer, default=0)
    dismissal_text: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    is_out: Mapped[bool] = mapped_column(Boolean, default=False)


class BowlingScorecard(Base):
    __tablename__ = "bowling_scorecard"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    innings_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("innings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    match_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    player_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("players.id", ondelete="SET NULL"), nullable=True, index=True
    )
    player_name: Mapped[str] = mapped_column(String(150), nullable=False)
    bowling_order: Mapped[int] = mapped_column(Integer, default=1)
    overs: Mapped[Decimal] = mapped_column(Numeric(6, 1), default=Decimal("0.0"))
    maidens: Mapped[int] = mapped_column(Integer, default=0)
    runs: Mapped[int] = mapped_column(Integer, default=0)
    wickets: Mapped[int] = mapped_column(Integer, default=0)
    wides: Mapped[int] = mapped_column(Integer, default=0)
    no_balls: Mapped[int] = mapped_column(Integer, default=0)


class BallByBall(Base):
    __tablename__ = "ball_by_ball"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    innings_number: Mapped[int] = mapped_column(Integer, default=1)
    over_number: Mapped[int] = mapped_column(Integer, default=0)
    ball_number: Mapped[int] = mapped_column(Integer, default=1)
    bowler_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    batsman_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    runs: Mapped[int] = mapped_column(Integer, default=0)
    extras: Mapped[int] = mapped_column(Integer, default=0)
    is_wicket: Mapped[bool] = mapped_column(Boolean, default=False)
    is_four: Mapped[bool] = mapped_column(Boolean, default=False)
    is_six: Mapped[bool] = mapped_column(Boolean, default=False)
    commentary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class PointsTable(Base):
    __tablename__ = "points_table"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tournament_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("tournaments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    team_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False
    )
    played: Mapped[int] = mapped_column(Integer, default=0)
    won: Mapped[int] = mapped_column(Integer, default=0)
    lost: Mapped[int] = mapped_column(Integer, default=0)
    tied: Mapped[int] = mapped_column(Integer, default=0)
    no_result: Mapped[int] = mapped_column(Integer, default=0)
    points: Mapped[int] = mapped_column(Integer, default=0)
    nrr: Mapped[Decimal] = mapped_column(Numeric(6, 3), default=Decimal("0.000"))

    team = relationship("Team", foreign_keys=[team_id], lazy="joined")
    tournament = relationship("Tournament", foreign_keys=[tournament_id], lazy="joined")


class NewsArticle(Base):
    __tablename__ = "news_articles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    author: Mapped[str] = mapped_column(String(120), default="CricketDB Editorial")
    category: Mapped[str] = mapped_column(String(60), default="Match Report")
    published_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class SeriesSquad(Base):
    __tablename__ = "series_squads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tournament_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("tournaments.id", ondelete="CASCADE"), nullable=False
    )
    team_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False
    )
    player_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("players.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    is_captain: Mapped[bool] = mapped_column(Boolean, default=False)
    is_wicket_keeper: Mapped[bool] = mapped_column(Boolean, default=False)

    team = relationship("Team", foreign_keys=[team_id], lazy="joined")
    player = relationship("Player", foreign_keys=[player_id], lazy="joined")
