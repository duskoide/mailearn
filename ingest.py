"""Import mailearn collector exports into SQLite and break each play's accuracy loss down by note type.

Usage:
    python ingest.py import exports/*.json     # load collector JSON files (duplicates are skipped)
    python ingest.py summary                   # loss by difficulty x note type over all plays

Scoring (maimai DX, achievement in %):
    base   = sum(note weight x judgment factor) / sum(note weights) x 100, max 100
    bonus  = break bonus, max 1
    weights: TAP 1, HOLD 2, SLIDE 3, TOUCH 1, BREAK 5
    non-break factors: Critical/Perfect 1.0, Great 0.8, Good 0.5, Miss 0
For non-break notes, loss per note type is exact. BREAK has hidden sub-tiers that the
DX NET table does not show, so break loss is taken as the remainder:
    break_loss = (101 - achievement) - sum(non-break losses)
and checked against the min/max it could be given the break judgment counts.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "mailearn.db"

NOTE_TYPES = ["tap", "hold", "slide", "touch", "break"]
WEIGHT = {"tap": 1, "hold": 2, "slide": 3, "touch": 1, "break": 5}
NONBREAK_LOSS = {"critical": 0.0, "perfect": 0.0, "great": 0.2, "good": 0.5, "miss": 1.0}
# Per BREAK note: (min, max) loss in base points (out of 5) and in bonus share (out of 1).
BREAK_BASE_LOSS = {"critical": (0, 0), "perfect": (0, 0), "great": (1, 2.5), "good": (3, 3), "miss": (5, 5)}
BREAK_BONUS_LOSS = {"critical": (0, 0), "perfect": (0.25, 0.5), "great": (0.6, 0.6), "good": (0.7, 0.7), "miss": (1, 1)}
DX_POINTS = {"critical": 3, "perfect": 2, "great": 1, "good": 0, "miss": 0}
TOL = 0.0001  # DX NET shows achievement to 4 decimals

SCHEMA = """
CREATE TABLE IF NOT EXISTS plays (
    key TEXT PRIMARY KEY,           -- playedAt|track|title|chartType|difficulty
    source TEXT, played_at TEXT, track INTEGER,
    title TEXT, chart_type TEXT, difficulty TEXT, level TEXT, jacket_hash TEXT,
    achievement REAL, dx_score INTEGER, dx_score_max INTEGER,
    combo_flag TEXT, sync_flag TEXT, ach_new_record INTEGER, dx_new_record INTEGER,
    fast INTEGER, late INTEGER, max_combo INTEGER, total_combo INTEGER,
    max_sync INTEGER, total_sync INTEGER, rating INTEGER, rating_delta INTEGER, place TEXT,
    imported_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS judgments (
    play_key TEXT REFERENCES plays(key), note_type TEXT,
    critical INTEGER, perfect INTEGER, great INTEGER, good INTEGER, miss INTEGER,
    PRIMARY KEY (play_key, note_type)
);
CREATE TABLE IF NOT EXISTS play_loss (
    play_key TEXT PRIMARY KEY REFERENCES plays(key),
    tap REAL, hold REAL, slide REAL, touch REAL, break REAL,   -- achievement % lost per note type
    total_notes INTEGER,
    check_dx_score INTEGER,      -- 1 if recomputed DX score matches the page
    check_note_count INTEGER,    -- 1 if note total == dx_score_max/3 == total_combo
    check_break_range INTEGER    -- 1 if inferred break loss is within its possible range
);
"""


def analyse(play: dict) -> dict:
    """Per-note-type achievement loss plus consistency checks for one play."""
    j = {t: play["judgments"].get(t) for t in NOTE_TYPES}
    counts = {t: sum(j[t].values()) if j[t] else 0 for t in NOTE_TYPES}
    total_weight = sum(counts[t] * WEIGHT[t] for t in NOTE_TYPES)
    total_notes = sum(counts.values())

    loss = {}
    for t in NOTE_TYPES:
        if t == "break":
            continue
        if not j[t] or not total_weight:
            loss[t] = None if not j[t] else 0.0
            continue
        pts = sum(j[t][c] * NONBREAK_LOSS[c] for c in NONBREAK_LOSS) * WEIGHT[t]
        loss[t] = pts / total_weight * 100

    ach = play.get("achievement")
    nb = sum(v for v in loss.values() if v)
    loss["break"] = None
    check_break = None
    if ach is not None and total_weight:
        loss["break"] = max(0.0, (101 - ach) - nb) if counts["break"] else 0.0
        if counts["break"]:
            lo = hi = 0.0
            for c, n in j["break"].items():
                blo, bhi = BREAK_BASE_LOSS[c]
                plo, phi = BREAK_BONUS_LOSS[c]
                lo += n * (blo * 1 / total_weight * 100 + plo / counts["break"])
                hi += n * (bhi * 1 / total_weight * 100 + phi / counts["break"])
            implied = (101 - ach) - nb
            check_break = int(lo - TOL <= implied <= hi + TOL)

    dx = sum(j[t][c] * DX_POINTS[c] for t in NOTE_TYPES if j[t] for c in DX_POINTS)
    check_dx = int(dx == play.get("dxScore")) if play.get("dxScore") is not None else None
    expected = {play.get("dxScoreMax", 0) // 3 if play.get("dxScoreMax") else None, play.get("totalCombo")}
    expected.discard(None)
    check_count = int(expected == {total_notes}) if expected else None

    return {
        **{t: loss.get(t) for t in NOTE_TYPES},
        "total_notes": total_notes,
        "check_dx_score": check_dx,
        "check_note_count": check_count,
        "check_break_range": check_break,
    }


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA)
    return con


def cmd_import(files: list[str]) -> None:
    con = connect()
    new = dup = bad = 0
    for f in files:
        data = json.loads(Path(f).read_text(encoding="utf-8"))
        for p in data.get("plays", []):
            if con.execute("SELECT 1 FROM plays WHERE key=?", (p["key"],)).fetchone():
                dup += 1
                continue
            con.execute(
                "INSERT INTO plays VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)",
                (
                    p["key"], data.get("source"), p["playedAt"], p["track"], p["title"], p["chartType"],
                    p["difficulty"], p["level"], p.get("jacketHash"), p.get("achievement"), p.get("dxScore"),
                    p.get("dxScoreMax"), p.get("comboFlag"), p.get("syncFlag"), int(p.get("achievementNewRecord", False)),
                    int(p.get("dxScoreNewRecord", False)), p.get("fast"), p.get("late"), p.get("maxCombo"),
                    p.get("totalCombo"), p.get("maxSync"), p.get("totalSync"), p.get("rating"),
                    p.get("ratingDelta"), p.get("place"),
                ),
            )
            for t, row in (p.get("judgments") or {}).items():
                if row:
                    con.execute(
                        "INSERT INTO judgments VALUES (?,?,?,?,?,?,?)",
                        (p["key"], t, row["critical"], row["perfect"], row["great"], row["good"], row["miss"]),
                    )
            a = analyse(p)
            con.execute(
                "INSERT INTO play_loss VALUES (?,?,?,?,?,?,?,?,?,?)",
                (p["key"], *(a[t] for t in NOTE_TYPES), a["total_notes"], a["check_dx_score"],
                 a["check_note_count"], a["check_break_range"]),
            )
            failed = [k for k in ("check_dx_score", "check_note_count", "check_break_range") if a[k] == 0]
            if failed:
                bad += 1
                print(f"  CHECK FAILED {failed}: {p['title']} [{p['difficulty']}] {p['playedAt']}", file=sys.stderr)
            new += 1
    con.commit()
    print(f"imported {new} new play(s), skipped {dup} duplicate(s), {bad} failed consistency checks")


def cmd_summary() -> None:
    con = connect()
    rows = con.execute(
        """
        SELECT p.difficulty, COUNT(*), AVG(p.achievement),
               AVG(l.tap), AVG(l.hold), AVG(l.slide), AVG(l.touch), AVG(l.break)
        FROM plays p JOIN play_loss l ON l.play_key = p.key
        GROUP BY p.difficulty ORDER BY p.difficulty
        """
    ).fetchall()
    if not rows:
        print("no plays imported yet")
        return
    fmt = lambda v: f"{v:7.3f}" if v is not None else "      -"
    print(f"{'difficulty':<15}{'plays':>6}{'avg ach':>9}   avg % lost:   tap    hold   slide   touch   break")
    for d, n, ach, *ls in rows:
        print(f"{d:<15}{n:>6}{ach:>9.4f}{'':>15}" + " ".join(fmt(v) for v in ls))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("import").add_argument("files", nargs="+")
    sub.add_parser("summary")
    args = ap.parse_args()
    cmd_import(args.files) if args.cmd == "import" else cmd_summary()


if __name__ == "__main__":
    main()
