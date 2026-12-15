"""Chart recommendations from a player's own best scores (maishift records) and plays.

1. Rating: which charts would raise DX rating most, at a target the player can realistically
   reach (played charts: a rank their usual score reaches, or the next rank when it is close to
   their own best on that chart; unplayed charts: what they usually score at that constant).
2. Underperforming: charts where the player's best is furthest below what they usually score
   at that chart constant, with a per-note-type diagnosis when we have judgment data.

"Expected achievement" is the player's own curve: a running median of their best scores
by chart constant, forced to be non-increasing, plus a per-difficulty offset (e.g. a player who
is weaker on Re:MASTER than on EXPERT at the same constant), shrunk toward 0 when data is thin.
"""

from __future__ import annotations

import bisect
import math
import sqlite3
import statistics
from dataclasses import dataclass

from .scoring import NOTE_TYPES

# (min achievement %, rank, coefficient). Verified against maishift's per-record ratings.
RANKS = [
    (100.5, "SSS+", 22.4), (100.0, "SSS", 21.6), (99.5, "SS+", 21.1), (99.0, "SS", 20.8),
    (98.0, "S+", 20.3), (97.0, "S", 20.0), (94.0, "AAA", 16.8), (90.0, "AA", 15.2),
    (80.0, "A", 13.6), (75.0, "BBB", 12.0), (70.0, "BB", 11.2), (60.0, "B", 9.6),
    (50.0, "C", 8.0), (0.0, "D", 0.0),
]
# Achievements just under a threshold have their own coefficient.
SPECIAL = {100.4999: 22.2, 99.9999: 21.4, 98.9999: 20.6, 96.9999: 17.6, 79.9999: 12.8}
TARGET_RANKS = [r for r in RANKS if r[0] >= 97.0]  # S and above: where rating is earned
AP = ("ALL_PERFECT", "ALL_PERFECT_PLUS")
WINDOW = 0.3          # ± chart constant for the running median
MIN_POINTS = 5
STRETCH = 0.75        # achievement % above expectation still shown, labelled "stretch"
# "Close": reaching the next rank means winning back at most this share of the achievement still
# lost on the chart (101 - best). 98.8 -> 99.0 is 8% of 2.2 lost; 100.2 -> 100.5 is 37% of 0.8,
# far harder than its +0.3 looks.
CLOSE_SHARE = 0.3
UNPLAYED_LIMIT = 10   # "try something new" suggestions returned besides `limit` played ones


def effort(ach: float, target: float) -> float:
    """Share of the currently lost achievement (out of 101) that must be won back."""
    return (target - ach) / max(101.0 - ach, 1e-6)
NEGLECTED = -6.0      # residual (achievement %) below which a record is "replay to update"


def rank_of(ach: float) -> str:
    return next(name for t, name, _ in RANKS if ach >= t)


def chart_rating(const: float, ach: float, all_perfect: bool = False) -> int:
    coef = SPECIAL.get(round(ach, 4)) or next(k for t, _, k in RANKS if ach >= t)
    return math.floor(const * min(ach, 100.5) * coef / 100) + (1 if all_perfect else 0)


# ---- expected-achievement curve ------------------------------------------------
def _pava_nonincreasing(ys: list[float], ws: list[float]) -> list[float]:
    blocks: list[list[float]] = []  # [value, weight, count]
    for y, w in zip(ys, ws):
        blocks.append([y, w, 1])
        while len(blocks) > 1 and blocks[-2][0] < blocks[-1][0]:
            v2, w2, n2 = blocks.pop()
            v1, w1, n1 = blocks.pop()
            blocks.append([(v1 * w1 + v2 * w2) / (w1 + w2), w1 + w2, n1 + n2])
    out: list[float] = []
    for v, _, n in blocks:
        out += [v] * n
    return out


@dataclass
class Curve:
    xs: list[float]
    ys: list[float]
    slope_tail: float  # achievement % per +1.0 constant beyond the data

    def __call__(self, const: float) -> float:
        if not self.xs:
            return float("nan")
        if const <= self.xs[0]:
            return self.ys[0]
        if const >= self.xs[-1]:
            return max(50.0, self.ys[-1] + self.slope_tail * (const - self.xs[-1]))
        i = bisect.bisect_right(self.xs, const)
        x0, x1, y0, y1 = self.xs[i - 1], self.xs[i], self.ys[i - 1], self.ys[i]
        return y0 + (y1 - y0) * (const - x0) / (x1 - x0)


