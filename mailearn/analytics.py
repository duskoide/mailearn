"""Read-only analyses, always scoped to one player.

Every aggregate carries its sample size (plays, notes) so the UI can grey out thin cells.
Error rate = (Great + Good + Miss) / notes of that type: per note, so charts with more slides
don't look worse just because they have more of them.
"""

from __future__ import annotations

import sqlite3

from .scoring import NOTE_TYPES

GROUPS = {
    "difficulty": ("p.difficulty",),
    "level": ("p.difficulty", "p.level"),
    "constant": ("p.difficulty", "p.internal_level"),
}


def note_type_stats(con: sqlite3.Connection, player_id: str, group: str = "difficulty") -> list[dict]:
    cols = GROUPS[group]
    names = [c.split(".")[1] for c in cols]
    sel = ", ".join(f"{c} AS {n}" for c, n in zip(cols, names))
    per_type = ", ".join(
        f"SUM(CASE WHEN j.note_type='{t}' THEN j.critical+j.perfect+j.great+j.good+j.miss END) AS {t}_notes,"
        f" SUM(CASE WHEN j.note_type='{t}' THEN j.great END) AS {t}_great,"
        f" SUM(CASE WHEN j.note_type='{t}' THEN j.good END) AS {t}_good,"
        f" SUM(CASE WHEN j.note_type='{t}' THEN j.miss END) AS {t}_miss"
        for t in NOTE_TYPES
    )
    rows = con.execute(
        f"""SELECT {sel}, COUNT(DISTINCT p.key) AS plays, {per_type}
            FROM plays_charted p JOIN judgments j ON j.player_id = p.player_id AND j.play_key = p.key
            WHERE p.player_id = ? GROUP BY {", ".join(cols)} ORDER BY {", ".join(reversed(cols))}""",
        (player_id,),
    ).fetchall()
    # One row per play here (judgments has 4-5 rows per play, which would weight averages).
    loss = {
        tuple(r[:-6]): r[-6:]
        for r in con.execute(
            f"""SELECT {sel}, {", ".join(f"AVG(l.{t})" for t in NOTE_TYPES)}, AVG(p.achievement)
                FROM plays_charted p JOIN play_loss l ON l.player_id = p.player_id AND l.play_key = p.key
                WHERE p.player_id = ? GROUP BY {", ".join(cols)}""",
            (player_id,),
        ).fetchall()
    }
    out = []
    for r in rows:
        d = dict(r)
        g = tuple(d[n] for n in names)
        item = {n: d[n] for n in names}
        per_play = loss.get(g, [None] * 6)
        item.update(plays=d["plays"], avgAchievement=per_play[5], noteTypes={})
        for i, t in enumerate(NOTE_TYPES):
            notes = d[f"{t}_notes"] or 0
            errs = sum(d[f"{t}_{k}"] or 0 for k in ("great", "good", "miss"))
            item["noteTypes"][t] = {
                "notes": notes, "great": d[f"{t}_great"] or 0, "good": d[f"{t}_good"] or 0,
                "miss": d[f"{t}_miss"] or 0,
                "errorRate": errs / notes if notes else None,
                "avgLoss": per_play[i],  # achievement % lost per play
            }
        out.append(item)
    return out


def timing(con: sqlite3.Connection, player_id: str) -> dict:
    rows = con.execute(
        """SELECT difficulty, COUNT(*) AS plays, SUM(fast) AS fast, SUM(late) AS late
           FROM plays WHERE player_id = ? GROUP BY difficulty""", (player_id,)).fetchall()
    by = [dict(r) | {"fastShare": r["fast"] / (r["fast"] + r["late"]) if (r["fast"] or 0) + (r["late"] or 0) else None}
          for r in rows]
    f = sum(r["fast"] or 0 for r in by)
    l = sum(r["late"] or 0 for r in by)
    return {"fast": f, "late": l, "fastShare": f / (f + l) if f + l else None, "byDifficulty": by}


