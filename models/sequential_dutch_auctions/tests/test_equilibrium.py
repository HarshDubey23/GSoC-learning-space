"""Is the ``equilibrium`` rule really an equilibrium?

The other tests check that the model follows the rules in strategies.py. This one checks
the economics of the rule itself: if all other bidders follow ``equilibrium``, no single
bidder should gain by scaling its own bids up or down, on all lots or on one lot.

The auctions here are computed directly with numpy (highest bid wins, pays its bid), not
with the Mesa model, so the check does not depend on the model. Every deviation is
evaluated on the same 200,000 value draws (common random numbers), so the difference
between two rules is measured much more precisely than either payoff alone.
"""

import numpy as np
import pytest

from strategies import equilibrium, myopic

N, K, DRAWS = 10, 5, 200_000


def surplus_of_bidder_0(values, rule, scale):
    """Surplus of bidder 0 in each draw when it multiplies its bids by ``scale``
    (one factor per lot) and everybody else follows ``rule``."""
    draws, n = values.shape
    rows = np.arange(draws)
    active = np.ones((draws, n), dtype=bool)
    surplus = np.zeros(draws)
    for lot in range(1, K + 1):
        bids = rule(values, lot, n, K)
        bids[:, 0] *= scale[lot - 1]
        bids = np.where(active, bids, -np.inf)
        winner = bids.argmax(axis=1)
        won = winner == 0
        surplus[won] = values[won, 0] - bids[won, 0]
        active[rows, winner] = False
    return surplus


@pytest.fixture(scope="module")
def values():
    return np.random.default_rng(1983).random((DRAWS, N))


def gain_from_deviating(values, rule, scale):
    """Mean gain of the deviation over following ``rule``, and its standard error."""
    diff = surplus_of_bidder_0(values, rule, scale) - surplus_of_bidder_0(
        values, rule, np.ones(K)
    )
    return diff.mean(), diff.std(ddof=1) / np.sqrt(len(diff))


@pytest.mark.parametrize("factor", [0.7, 0.8, 0.9, 0.95, 1.05, 1.1, 1.2, 1.3])
def test_scaling_all_bids_does_not_pay(values, factor):
    gain, se = gain_from_deviating(values, equilibrium, np.full(K, factor))
    assert gain < 3 * se  # never a significant gain
    if abs(factor - 1) >= 0.2:
        assert gain < -3 * se  # and a large deviation is a significant loss


@pytest.mark.parametrize("lot", range(1, K + 1))
@pytest.mark.parametrize("factor", [0.8, 0.9, 1.1, 1.2])
def test_scaling_the_bid_on_one_lot_does_not_pay(values, lot, factor):
    scale = np.ones(K)
    scale[lot - 1] = factor
    gain, se = gain_from_deviating(values, equilibrium, scale)
    assert gain < 3 * se


def test_the_same_check_rejects_the_myopic_rule(values):
    """Power check: the test above can tell a wrong rule apart.

    Among myopic rivals, a bidder gains by shading its first-lot bid, because it still
    has four more chances. So ``myopic`` is not an equilibrium of this game.
    """
    scale = np.ones(K)
    scale[0] = 0.8
    gain, se = gain_from_deviating(values, myopic, scale)
    assert gain > 3 * se