def fit_curve(points: list[tuple[float, float]]) -> Curve:
    """Running median of (constant, achievement), made non-increasing in constant."""
    pts = sorted(points)
    if not pts:
        return Curve([], [], 0.0)
    consts = [c for c, _ in pts]
    lo, hi = round(consts[0], 1), round(consts[-1], 1)
    xs, ys, ws = [], [], []
    g = lo
    while g <= hi + 1e-9:
        w = WINDOW
        vals = [a for c, a in pts if abs(c - g) <= w + 1e-9]
        while len(vals) < MIN_POINTS and w < 1.0:
            w += 0.1
            vals = [a for c, a in pts if abs(c - g) <= w + 1e-9]
        if vals:
            xs.append(round(g, 1))
            ys.append(min(101.0, statistics.median(vals)))
            ws.append(len(vals))
        g += 0.1
    ys = _pava_nonincreasing(ys, ws)
    # tail slope from the last 1.0 of constant, at least -1%/level and at most -8%/level
    k = next((i for i, x in enumerate(xs) if x >= xs[-1] - 1.0), 0)
    span = xs[-1] - xs[k]
    slope = (ys[-1] - ys[k]) / span if span > 0 else -3.0
    return Curve(xs, ys, min(-1.0, max(-8.0, slope)))


def _player_records(con: sqlite3.Connection, pid: str) -> list[sqlite3.Row]:
    return con.execute(
        """SELECT r.*, c.version, c.jacket_hash
           FROM records r LEFT JOIN charts c ON c.region = r.region AND c.chart_id = r.chart_id
           WHERE r.player_id = ? AND r.internal_level IS NOT NULL""", (pid,)).fetchall()


@dataclass
class Model:
    curve: Curve
    offsets: dict[str, dict]  # difficulty -> {"offset", "n"}
    lo: float                 # lowest constant the curve is fitted on

    def expected(self, const: float, difficulty: str) -> float:
        return min(101.0, self.curve(const) + self.offsets.get(difficulty, {}).get("offset", 0.0))


