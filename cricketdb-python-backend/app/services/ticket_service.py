"""Dynamic Google ticket search URL generator."""

from __future__ import annotations

from urllib.parse import quote_plus


def build_ticket_search_url(
    team1: str | None,
    team2: str | None,
    tournament: str | None = None,
) -> str:
    """Build a Google search URL for match tickets using `quote_plus`.

    Formats `"{team1} vs {team2} {tournament} cricket match tickets"` while
    collapsing missing team or tournament values cleanly.
    """
    t1 = (team1 or "").strip() or "Cricket"
    t2 = (team2 or "").strip() or "Team"
    tourney = (tournament or "").strip()

    if tourney:
        query = f"{t1} vs {t2} {tourney} cricket match tickets"
    else:
        query = f"{t1} vs {t2} cricket match tickets"

    return f"https://www.google.com/search?q={quote_plus(query)}"
