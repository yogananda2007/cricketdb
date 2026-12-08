"""Pydantic v2 DTO schemas for tournament points table standings."""

from __future__ import annotations

from typing import Optional

from app.schemas.match import CricketBaseSchema


class PointsTableEntryResponse(CricketBaseSchema):
    """Single team standing row returned by `GET /api/points-table`."""

    id: int
    tournamentId: Optional[int] = None
    tournamentName: Optional[str] = None
    groupName: Optional[str] = None
    position: Optional[int] = None
    teamId: Optional[int] = None
    teamName: str = "Unknown Team"
    teamCode: str = "TBD"
    teamLogoUrl: Optional[str] = None
    played: int = 0
    won: int = 0
    lost: int = 0
    tied: int = 0
    noResult: int = 0
    points: int = 0
    nrr: float = 0.0
