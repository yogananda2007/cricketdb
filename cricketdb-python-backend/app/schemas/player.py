"""Pydantic v2 DTO schemas for player profile and career statistics."""

from __future__ import annotations

from datetime import date
from typing import Optional

from app.schemas.match import CricketBaseSchema


class PlayerProfileResponse(CricketBaseSchema):
    """Player biography and computed career batting & bowling statistics."""

    id: int
    externalId: Optional[str] = None
    name: str
    fullName: Optional[str] = None
    teamId: Optional[int] = None
    teamName: Optional[str] = None
    teamCode: Optional[str] = None
    country: Optional[str] = None
    role: Optional[str] = None
    battingStyle: Optional[str] = None
    bowlingStyle: Optional[str] = None
    dateOfBirth: Optional[date | str] = None
    birthPlace: Optional[str] = None
    imageUrl: Optional[str] = None
    bio: Optional[str] = None

    # Career batting statistics
    matchesPlayed: int = 0
    inningsBatted: int = 0
    totalRuns: int = 0
    highestScore: int = 0
    highestScoreDisplay: str = "0"
    notOuts: int = 0
    battingAverage: float = 0.0
    strikeRate: float = 0.0
    hundreds: int = 0
    fifties: int = 0
    fours: int = 0
    sixes: int = 0

    # Career bowling statistics
    inningsBowled: int = 0
    oversBowled: str = "0.0"
    runsConceded: int = 0
    wickets: int = 0
    bestBowlingFigures: str = "0/0"
    bowlingAverage: float = 0.0
    economyRate: float = 0.0
    fiveWicketHauls: int = 0
