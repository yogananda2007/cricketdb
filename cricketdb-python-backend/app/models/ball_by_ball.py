"""Ball-by-ball commentary ORM model."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class BallByBall(Base):
    """Represents a single delivery and commentary entry in a match."""

    __tablename__ = "ball_by_ball"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    innings_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("innings.id", ondelete="CASCADE"), nullable=True, index=True
    )
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    over_number: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ball_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    bowler_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("players.id", ondelete="SET NULL"), nullable=True
    )
    bowler_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    batsman_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("players.id", ondelete="SET NULL"), nullable=True
    )
    batsman_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    extras: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    extra_type: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    is_wicket: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    wicket_type: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    is_four: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_six: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    commentary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime, server_default=func.now(), nullable=True
    )
