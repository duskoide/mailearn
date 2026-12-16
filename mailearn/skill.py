"""Chance of reaching each rank on each chart: community difficulty + the player's fitted skill.

Item-response model (logistic, one ability per player):

    P(player reaches rank t on chart c) = sigmoid(theta + delta[difficulty] + curve[constant] - b[c, t])

* b[c, t] comes from maishift's aggregate stats for the player's rating band:
  b = -logit(share of the band whose best on c is at or above t), see community.py. A typical player of the band
  (theta = 0) therefore reproduces the band's own shares.
* theta (overall, vs the band) and delta (per difficulty: EXPERT / MASTER / Re:MASTER) are fitted
  to the player's own best scores, with priors that pull them to 0 when evidence is thin.
* curve: the player's own strength by chart constant (one point per 0.1 from 12.0 to 15.0), relative
  to the band, e.g. strong at 13.3-13.5 but fading by 14.0. Neighbouring points are tied together
  (a random walk, CURVE_STEP_SD per 0.1), so a constant with few charts borrows from its neighbours;
  with no charts nearby the curve stays near 0. In leave-one-chart-out tests on real data this cut
  prediction error by about 4.5%; a per-constant term without the smoothing overfits.

Fitting is a few Newton steps on a handful of parameters: milliseconds in plain Python.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

THETA_SD = 2.0   # prior spread of overall skill vs the band (logits)
DELTA_SD = 0.5   # prior spread of the per-difficulty adjustment
DIFFS = ("diff_expert", "diff_master", "diff_remaster")
CURVE_LO, CURVE_HI = 120, 150   # constant x10: the range maishift stats are fetched for
CURVE_STEP_SD = 0.4  # prior spread between neighbouring 0.1-constant points (best in cross-validation)
CURVE_SD = 1.0       # weak pull of each point towards 0 (keeps theta and the curve identifiable)


def curve_key(const: float | None) -> int | None:
    """Curve point for a constant (x10, clamped to the fitted range), or None without a constant."""
    if const is None:
        return None
    return min(CURVE_HI, max(CURVE_LO, round(const * 10)))


def sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x)) if x >= 0 else math.exp(x) / (1 + math.exp(x))


def difficulty(reached: int, players: int) -> float:
    """b = -logit(share of the band that reached the rank), smoothed so 0% and 100% stay finite."""
    p = (reached + 0.5) / (players + 1)
    return -math.log(p / (1 - p))


@dataclass
class Skill:
    theta: float = 0.0
    delta: dict[str, float] = field(default_factory=dict)
    observations: int = 0
    curve: dict[int, float] = field(default_factory=dict)  # constant x10 -> logits

    def logit(self, diff: str | None, const: float | None = None) -> float:
        return self.theta + self.delta.get(diff or "", 0.0) + self.curve.get(curve_key(const), 0.0)

    def chance(self, b: float, diff: str | None, const: float | None = None) -> float:
        return sigmoid(self.logit(diff, const) - b)


def fit(obs: list[tuple], iters: int = 30) -> Skill:
    """obs: (difficulty, b, reached 0/1[, constant]). MAP estimate of theta, per-difficulty delta and,
    when constants are given, the constant curve."""
    names = ["theta"] + [d for d in DIFFS if any(o[0] == d for o in obs)]
    with_curve = any(len(o) > 3 and o[3] is not None for o in obs)
    keys = list(range(CURVE_LO, CURVE_HI + 1)) if with_curve else []
    idx = {n: i for i, n in enumerate(names)}
    kidx = {k: len(names) + i for i, k in enumerate(keys)}
    n = len(names) + len(keys)
    prec = [1 / THETA_SD ** 2] + [1 / DELTA_SD ** 2] * (len(names) - 1) + [1 / CURVE_SD ** 2] * len(keys)
    walk = 1 / CURVE_STEP_SD ** 2
    rows = []
    for o in obs:
        d, b, y = o[0], o[1], o[2]
        k = curve_key(o[3]) if len(o) > 3 else None
        rows.append(([0] + ([idx[d]] if d in idx else []) + ([kidx[k]] if k in kidx else []), b, y))
    x = [0.0] * n
    for _ in range(iters):
        g = [-prec[i] * x[i] for i in range(n)]
        h = [[0.0] * n for _ in range(n)]
        for i in range(n):
            h[i][i] = -prec[i]
        for a, c in zip(keys, keys[1:]):  # random walk between neighbouring curve points
            i, j = kidx[a], kidx[c]
            diff = x[j] - x[i]
            g[j] -= walk * diff
            g[i] += walk * diff
            h[i][i] -= walk
            h[j][j] -= walk
            h[i][j] += walk
            h[j][i] += walk
        for cols, b, y in rows:
            p = sigmoid(sum(x[c] for c in cols) - b)
            w = p * (1 - p)
            for c in cols:
                g[c] += y - p
                for c2 in cols:
                    h[c][c2] -= w
        step = _solve([[-v for v in row] for row in h], g)
        x = [xi + si for xi, si in zip(x, step)]
        if max(abs(s) for s in step) < 1e-6:
            break
    return Skill(theta=x[0], delta={nm: x[idx[nm]] for nm in names[1:]}, observations=len(obs),
                 curve={k: x[kidx[k]] for k in keys})


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination for the small positive-definite Newton system."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(m[r][col]))
        m[col], m[piv] = m[piv], m[col]
        for r in range(n):
            if r != col and m[col][col]:
                f = m[r][col] / m[col][col]
                m[r] = [rv - f * cv for rv, cv in zip(m[r], m[col])]
    return [m[i][n] / m[i][i] for i in range(n)]
