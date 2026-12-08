"""Pydantic v2 DTO schemas for matches, scorecards, ball-by-ball, and sync."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class CricketBaseSchema(BaseModel):
    """Base Pydantic v2 schema configured for ORM attribute serialization."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class MatchSummaryResponse(CricketBaseSchema):
    """Match summary returned by `/api/matches` and nested in match details."""

    id: int
    externalId: Optional[str] = None
    title: Optional[str] = None
    matchNumber: Optional[str] = None
    format: Optional[str] = None
    tournamentId: Optional[int] = None
    tournamentName: Optional[str] = None
    team1Id: Optional[int] = None
    team1Name: str = "TBD"
    team1Code: str = "TBD"
    team1Score: Optional[str] = None
    team1LogoUrl: Optional[str] = None
    team2Id: Optional[int] = None
    team2Name: str = "TBD"
    team2Code: str = "TBD"
    team2Score: Optional[str] = None
    team2LogoUrl: Optional[str] = None
    status: str = "UPCOMING"
    statusText: Optional[str] = None
    result: Optional[str] = None
    venue: Optional[str] = None
    venueCity: Optional[str] = None
    matchDate: Optional[datetime | str] = None
    viewCount: int = 0
    ticketUrl: str = ""


class BattingScorecardItem(CricketBaseSchema):
    """Single batter row inside an innings batting scorecard."""

    id: Optional[int] = None
    playerId: Optional[int] = None
    playerName: str = "Unknown Batter"
    battingOrder: int = 1
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    strikeRate: float = 0.0
    dismissalText: Optional[str] = None
    isOut: bool = False
    isCaptain: bool = False
    isWicketKeeper: bool = False


class BowlingScorecardItem(CricketBaseSchema):
    """Single bowler row inside an innings bowling scorecard."""

    id: Optional[int] = None
    playerId: Optional[int] = None
    playerName: str = "Unknown Bowler"
    bowlingOrder: int = 1
    overs: str = "0.0"
    maidens: int = 0
    runs: int = 0
    wickets: int = 0
    economy: float = 0.0
    wides: int = 0
    noBalls: int = 0
    dotBalls: int = 0


class InningsDetailResponse(CricketBaseSchema):
    """Detailed innings object including batting and bowling scorecards."""

    id: int
    inningsNumber: int = 1
    battingTeamId: Optional[int] = None
    battingTeamName: Optional[str] = None
    battingTeamCode: Optional[str] = None
    bowlingTeamId: Optional[int] = None
    bowlingTeamName: Optional[str] = None
    bowlingTeamCode: Optional[str] = None
    totalRuns: int = 0
    wickets: int = 0
    overs: str = "0.0"
    extras: int = 0
    wides: int = 0
    noBalls: int = 0
    byes: int = 0
    legByes: int = 0
    runRate: float = 0.0
    target: Optional[int] = None
    isDeclared: bool = False
    isCompleted: bool = False
    scoreSummary: str = "0/0 (0.0 ov)"
    battingScorecard: list[BattingScorecardItem] = Field(default_factory=list)
    bowlingScorecard: list[BowlingScorecardItem] = Field(default_factory=list)


class BallByBallItem(CricketBaseSchema):
    """Delivery commentary entry returned in `recentBalls`."""

    id: Optional[int] = None
    inningsNumber: int = 1
    overNumber: int = 0
    ballNumber: int = 1
    bowlerId: Optional[int] = None
    bowlerName: Optional[str] = None
    batsmanId: Optional[int] = None
    batsmanName: Optional[str] = None
    runs: int = 0
    extras: int = 0
    extraType: Optional[str] = None
    isWicket: bool = False
    wicketType: Optional[str] = None
    isFour: bool = False
    isSix: bool = False
    commentary: Optional[str] = None


class MatchDetailsResponse(CricketBaseSchema):
    """Full match center response returned by `GET /api/matches/{match_id}/details`."""

    match: MatchSummaryResponse
    innings: list[InningsDetailResponse] = Field(default_factory=list)
    recentBalls: list[BallByBallItem] = Field(default_factory=list)


class MatchViewResponse(CricketBaseSchema):
    """Response returned after atomically incrementing a match view count."""

    matchId: int
    viewCount: int


class SyncSummaryResponse(CricketBaseSchema):
    """Response returned by `POST /api/matches/sync`."""

    syncedCount: int = 0
    updatedCount: int = 0
    status: str = "SUCCESS"
    message: Optional[str] = None
    source: Optional[str] = None
