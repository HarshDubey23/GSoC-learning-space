"""The bidding rules for other value distributions.

``Numeric`` solves Weber's recursion on a grid. The power family F(v) = v^a has a closed
form, and Beta(a, 1) is that same distribution, so the solver can be checked exactly
where the answer is known. Beta(2, 2) has no closed form; there the check is economic:
no bidder gains by deviating from the computed rule.
"""

import numpy as np
import pytest
from scipy import special, stats

from model import SequentialDutchAuction
from strategies import equilibrium, myopic
from valuations import UNIFORM, VALUATIONS, Numeric, Power

X = np.linspace(0.01, 0.99, 99)
SIZES = [(10, 5), (6, 3), (20, 10), (3, 2)]


@pytest.mark.parametrize("a", [0.5, 1, 2, 4])
def test_the_solver_matches_the_closed_form(a):
    solved, exact = Numeric(stats.beta(a, 1), "check"), Power(a)
    for n, k in SIZES:
        for lot in range(1, k + 1):
            for rule in ("equilibrium", "myopic"):
                got = getattr(solved, rule)(X, lot, n, k)
                want = getattr(exact, rule)(X, lot, n, k)
                assert np.max(np.abs(got - want)) < 2e-5


def test_uniform_rules_are_the_ones_in_strategies_py():
    for n, k in SIZES:
        for lot in range(1, k + 1):
            assert UNIFORM.equilibrium(X, lot, n, k).tolist() == [
                equilibrium(v, lot, n, k) for v in X
            ]
            assert UNIFORM.myopic(X, lot, n, k).tolist() == [
                myopic(v, lot, n, k) for v in X
            ]


@pytest.mark.parametrize("name", sorted(VALUATIONS))
def test_rules_are_increasing_below_value_and_equal_on_the_last_lot(name):
    """h_l(x) = E[h_(l+1)(Y) | Y < x] <= E[Y | Y < x]: equilibrium never bids above
    myopic, and on the last lot there is no future, so the two rules coincide."""
    dist = VALUATIONS[name]
    n, k = 10, 5
    for lot in range(1, k + 1):
        eq, my = dist.equilibrium(X, lot, n, k), dist.myopic(X, lot, n, k)
        assert np.all(np.diff(eq) > 0) and np.all(np.diff(my) > 0)
        assert np.all(eq <= my + 1e-12) and np.all(my < X)
    assert np.allclose(dist.equilibrium(X, k, n, k), dist.myopic(X, k, n, k))


@pytest.mark.parametrize("a", [0.5, 2, 4])
def test_equilibrium_prices_are_flat_for_the_power_family(a):
    """Weber: expected equilibrium prices do not move from lot to lot, for any F.

    For F(v) = v^a the l-th highest value is U^(1/a) with U ~ Beta(n - l + 1, l), so
    E[V(l)] = B(n - l + 1 + 1/a, l) / B(n - l + 1, l), and the mean price of lot l is
    the equilibrium factor times that.
    """
    dist, n, k = Power(a), 10, 5
    prices = [
        dist.equilibrium_factor(lot, n, k)
        * np.exp(
            special.betaln(n - lot + 1 + 1 / a, lot) - special.betaln(n - lot + 1, lot)
        )
        for lot in range(1, k + 1)
    ]
    assert np.allclose(prices, prices[0], rtol=1e-12)


def surplus_of_bidder_0(values, dist, scale, n, k, rule="equilibrium"):
    """Bidder 0 multiplies its bids by ``scale``; everybody follows ``rule``.
    Highest bid wins and pays it (the sealed-bid equivalent)."""
    draws = len(values)
    rows = np.arange(draws)
    active = np.ones(values.shape, dtype=bool)
    surplus = np.zeros(draws)
    for lot in range(1, k + 1):
        bids = getattr(dist, rule)(values, lot, n, k)
        bids[:, 0] *= scale[lot - 1]
        winner = np.where(active, bids, -np.inf).argmax(axis=1)
        won = winner == 0
        surplus[won] = values[won, 0] - bids[won, 0]
        active[rows, winner] = False
    return surplus


@pytest.mark.parametrize("name", ["beta(2,2)", "power 2", "power 0.5"])
def test_no_bidder_gains_by_deviating_under_other_distributions(name):
    dist, n, k = VALUATIONS[name], 10, 5
    values = dist.sample(np.random.default_rng(2027), (100_000, n))
    base = surplus_of_bidder_0(values, dist, np.ones(k), n, k)
    scales = [np.full(k, f) for f in (0.8, 0.9, 1.1, 1.2)]
    scales += [
        np.where(np.arange(k) == lot, f, 1.0) for lot in range(k) for f in (0.9, 1.1)
    ]
    for scale in scales:
        diff = surplus_of_bidder_0(values, dist, scale, n, k) - base
        gain, se = diff.mean(), diff.std(ddof=1) / np.sqrt(len(diff))
        assert gain < 3 * se, (scale, gain, se)


@pytest.mark.parametrize("name", sorted(VALUATIONS))
def test_the_model_draws_values_from_the_chosen_distribution(name):
    values = np.concatenate(
        [
            [b.value for b in SequentialDutchAuction(valuation=name, rng=s).bidders]
            for s in range(300)
        ]
    )
    assert stats.kstest(values, VALUATIONS[name].cdf).pvalue > 0.001


def test_the_deviation_check_rejects_the_myopic_rule_under_beta_2_2():
    """Power check: among myopic rivals, shading the first-lot bid pays."""
    dist, n, k = VALUATIONS["beta(2,2)"], 10, 5
    values = dist.sample(np.random.default_rng(2027), (100_000, n))
    scale = np.where(np.arange(k) == 0, 0.8, 1.0)
    diff = surplus_of_bidder_0(
        values, dist, scale, n, k, "myopic"
    ) - surplus_of_bidder_0(values, dist, np.ones(k), n, k, "myopic")
    assert diff.mean() > 3 * diff.std(ddof=1) / np.sqrt(len(diff))
