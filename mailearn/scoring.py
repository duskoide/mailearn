"""maimai DX achievement maths: per-note-type loss from a DX NET judgment table.

Achievement (%) = base (max 100) + break bonus (max 1).
    base weights: TAP 1, HOLD 2, SLIDE 3, TOUCH 1, BREAK 5
    non-break factors: Critical/Perfect 1.0, Great 0.8, Good 0.5, Miss 0
Non-break loss per note type is exact. BREAK has hidden sub-tiers (high/low Perfect,
three Great values) the table doesn't show, so break loss is the remainder
    (101 - achievement) - sum(non-break losses)
and is checked against the range its judgment counts allow.
"""

from __future__ import annotations

NOTE_TYPES = ("tap", "hold", "slide", "touch", "break")
JUDGMENTS = ("critical", "perfect", "great", "good", "miss")
WEIGHT = {"tap": 1, "hold": 2, "slide": 3, "touch": 1, "break": 5}
NONBREAK_LOSS = {"critical": 0.0, "perfect": 0.0, "great": 0.2, "good": 0.5, "miss": 1.0}
# Per BREAK note: (min, max) loss in base points (out of 5) and in bonus share (out of 1).
BREAK_BASE_LOSS = {"critical": (0, 0), "perfect": (0, 0), "great": (1, 2.5), "good": (3, 3), "miss": (5, 5)}
BREAK_BONUS_LOSS = {"critical": (0, 0), "perfect": (0.25, 0.5), "great": (0.6, 0.6), "good": (0.7, 0.7), "miss": (1, 1)}
DX_POINTS = {"critical": 3, "perfect": 2, "great": 1, "good": 0, "miss": 0}
TOL = 0.0001  # DX NET shows achievement to 4 decimals


def analyse(
    judgments: dict[str, dict[str, int] | None],
    achievement: float | None,
    dx_score: int | None = None,
    dx_score_max: int | None = None,
    total_combo: int | None = None,
) -> dict:
    """Per-note-type achievement loss (in % points) plus consistency checks for one play.

    Check values: 1 = passed, 0 = failed, None = not checkable.
    """
    j = {t: judgments.get(t) for t in NOTE_TYPES}
    counts = {t: sum(j[t].values()) if j[t] else 0 for t in NOTE_TYPES}
    total_weight = sum(counts[t] * WEIGHT[t] for t in NOTE_TYPES)
    total_notes = sum(counts.values())

    loss: dict[str, float | None] = {}
    for t in NOTE_TYPES[:-1]:
        if not j[t]:
            loss[t] = None
        elif not total_weight:
            loss[t] = 0.0
        else:
            pts = sum(j[t][c] * NONBREAK_LOSS[c] for c in NONBREAK_LOSS) * WEIGHT[t]
            loss[t] = pts / total_weight * 100

    nonbreak = sum(v for v in loss.values() if v)
    loss["break"] = None
    check_break = None
    if achievement is not None and total_weight:
        implied = (101 - achievement) - nonbreak
        if counts["break"]:
            loss["break"] = max(0.0, implied)
            lo = hi = 0.0
            for c, n in j["break"].items():
                blo, bhi = BREAK_BASE_LOSS[c]
                plo, phi = BREAK_BONUS_LOSS[c]
                lo += n * (blo / total_weight * 100 + plo / counts["break"])
                hi += n * (bhi / total_weight * 100 + phi / counts["break"])
            check_break = int(lo - TOL <= implied <= hi + TOL)
        else:
            loss["break"] = 0.0

    dx = sum(j[t][c] * DX_POINTS[c] for t in NOTE_TYPES if j[t] for c in DX_POINTS)
    check_dx = int(dx == dx_score) if dx_score is not None else None
    expected = {x for x in (dx_score_max // 3 if dx_score_max else None, total_combo) if x is not None}
    check_count = int(expected == {total_notes}) if expected else None

    return {
        "loss": loss,
        "total_notes": total_notes,
        "check_dx_score": check_dx,
        "check_note_count": check_count,
        "check_break_range": check_break,
    }


def play_key(played_at: str, track: int, title: str, chart_type: str | None, difficulty: str | None) -> str:
    """Same format the collector builds in JS (null -> "null"), so cursors match."""
    js = lambda v: "null" if v is None else str(v)
    return f"{played_at}|{track}|{title}|{js(chart_type)}|{js(difficulty)}"
