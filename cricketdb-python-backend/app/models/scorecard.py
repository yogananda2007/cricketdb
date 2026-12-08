"""Batting and bowling scorecard ORM models."""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class BattingScorecard(Base):
    """Represents a batter's performance in a match innings."""

    __tablename__ = "batting_scorecard"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    innings_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("innings.id", ondelete="CASCADE"), nullable=True, index=True
    )
    match_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("matches.id", ondelete="CASCADE"), nullable=True, index=True
    )
    player_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("players.id", ondelete="SET NULL"), nullable=True, index=True
    )
    player_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    batting_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    balls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fours: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sixes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    strike_rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(7, 2), nullable=True)
    dismissal_text: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    is_out: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_captain: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_wicket_keeper: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class BowlingScorecard(Base):
    """Represents a bowler's performance in a match innings."""

    __tablename__ = "bowling_scorecard"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    innings_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("innings.id", ondelete="CASCADE"), nullable=True, index=True
    )
    match_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("matches.id", ondelete="CASCADE"), nullable=True, index=True
    )
    player_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("players.id", ondelete="SET NULL"), nullable=True, index=True
    )
    player_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    bowling_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    overs: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 1), nullable=True, default=0)
    maidens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    wickets: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    economy: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 2), nullable=True)
    wides: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    no_balls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    dot_balls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
