"""Player profile and career statistics REST endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.player import PlayerProfileResponse
from app.services.player_service import PlayerService

router = APIRouter(prefix="/players", tags=["Players"])

_player_service = PlayerService()


@router.get("/{player_id}/profile", response_model=PlayerProfileResponse)
def get_player_profile(
    player_id: int,
    db: Session = Depends(get_db),
) -> PlayerProfileResponse:
    """Return player biography and computed career batting & bowling statistics."""
    return _player_service.get_player_profile(db, player_id)
