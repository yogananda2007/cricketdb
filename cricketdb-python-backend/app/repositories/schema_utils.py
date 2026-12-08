"""Data access utilities for schema-resilient querying and safe value extraction."""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any, Mapping

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import schema_inspector

logger = logging.getLogger(__name__)


def pick_value(
    row: Mapping[str, Any] | None, *keys: str, default: Any = None
) -> Any:
    """Return the first non-None value matching any candidate key (case-insensitive)."""
    if not row:
        return default
    lowered: dict[str, Any] | None = None
    for key in keys:
        if key in row and row[key] is not None:
            return row[key]
        if lowered is None:
            lowered = {str(k).lower(): v for k, v in row.items()}
        val = lowered.get(key.lower())
        if val is not None:
            return val
    return default


def safe_int(value: Any, default: int = 0) -> int:
    """Convert value to int safely without raising on None or malformed strings."""
    if value is None or value == "":
        return default
    try:
        if isinstance(value, bool):
            return int(value)
        return int(float(value))
    except (TypeError, ValueError):
        return default


def safe_float(value: Any, default: float = 0.0) -> float:
    """Convert value to float safely without raising on None, Decimal, or strings."""
    if value is None or value == "":
        return default
    try:
        if isinstance(value, Decimal):
            return float(value)
        return float(value)
    except (TypeError, ValueError):
        return default


def safe_bool(value: Any, default: bool = False) -> bool:
    """Convert database tinyint/boolean/string values to bool safely."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "t"}
    return default


def safe_str(value: Any, default: str | None = None) -> str | None:
    """Convert value to stripped string or return default if empty/None."""
    if value is None:
        return default
    text_val = str(value).strip()
    return text_val if text_val else default


def overs_to_decimal_balls(overs_value: Any) -> int:
    """Convert cricket overs notation (e.g., 4.3 -> 27 balls) to total legal balls."""
    if overs_value is None or overs_value == "":
        return 0
    try:
        s = str(overs_value).strip()
        if "." in s:
            whole_str, frac_str = s.split(".", 1)
            whole = int(whole_str or 0)
            balls = int(frac_str[:1] or 0)
            balls = min(max(balls, 0), 5)
            return whole * 6 + balls
        return int(float(s)) * 6
    except (TypeError, ValueError):
        return 0


def balls_to_overs_str(total_balls: int) -> str:
    """Convert total legal balls back to cricket overs notation (e.g., 27 -> '4.3')."""
    if total_balls <= 0:
        return "0.0"
    completed_overs, rem_balls = divmod(total_balls, 6)
    return f"{completed_overs}.{rem_balls}"


def format_overs_str(overs_value: Any) -> str:
    """Format an overs value cleanly as 'X.Y' string."""
    if overs_value is None or overs_value == "":
        return "0.0"
    if isinstance(overs_value, Decimal):
        overs_value = float(overs_value)
    if isinstance(overs_value, (int, float)):
        s = f"{overs_value:.1f}"
        return s
    return str(overs_value).strip() or "0.0"


def safe_fetch_all(
    db: Session,
    table_name: str,
    where_clause: str | None = None,
    params: dict[str, Any] | None = None,
    order_by: str | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Execute a defensive SELECT * on an existing table/view, returning [] on absence."""
    if not schema_inspector.has_relation(db, table_name):
        return []
    sql = f"SELECT * FROM {table_name}"
    if where_clause:
        sql += f" WHERE {where_clause}"
    if order_by:
        sql += f" ORDER BY {order_by}"
    if limit is not None and limit > 0:
        sql += f" LIMIT {int(limit)}"
    try:
        rows = db.execute(text(sql), params or {}).mappings().all()
        return [dict(r) for r in rows]
    except SQLAlchemyError as exc:
        logger.warning("Query failed on %s: %s", table_name, exc)
        return []


def filter_existing_columns(
    db: Session, table_name: str, payload: dict[str, Any]
) -> dict[str, Any]:
    """Filter a write payload dictionary to columns actually present on `table_name`."""
    cols = schema_inspector.get_columns(db, table_name)
    if not cols:
        return payload
    return {k: v for k, v in payload.items() if k.lower() in cols}