def fit_model(records: list[sqlite3.Row]) -> Model:
    if not records:
        return Model(Curve([], [], 0.0), {}, 0.0)
    best = sorted(r["internal_level"] for r in records if r["in_best"])
    top = max(r["internal_level"] for r in records)
    # Fit where the player actually plays near their limit: from 1.0 below the lower quartile
    # of their rating charts upward. Easy charts are all ~100.5% (or one forgotten attempt) and
    # say nothing about current skill; a few low-constant new-version charts in the best 15
    # shouldn't drag the window down, hence the quartile rather than the minimum.
    q1 = best[len(best) // 4] if best else top
    lo = max(1.0, q1 - 1.0)
    pts = [(r["internal_level"], r["achievement"]) for r in records if r["internal_level"] >= lo]
    curve = fit_curve(pts)
    resid: dict[str, list[float]] = {}
    for r in records:
        if r["internal_level"] >= lo:
            resid.setdefault(r["difficulty"], []).append(r["achievement"] - curve(r["internal_level"]))
    offsets = {}
    for d, rs in resid.items():
        n = len(rs)
        raw = statistics.median(rs)
        offsets[d] = {"offset": raw * n / (n + 10), "n": n, "rawMedian": raw}  # shrink thin groups
    return Model(curve, offsets, lo)


# ---- rating recommendations ---------------------------------------------------------
def _gain(pools: dict, pool: str, new_rating: int, current: int | None, in_best: bool) -> int:
    """How much total rating rises if this chart's rating becomes new_rating."""
    if in_best:
        return max(0, new_rating - (current or 0))
    return max(0, new_rating - pools[pool]["floor"])


def _ladder(pools: dict, pool: str, const: float, ach: float | None, ap: bool,
            current: int | None, in_best: bool) -> list[dict]:
    """Rating gain at every rank from S to SSS+ (ascending); reached ranks gain nothing."""
    out = []
    for t, name, _ in reversed(TARGET_RANKS):
        r = chart_rating(const, t, ap)
        reached = ach is not None and ach >= t
        out.append({"rank": name, "achievement": t, "rating": r, "reached": reached,
                    "gain": 0 if reached else _gain(pools, pool, r, current, in_best)})
    return out


def _pools(con: sqlite3.Connection, pid: str, region: str, records: list[sqlite3.Row]) -> dict:
    maxv = con.execute("SELECT MAX(version) FROM charts WHERE region=?", (region,)).fetchone()[0] or 0
    new_versions = {maxv, maxv - 1}
    pools = {}
    for name, size in (("new", 15), ("old", 35)):
        rs = sorted((r["rating"] for r in records if r["in_best"] == name), reverse=True)
        pools[name] = {"size": size, "count": len(rs), "total": sum(rs),
                       "floor": rs[size - 1] if len(rs) >= size else 0}
    return {"newVersions": sorted(new_versions), **pools}


def rating_recommendations(con: sqlite3.Connection, pid: str, limit: int = 20) -> dict:
    records = _player_records(con, pid)
    if not records:
        return {"pools": None, "model": None, "items": []}
    region = records[0]["region"]
    model = fit_model(records)
    pools = _pools(con, pid, region, records)
    new_versions = set(pools["newVersions"])
    pool_of = lambda version: "new" if version in new_versions else "old"

    def gain(pool: str, new_rating: int, current: int | None, in_best: bool) -> int:
        return _gain(pools, pool, new_rating, current, in_best)

    items = []
    played = set()
    for r in records:
        played.add(r["chart_id"])
        if r["version"] is None:
            continue
        const, ach = r["internal_level"], r["achievement"]
        exp = model.expected(const, r["difficulty"])
        ap = r["combo"] in AP
        pool = pool_of(r["version"])
        above = [t for t in reversed(TARGET_RANKS) if t[0] > ach]  # ascending thresholds
        reach = [t for t in above if t[0] <= exp]
        # The usual score at this constant says what's typical; the player's own best on this
        # chart says what's possible here. A chart they already play above their usual (often
        # MASTERs, which pull the per-difficulty offset down) is still a good target when the
        # next rank is close to that best.
        if reach:
            target, label = reach[-1], "within reach"
        elif above and effort(ach, above[0][0]) <= CLOSE_SHARE:
            target, label = above[0], "close"
        elif above and above[0][0] <= exp + STRETCH:
            target, label = above[0], "stretch"
        else:
            continue
        new_r = chart_rating(const, target[0], ap)
        g = gain(pool, new_r, r["rating"], bool(r["in_best"]))
        if g > 0:
            items.append({
                "chartId": r["chart_id"], "title": r["title"], "chartType": r["chart_type"],
                "difficulty": r["difficulty"], "level": r["level"], "internalLevel": const,
                "jacketHash": r["jacket_hash"], "pool": pool, "played": True, "inBest": r["in_best"],
                "achievement": ach, "rank": rank_of(ach), "targetAchievement": target[0],
                "targetRank": target[1], "expectedAchievement": round(exp, 4),
                "reach": label, "need": round(target[0] - ach, 4),
                "effort": round(effort(ach, target[0]), 4),
                "ratingNow": r["rating"], "ratingAtTarget": new_r, "gain": g,
                "ladder": _ladder(pools, pool, const, ach, ap, r["rating"], bool(r["in_best"])),
            })

    # Unplayed charts in the difficulties and constant range the player actually plays.
    diffs = {d for d, o in model.offsets.items() if o["n"] >= 5}
    top = max(r["internal_level"] for r in records)
    if diffs:
        q = ",".join("?" * len(diffs))
        for c in con.execute(
            f"""SELECT * FROM charts WHERE region=? AND difficulty IN ({q})
                AND internal_level BETWEEN ? AND ?""",
            (region, *diffs, model.lo, top + 0.2),
        ).fetchall():
            if c["chart_id"] in played or c["version"] is None:
                continue
            exp = model.expected(c["internal_level"], c["difficulty"])
            target = next((t for t in TARGET_RANKS if t[0] <= exp), None)
            if not target:
                continue
            pool = pool_of(c["version"])
            new_r = chart_rating(c["internal_level"], target[0])
            g = gain(pool, new_r, None, False)
            if g > 0:
                items.append({
                    "chartId": c["chart_id"], "title": c["title"], "chartType": c["chart_type"],
                    "difficulty": c["difficulty"], "level": c["level"], "internalLevel": c["internal_level"],
                    "jacketHash": c["jacket_hash"], "pool": pool, "played": False, "inBest": None,
                    "achievement": None, "rank": None, "targetAchievement": target[0],
                    "targetRank": target[1], "expectedAchievement": round(exp, 4), "reach": "within reach",
                    "need": None, "effort": None, "ratingNow": None, "ratingAtTarget": new_r, "gain": g,
                    "ladder": _ladder(pools, pool, c["internal_level"], None, False, None, False),
                })

    # Most rating first; among equal gains, the easiest step (unplayed charts after played ones).
    items.sort(key=lambda i: (-i["gain"], i["effort"] if i["effort"] is not None else 99))
    # Unplayed charts get their own allowance so a long list of played ones can't crowd them out.
    played_items = [i for i in items if i["played"]][:limit]
    unplayed_items = [i for i in items if not i["played"]][:UNPLAYED_LIMIT]
    return {"pools": pools, "model": _model_json(model), "items": played_items + unplayed_items}


# ---- underperforming charts ---------------------------------------------------------
def underperforming(con: sqlite3.Connection, pid: str, limit: int = 20) -> dict:
    records = _player_records(con, pid)
    if not records:
        return {"model": None, "byDifficulty": [], "items": [], "neglected": []}
    model = fit_model(records)
    pools = _pools(con, pid, records[0]["region"], records)
    new_versions = set(pools["newVersions"])

    # Per-chart judgment totals from uploaded plays, and the player's baseline error rate per
    # note type at a similar constant, to say *which* note type sank a chart.
    judg = con.execute(
        f"""SELECT p.chart_id, p.internal_level, COUNT(DISTINCT p.key) AS plays,
                   {", ".join(f"SUM(CASE WHEN j.note_type='{t}' THEN j.critical+j.perfect+j.great+j.good+j.miss END) AS {t}_n, SUM(CASE WHEN j.note_type='{t}' THEN j.great+j.good+j.miss END) AS {t}_e" for t in NOTE_TYPES)}
            FROM plays_charted p JOIN judgments j ON j.player_id=p.player_id AND j.play_key=p.key
            WHERE p.player_id=? AND p.chart_id IS NOT NULL GROUP BY p.chart_id""", (pid,)).fetchall()
    per_chart = {r["chart_id"]: r for r in judg}

    def baseline(const: float, exclude: int) -> dict:
        tot = {t: [0, 0] for t in NOTE_TYPES}
        for r in judg:
            if r["chart_id"] != exclude and abs(r["internal_level"] - const) <= 0.5:
                for t in NOTE_TYPES:
                    tot[t][0] += r[f"{t}_n"] or 0
                    tot[t][1] += r[f"{t}_e"] or 0
        return {t: (e / n if n >= 30 else None) for t, (n, e) in tot.items()}

    items = []
    for r in records:
        if r["internal_level"] < model.lo:
            continue
        exp = model.expected(r["internal_level"], r["difficulty"])
        resid = r["achievement"] - exp
        diag = None
        pc = per_chart.get(r["chart_id"])
        if pc:
            base = baseline(r["internal_level"], r["chart_id"])
            rates = {}
            for t in NOTE_TYPES:
                n, e = pc[f"{t}_n"] or 0, pc[f"{t}_e"] or 0
                if n:
                    rates[t] = {"notes": n, "errorRate": e / n, "baseline": base[t],
                                "excess": (e / n - base[t]) if base[t] is not None else None}
            worst = max((t for t in rates if rates[t]["excess"] is not None),
                        key=lambda t: rates[t]["excess"] * rates[t]["notes"], default=None)
            diag = {"plays": pc["plays"], "noteTypes": rates, "weakest": worst}
        items.append({
            "chartId": r["chart_id"], "title": r["title"], "chartType": r["chart_type"],
            "difficulty": r["difficulty"], "level": r["level"], "internalLevel": r["internal_level"],
            "jacketHash": r["jacket_hash"], "achievement": r["achievement"], "rank": rank_of(r["achievement"]),
            "expectedAchievement": round(exp, 4), "residual": round(resid, 4),
            "inBest": r["in_best"], "diagnosis": diag,
        })
    items.sort(key=lambda i: i["residual"])
    # Far below expectation usually means one old or abandoned attempt, not a skill gap:
    # list those separately as "replay to update" instead of letting them crowd the list.
    neglected = [i for i in items if i["residual"] <= NEGLECTED][:limit]
    by_chart = {r["chart_id"]: r for r in records}
    for i in neglected:  # replaying these may also raise rating: say how much per rank
        r = by_chart[i["chartId"]]
        i["ladder"] = None if r["version"] is None else _ladder(
            pools, "new" if r["version"] in new_versions else "old", r["internal_level"],
            r["achievement"], r["combo"] in AP, r["rating"], bool(r["in_best"]))
    under = [i for i in items if NEGLECTED < i["residual"] <= -0.5]
    by_diff = [{"difficulty": d, "records": o["n"], "medianResidual": round(o["rawMedian"], 4),
                "offsetUsed": round(o["offset"], 4)} for d, o in sorted(model.offsets.items())]
    return {"model": _model_json(model), "byDifficulty": by_diff,
            "items": under[:limit], "neglected": neglected}


def _model_json(m: Model) -> dict:
    return {"fittedFrom": m.lo, "curve": [{"internalLevel": x, "expected": round(y, 4)}
                                          for x, y in zip(m.curve.xs, m.curve.ys)],
            "tailSlopePerLevel": round(m.curve.slope_tail, 3),
            "difficultyOffsets": {d: round(o["offset"], 4) for d, o in m.offsets.items()}}
