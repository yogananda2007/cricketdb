"""Points table REST endpoints."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.points_table import PointsTableEntryResponse
from app.services.match_service import MatchService

router = APIRouter(prefix="/points-table", tags=["Points Table"])

_match_service = MatchService()


@router.get("", response_model=list[PointsTableEntryResponse])
def get_points_table(
    tournamentId: Optional[int] = Query(
        default=None,
        description="Optional tournament ID filter",
    ),
    db: Session = Depends(get_db),
) -> list[PointsTableEntryResponse]:
    """Return tournament standings ordered by points and net run rate (NRR)."""
    return _match_service.get_points_table(db, tournament_id=tournamentId)
