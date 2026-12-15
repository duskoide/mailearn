"""Daily privacy housekeeping (maishift Developer Terms §6).

A player can disconnect mailearn on maishift's side without ever visiting mailearn again. We
check each player's grant once a day; when maishift no longer grants access, the player is
marked as needing to log in again. maishift's token endpoint answers a revoked grant and an
expired one the same way (invalid_grant), so we can't tell a deliberate disconnect from a lapsed
login: data is deleted after RELOGIN_GRACE_DAYS without a new login.
"""

from __future__ import annotations

import sqlite3
import time

from .maishift_client import Maishift

RELOGIN_GRACE_DAYS = 30
CHECK_EVERY = 86400  # seconds between checks per player


def check_connections(con: sqlite3.Connection, ms: Maishift, now: float | None = None, limit: int = 50) -> dict:
    """Check players not checked in the last day. Returns counts only (no ids in logs)."""
    now = time.time() if now is None else now
    due = [r[0] for r in con.execute(
        "SELECT player_id FROM players WHERE needs_relogin=0 AND (access_checked_at IS NULL OR access_checked_at < ?)"
        " ORDER BY access_checked_at IS NOT NULL, access_checked_at LIMIT ?", (now - CHECK_EVERY, limit))]
    out = {"checked": 0, "lost": 0, "errors": 0}
    for pid in due:
        try:
            ok = ms.check_connection(con, pid)
        except Exception:  # outage, rate limit, network: try again next round
            out["errors"] += 1
            continue
        out["checked"] += 1
        out["lost"] += not ok
    return out


def purge_disconnected(con: sqlite3.Connection, now: float | None = None) -> int:
    """Delete players whose maishift access has been gone for the grace period (cascades to all data)."""
    now = time.time() if now is None else now
    cur = con.execute("DELETE FROM players WHERE needs_relogin=1 AND relogin_since < ?",
                      (now - RELOGIN_GRACE_DAYS * 86400,))
    return cur.rowcount
