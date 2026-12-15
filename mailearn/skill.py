"""Chance of reaching each rank on each chart: community difficulty + the player's fitted skill.

Item-response model (logistic, one ability per player):

    P(player reaches rank t on chart c) = sigmoid(theta + delta[difficulty] - b[c, t])

* b[c, t] comes from maishift's aggregate stats for the player's rating band:
  b = -logit(share of the band whose best on c is at or above t), see community.py. A typical player of the band
  (theta = 0) therefore reproduces the band's own shares.
* theta (overall, vs the band) and delta (per difficulty: EXPERT / MASTER / Re:MASTER) are fitted
  to the player's own best scores, with priors that pull them to 0 when evidence is thin.

Fitting is a few Newton steps on a handful of parameters: milliseconds in plain Python.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

THETA_SD = 2.0   # prior spread of overall skill vs the band (logits)
DELTA_SD = 0.5   # prior spread of the per-difficulty adjustment
DIFFS = ("diff_expert", "diff_master", "diff_remaster")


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

    def logit(self, diff: str | None) -> float:
        return self.theta + self.delta.get(diff or "", 0.0)

    def chance(self, b: float, diff: str | None) -> float:
        return sigmoid(self.logit(diff) - b)


def fit(obs: list[tuple[str | None, float, int]], iters: int = 25) -> Skill:
    """obs: (difficulty, b, reached 0/1). MAP estimate of theta and per-difficulty delta."""
    names = ["theta"] + [d for d in DIFFS if any(o[0] == d for o in obs)]
    idx = {n: i for i, n in enumerate(names)}
    prec = [1 / THETA_SD ** 2] + [1 / DELTA_SD ** 2] * (len(names) - 1)
    x = [0.0] * len(names)
    for _ in range(iters):
        g = [-prec[i] * x[i] for i in range(len(x))]
        h = [[0.0] * len(x) for _ in x]
        for i in range(len(x)):
            h[i][i] = -prec[i]
        for d, b, y in obs:
            cols = [0] + ([idx[d]] if d in idx else [])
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
    return Skill(theta=x[0], delta={n: x[idx[n]] for n in names[1:]}, observations=len(obs))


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