def recent_plays(con: sqlite3.Connection, player_id: str, limit: int = 50) -> list[dict]:
    rows = con.execute(
        f"""SELECT p.key, p.played_at, p.track, p.title, p.chart_type, p.difficulty, p.level, p.internal_level,
                   p.jacket_hash, p.achievement, p.dx_score, p.dx_score_max, p.combo_flag, p.sync_flag,
                   p.fast, p.late, p.rating, p.rating_delta,
                   {", ".join(f"l.{t} AS loss_{t}" for t in NOTE_TYPES)},
                   l.check_dx_score, l.check_note_count, l.check_break_range
            FROM plays_charted p LEFT JOIN play_loss l ON l.player_id = p.player_id AND l.play_key = p.key
            WHERE p.player_id = ? ORDER BY p.played_at DESC, p.track DESC LIMIT ?""",
        (player_id, limit),
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["loss"] = {t: d.pop(f"loss_{t}") for t in NOTE_TYPES}
        checks = (d.pop("check_dx_score"), d.pop("check_note_count"), d.pop("check_break_range"))
        # None = nothing could be checked (e.g. no judgment table); False = a check failed.
        d["checksPassed"] = None if all(c is None for c in checks) else 0 not in checks
        out.append(d)
    return out


def records(con: sqlite3.Connection, player_id: str) -> list[dict]:
    return [dict(r) for r in con.execute(
        """SELECT region, chart_id, title, chart_type, difficulty, level, internal_level, achievement,
                  combo, sync, dx_score, dx_score_max, rating, rating_accurate, in_best
           FROM records WHERE player_id = ? ORDER BY internal_level DESC, achievement DESC""",
        (player_id,)).fetchall()]


def _rates(row: sqlite3.Row | dict) -> dict:
    out = {}
    for t in NOTE_TYPES:
        n = row[f"{t}_n"] or 0
        e = row[f"{t}_e"] or 0
        out[t] = {"notes": n, "errorRate": e / n if n else None}
    return out


_PER_TYPE = ", ".join(
    f"SUM(CASE WHEN j.note_type='{t}' THEN j.critical+j.perfect+j.great+j.good+j.miss END) AS {t}_n,"
    f" SUM(CASE WHEN j.note_type='{t}' THEN j.great+j.good+j.miss END) AS {t}_e"
    for t in NOTE_TYPES
)


def trends(con: sqlite3.Connection, player_id: str, difficulty: str | None = None,
           min_const: float | None = None, max_const: float | None = None) -> list[dict]:
    """Weekly (Monday-start, JST date) per-note-type error rates.

    Average chart constant is included: a week of harder charts will look worse, so compare
    weeks at similar constants (or filter with min/max constant and difficulty).
    """
    where, args = ["p.player_id = ?"], [player_id]
    if difficulty:
        where.append("p.difficulty = ?"); args.append(difficulty)
    if min_const is not None:
        where.append("p.internal_level >= ?"); args.append(min_const)
    if max_const is not None:
        where.append("p.internal_level <= ?"); args.append(max_const)
    w = " AND ".join(where)
    week = "date(substr(p.played_at, 1, 10), '-6 days', 'weekday 1')"
    per_play = {r["week"]: r for r in con.execute(
        f"""SELECT {week} AS week, COUNT(*) AS plays, AVG(p.achievement) AS ach, AVG(p.internal_level) AS c
            FROM plays_charted p WHERE {w} GROUP BY week""", args).fetchall()}
    out = []
    for r in con.execute(
        f"""SELECT {week} AS week, {_PER_TYPE}
            FROM plays_charted p JOIN judgments j ON j.player_id = p.player_id AND j.play_key = p.key
            WHERE {w} GROUP BY week ORDER BY week""", args).fetchall():
        pp = per_play.get(r["week"])
        out.append({"weekStart": r["week"], "plays": pp["plays"] if pp else 0,
                    "avgAchievement": pp["ach"] if pp else None, "avgInternalLevel": pp["c"] if pp else None,
                    "noteTypes": _rates(r)})
    return out


def repeats(con: sqlite3.Connection, player_id: str, min_plays: int = 2) -> list[dict]:
    """Charts played more than once: every attempt in order, with first→latest changes."""
    rows = con.execute(
        f"""SELECT p.chart_id, p.key, p.played_at, p.title, p.chart_type, p.difficulty, p.level,
                   p.internal_level, p.jacket_hash, p.achievement, p.fast, p.late, {_PER_TYPE}
            FROM plays_charted p JOIN judgments j ON j.player_id = p.player_id AND j.play_key = p.key
            WHERE p.player_id = ? AND p.chart_id IS NOT NULL
              AND p.chart_id IN (SELECT chart_id FROM plays_charted WHERE player_id = ? AND chart_id IS NOT NULL
                                 GROUP BY chart_id HAVING COUNT(*) >= ?)
            GROUP BY p.key ORDER BY p.chart_id, p.played_at, p.track""",
        (player_id, player_id, min_plays)).fetchall()
    charts: dict[int, dict] = {}
    for r in rows:
        c = charts.setdefault(r["chart_id"], {
            "chartId": r["chart_id"], "title": r["title"], "chartType": r["chart_type"],
            "difficulty": r["difficulty"], "level": r["level"], "internalLevel": r["internal_level"],
            "jacketHash": r["jacket_hash"], "attempts": []})
        c["attempts"].append({"playedAt": r["played_at"], "achievement": r["achievement"],
                              "fast": r["fast"], "late": r["late"], "noteTypes": _rates(r)})
    out = []
    for c in charts.values():
        a = c["attempts"]
        first, last = a[0], a[-1]
        c["plays"] = len(a)
        c["best"] = max((x["achievement"] for x in a if x["achievement"] is not None), default=None)
        scored = [x for x in a if x["achievement"] is not None]
        c["achievementChange"] = (scored[-1]["achievement"] - scored[0]["achievement"]) if len(scored) >= 2 else None
        c["errorRateChange"] = {
            t: (last["noteTypes"][t]["errorRate"] - first["noteTypes"][t]["errorRate"])
            if last["noteTypes"][t]["errorRate"] is not None and first["noteTypes"][t]["errorRate"] is not None
            else None for t in NOTE_TYPES}
        out.append(c)
    out.sort(key=lambda c: (-c["plays"], -(c["achievementChange"] or 0)))
    return out
