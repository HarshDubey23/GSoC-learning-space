"""The closed forms in theory.py, checked two independent ways.

1. Against plain numpy order statistics, with no Mesa at all: this catches a wrong formula.
2. Against the Mesa model: this catches a model that does not implement the rules.

Seeds are fixed, so these tests give the same answer on every run. The bounds are 4
standard errors, which a correct model fails with probability about 6e-5 per check.
"""

import numpy as np
import pytest
from scipy import stats

import theory
from model import SequentialDutchAuction

N, K = 10, 5
RULES = ["equilibrium", "myopic", "truthful"]
MIX = {"equilibrium": (0, 0), "myopic": (N, 0), "truthful": (0, N)}


def test_closed_forms_by_hand():
    # n = 10, k = 5: equilibrium prices are flat at (n - k) / (n + 1) = 5 / 11
    assert theory.price_path("equilibrium", N, K) == pytest.approx([5 / 11] * 5)
    assert theory.price_path("myopic", N, K) == pytest.approx(
        [9 / 11, 8 / 11, 7 / 11, 6 / 11, 5 / 11]
    )
    assert theory.price_path("truthful", N, K) == pytest.approx(
        [10 / 11, 9 / 11, 8 / 11, 7 / 11, 6 / 11]
    )
    assert theory.slope("equilibrium", N, K) == pytest.approx(0, abs=1e-12)
    assert theory.slope("myopic", N, K) == pytest.approx(-1 / 11)
    assert theory.revenue("equilibrium", N, K) == pytest.approx(25 / 11)
    assert theory.top_k_value(N, K) == pytest.approx(40 / 11)


@pytest.mark.parametrize("rule", RULES)
def test_closed_forms_match_numpy_order_statistics(rule):
    rng = np.random.default_rng(2027)
    ranked = -np.sort(-rng.random((400_000, N)), axis=1)  # column l-1 holds V(l)
    for lot in range(1, K + 1):
        prices = theory.factor(rule, lot, N, K) * ranked[:, lot - 1]
        se = prices.std() / np.sqrt(len(prices))
        assert abs(prices.mean() - theory.price_mean(rule, lot, N, K)) < 4 * se
        assert prices.var() == pytest.approx(
            theory.price_var(rule, lot, N, K), rel=0.02
        )


@pytest.fixture(scope="module")
def model_prices():
    """Prices of lots 1..K from 1,000 seeded runs per rule, all bidders on that rule."""
    prices = {}
    for rule in RULES:
        rows = []
        for seed in range(1000):
            model = SequentialDutchAuction(N, K, *MIX[rule], rng=seed)
            model.run_to_end()
            rows.append([s.price for s in model.sales])
        prices[rule] = np.array(rows)
    return prices


@pytest.mark.parametrize("rule", RULES)
def test_model_prices_match_the_exact_distribution(rule, model_prices):
    prices = model_prices[rule]
    for lot in range(1, K + 1):
        sample = prices[:, lot - 1]
        se = sample.std(ddof=1) / np.sqrt(len(sample))
        assert abs(sample.mean() - theory.price_mean(rule, lot, N, K)) < 4 * se
        # 15 KS tests in this file: Bonferroni at 0.05 / 15
        ks = stats.kstest(sample, theory.price_distribution(rule, lot, N, K).cdf)
        assert ks.pvalue > 0.05 / 15


@pytest.mark.parametrize("rule", RULES)
def test_model_price_slope_matches_theory(rule, model_prices):
    lots = np.arange(1, K + 1)
    slopes = np.polyfit(lots, model_prices[rule].T, 1)[0]
    se = slopes.std(ddof=1) / np.sqrt(len(slopes))
    assert abs(slopes.mean() - theory.slope(rule, N, K)) < 4 * se
