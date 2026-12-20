"""Value distributions on [0, 1] and the two bidding rules they imply.

For a value distribution F, Weber's (1983) equilibrium of sequential first-price
auctions with unit demand is built backwards from the last lot (Krishna, *Auction
Theory*, ch. 15). With Y_l the highest value among the n - l rivals still in the market
when lot l opens, and h_{k+1}(y) = y,

    equilibrium bid on lot l:  h_l(x) = E[ h_{l+1}(Y_l) | Y_l < x ],  Y_l ~ F^(n-l)

that is, bid what you would expect to pay if you waited. The myopic rule is the
one-shot first-price equilibrium against the m - 1 rivals left (m = n - l + 1):

    myopic bid on lot l:  E[ Y | Y < x ],  Y ~ F^(m-1)

For the power family F(v) = v^a both are linear in the value (``Power``). Any other
distribution is solved numerically on a grid (``Numeric``); the tests check the
numerical solver against the power closed forms.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
from scipy import stats

GRID = np.linspace(0.0, 1.0, 20001)


class Power:
    """F(v) = v^a. a = 1 is uniform; a > 1 puts more bidders near 1, a < 1 near 0."""

    def __init__(self, a: float):
        self.a = a
        self.name = "uniform" if a == 1 else f"power {a:g}"

    def sample(self, rng, size):
        u = rng.random(size)
        return u if self.a == 1 else u ** (1 / self.a)

    def cdf(self, v):
        return np.asarray(v, dtype=float) ** self.a

    def ppf(self, u):
        return np.asarray(u, dtype=float) ** (1 / self.a)

    def equilibrium_factor(self, lot: int, n: int, k: int) -> float:
        if self.a == 1:  # the product below telescopes; this form matches strategies.py
            return (n - k) / (n - lot + 1)
        a, c = self.a, 1.0
        for j in range(lot, k + 1):  # E[max of r draws | max < x] = a r / (a r + 1) x
            c *= a * (n - j) / (a * (n - j) + 1)
        return c

    def myopic_factor(self, lot: int, n: int, k: int) -> float:
        r = n - lot  # rivals left
        return self.a * r / (self.a * r + 1)

    def equilibrium(self, value, lot, n, k):
        return self.equilibrium_factor(lot, n, k) * value

    def myopic(self, value, lot, n, k):
        return self.myopic_factor(lot, n, k) * value


def _conditional_mean(h: np.ndarray, G: np.ndarray) -> np.ndarray:
    """E[h(Y) | Y < x] on GRID, for Y with cdf G, by the trapezoid rule in G."""
    steps = 0.5 * (h[1:] + h[:-1]) * np.diff(G)
    total = np.concatenate([[0.0], np.cumsum(steps)])
    out = np.full_like(G, h[0])
    np.divide(total, G, out=out, where=G > 0)
    return out


class Numeric:
    """Any distribution on [0, 1] given by a scipy frozen distribution."""

    def __init__(self, dist, name: str):
        self.dist = dist
        self.name = name
        self._F = dist.cdf(GRID)

    def sample(self, rng, size):
        return self.dist.ppf(rng.random(size))

    def cdf(self, v):
        return self.dist.cdf(v)

    def ppf(self, u):
        return self.dist.ppf(u)

    @lru_cache(maxsize=None)  # noqa: B019 - a handful of instances, kept for the run
    def equilibrium_curve(self, lot: int, n: int, k: int) -> np.ndarray:
        h = GRID.copy()  # h_{k+1}(y) = y
        for j in range(k, lot - 1, -1):
            h = _conditional_mean(h, self._F ** (n - j))
        return h

    @lru_cache(maxsize=None)  # noqa: B019
    def myopic_curve(self, lot: int, n: int, k: int) -> np.ndarray:
        return _conditional_mean(GRID.copy(), self._F ** (n - lot))

    def equilibrium(self, value, lot, n, k):
        return np.interp(value, GRID, self.equilibrium_curve(lot, n, k))

    def myopic(self, value, lot, n, k):
        return np.interp(value, GRID, self.myopic_curve(lot, n, k))


UNIFORM = Power(1)
VALUATIONS = {
    v.name: v
    for v in (
        Power(0.5),
        UNIFORM,
        Power(2),
        Power(4),
        Numeric(stats.beta(2, 2), "beta(2,2)"),
    )
}
