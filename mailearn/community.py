"""maishift's aggregate per-chart statistics, by rating band.

For each chart, how many players in a rating band have reached each rank (their best score,
latest sync within 90 days). These are counts, not player data: groups under 5 players come
back suppressed. We store one band per player's rating, refreshed daily.
"""

from __future__ import annotations

import json
import sqlite3
import time

from .maishift_client import Maishift, MaishiftError

# maishift's "coarse" bands: 13000-13500, 13500-14000, then 250 wide up to 17000. Nothing below
# 13000: those players use the lowest band, and their fitted skill absorbs the gap (skill.py).
MIN_RATING, MAX_RATING = 13000, 17000
LEVEL_RANGE = (120, 150)  # constants x10 worth fetching: below 12.0 nearly everyone is near SSS+
REFRESH = 86400
CALL_COST, REFILL_PER_S = 15, 2.0

# Buckets in maishift's counts that split a chart's players by best score, lowest first, with the
# achievement each starts at. All Perfects are taken out of the score buckets into their own; a
# plain AP is counted as SSS (it is almost always SSS+, so this errs low). FULL_COMBO and
# FULL_COMBO_PLUS overlap the score buckets and are ignored.
RANK_KEYS = [("LT_94", 0.0), ("AAA", 94.0), ("S", 97.0), ("S_PLUS", 98.0), ("SS", 99.0),
             ("SS_PLUS", 99.5), ("SSS", 100.0), ("ALL_PERFECT", 100.0),
             ("SSS_PLUS_WITHOUT_AP", 100.5), ("ALL_PERFECT_PLUS", 100.5)]
THRESHOLDS = (97.0, 98.0, 99.0, 99.5, 100.0, 100.5)


def band_for(rating: int | None) -> tuple[int, int] | None:
    if not rating:
        return None
    rating = min(max(rating, MIN_RATING), MAX_RATING - 1)
    if rating < 14000:
        lo = rating // 500 * 500
        return lo, lo + 500
    lo = rating // 250 * 250
    return lo, lo + 250


def reach_counts(counts: dict) -> tuple[int, dict[float, int]]:
    """(players, {threshold: players whose best is at or above it}) for S ... SSS+."""
    total = sum(counts.get(k, 0) or 0 for k, _ in RANK_KEYS)
    out = {}
    for t in THRESHOLDS:
        out[t] = sum(counts.get(k, 0) or 0 for k, start in RANK_KEYS if start >= t)
    return total, out


def sync_band(con: sqlite3.Connection, ms: Maishift, region: str, band: tuple[int, int],
              sleep=time.sleep, now: float | None = None) -> int:
    """Fetch every constant in LEVEL_RANGE for one band (about 30 calls, 450 units), paced to the
    rate limit. Returns the number of charts stored. Partial failures keep what was stored."""
    levels = [r[0] for r in con.execute(
        "SELECT DISTINCT CAST(ROUND(internal_level*10) AS INTEGER) FROM charts"
        " WHERE region=? AND internal_level*10 BETWEEN ? AND ? ORDER BY 1", (region, *LEVEL_RANGE))]
    stored = 0
    for i, lv in enumerate(levels):
        if i:
            sleep(CALL_COST / REFILL_PER_S)  # stay under the 2 units/s refill
        for attempt in range(3):
            try:
                data = ms.level_charts(region, lv, band)
                break
            except MaishiftError as e:
                if e.status == 429 and attempt < 2:
                    sleep(e.retry_after or 10)
                    continue
                raise
        t = time.time() if now is None else now
        rows = [(region, band[0], band[1], c["chartId"], c["players"] or 0, int(bool(c.get("suppressed"))),
                 json.dumps(c.get("counts") or {}), t) for c in data.get("charts", [])]
        con.executemany("INSERT OR REPLACE INTO chart_stats VALUES (?,?,?,?,?,?,?,?)", rows)  # autocommit
        stored += len(rows)
    con.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (f"stats_synced:{region}:{band[0]}", str(time.time())))
    return stored


def bands_needed(con: sqlite3.Connection, now: float | None = None) -> list[tuple[str, tuple[int, int]]]:
    """(region, band) pairs some player is in whose stats are missing or older than a day."""
    now = time.time() if now is None else now
    out = set()
    for region, total in con.execute(
            "SELECT region, SUM(rating) FROM records WHERE in_best IS NOT NULL GROUP BY player_id, region"
            ).fetchall():
        band = band_for(total)
        if not band:
            continue
        row = con.execute("SELECT v FROM meta WHERE k=?", (f"stats_synced:{region}:{band[0]}",)).fetchone()
        if not row or now - float(row[0]) > REFRESH:
            out.add((region, band))
    return sorted(out)


def load(con: sqlite3.Connection, region: str, band: tuple[int, int], min_players: int = 10) -> dict[int, dict]:
    """chart_id -> (players, {threshold: players at or above it}) for charts with enough players."""
    out = {}
    for r in con.execute("SELECT chart_id, suppressed, counts FROM chart_stats"
                         " WHERE region=? AND band_from=?", (region, band[0])):
        if r["suppressed"]:
            continue
        total, above = reach_counts(json.loads(r["counts"]))
        if total >= min_players:
            out[r["chart_id"]] = (total, above)
    return out
