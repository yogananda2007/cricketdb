"""Points table ORM model."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class PointsTable(Base):
    """Represents a team's standing in a tournament points table."""

    __tablename__ = "points_table"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tournament_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("tournaments.id", ondelete="CASCADE"), nullable=True, index=True
    )
    team_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=True, index=True
    )
    group_name: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    position: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    played: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    won: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lost: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tied: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    no_result: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    nrr: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False, default=Decimal("0.000"))
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=True
    )
