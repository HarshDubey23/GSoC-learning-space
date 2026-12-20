"""Exact predictions when every bidder follows the same rule.

All three rules in ``strategies.py`` bid a fixed fraction c(lot) of the value, the same
for every bidder. So the highest remaining value always wins, and lot l is bought by the
bidder with the l-th highest of the n values, V(l). The price of lot l is c(l) * V(l).

For n independent U[0, 1] values, V(l) is the (n - l + 1)-th smallest of them, so
V(l) ~ Beta(n - l + 1, l) (the standard result for uniform order statistics), and

    E[V(l)]   = (n - l + 1) / (n + 1)
    Var[V(l)] = (n - l + 1) * l / ((n + 1)^2 * (n + 2))

and every number below follows from these two lines. With mixed rules the winner of a lot
is no longer the l-th highest value, and there is no closed form: that is what the
simulation is for.
"""

from __future__ import annotations

import numpy as np
from scipy import stats

from strategies import STRATEGIES


def factor(strategy: str, lot: int, n: int, k: int) -> float:
    """The fraction of its value a bidder following ``strategy`` bids on ``lot``."""
    return STRATEGIES[strategy](1.0, lot, n, k)


def price_distribution(strategy: str, lot: int, n: int, k: int):
    """The exact distribution of the price of ``lot``: c(lot) times Beta(n - lot + 1, lot)."""
    return stats.beta(n - lot + 1, lot, scale=factor(strategy, lot, n, k))


def price_mean(strategy: str, lot: int, n: int, k: int) -> float:
    return factor(strategy, lot, n, k) * (n - lot + 1) / (n + 1)


def price_var(strategy: str, lot: int, n: int, k: int) -> float:
    c = factor(strategy, lot, n, k)
    return c**2 * (n - lot + 1) * lot / ((n + 1) ** 2 * (n + 2))


def price_path(strategy: str, n: int, k: int) -> np.ndarray:
    """Expected price of lots 1..k."""
    return np.array([price_mean(strategy, lot, n, k) for lot in range(1, k + 1)])


def slope(strategy: str, n: int, k: int) -> float:
    """Expected least-squares slope of price on lot number, for k >= 2.

    The slope is linear in the prices, so its expectation is the slope through the
    expected prices. For ``equilibrium`` it is 0 (Weber's flat prices); for ``myopic``
    and ``truthful`` it is -1 / (n + 1).
    """
    lots = np.arange(1, k + 1)
    return float(np.polyfit(lots, price_path(strategy, n, k), 1)[0])


def revenue(strategy: str, n: int, k: int) -> float:
    """Expected total paid to the seller for all k lots."""
    return float(price_path(strategy, n, k).sum())


def top_k_value(n: int, k: int) -> float:
    """Expected sum of the k highest values: what an efficient allocation delivers."""
    return sum((n - lot + 1) / (n + 1) for lot in range(1, k + 1))
