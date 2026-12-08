"""Match center REST endpoints."""

from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.match import (
    MatchDetailsResponse,
    MatchSummaryResponse,
    MatchViewResponse,
    SyncSummaryResponse,
)
from app.services.match_service import MatchService
from app.services.sync_service import SyncService

router = APIRouter(prefix="/matches", tags=["Matches"])

_match_service = MatchService()


@router.get("", response_model=list[MatchSummaryResponse])
def list_matches(
    status: Literal["ALL", "LIVE", "UPCOMING", "COMPLETED"] = Query(
        default="ALL",
        description="Filter matches by status (ALL, LIVE, UPCOMING, COMPLETED)",
    ),
    search: Optional[str] = Query(
        default=None,
        description="Case-insensitive search across teams, codes, tournament, or venue",
    ),
    db: Session = Depends(get_db),
) -> list[MatchSummaryResponse]:
    """List matches with optional status filter, search, formatted scores, and ticketUrl."""
    return _match_service.list_matches(db, status=status, search=search)


@router.post("/sync", response_model=SyncSummaryResponse)
def sync_matches(
    allowFallback: bool = Query(
        default=False,
        description="When true, seed non-live reference fixtures if external API returns empty",
    ),
    db: Session = Depends(get_db),
) -> SyncSummaryResponse:
    """Trigger external cricket API synchronization and idempotent DB upsert."""
    return SyncService().sync_matches(db, allow_fallback=allowFallback)


@router.post("/{match_id}/view", response_model=MatchViewResponse)
def increment_match_view(
    match_id: int,
    db: Session = Depends(get_db),
) -> MatchViewResponse:
    """Atomically increment a match's view count and return the updated count."""
    return _match_service.increment_view_count(db, match_id)


@router.get("/{match_id}/details", response_model=MatchDetailsResponse)
def get_match_details(
    match_id: int,
    db: Session = Depends(get_db),
) -> MatchDetailsResponse:
    """Return full match summary, innings batting/bowling scorecards, and recent balls."""
    return _match_service.get_match_details(db, match_id)
