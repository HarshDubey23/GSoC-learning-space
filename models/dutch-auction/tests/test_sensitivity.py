"""The sensitivity study: its inputs, and its outputs against the exact expected prices."""

import numpy as np
import pytest
from mesa.experimental.scenarios.scenario import Scenario

import study_sensitivity
import theory
from model import SequentialDutchAuction
from study_sensitivity import LOTS, OUTPUTS, SHAPES, MarketRun, evaluate
from valuations import VALUATIONS


@pytest.mark.parametrize("shape", VALUATIONS)
def test_only_the_product_of_speed_and_delay_matters(shape):
    """Why the study has one input for both: the same product gives the same sales."""
    for seed in range(20):
        draw = np.random.default_rng(seed)
        drop, compensation = draw.uniform(0, 0.6), draw.uniform()
        results = []
        for speed in (0.2, 0.7, 2.0):
            model = SequentialDutchAuction(
                n_myopic=4,
                clock_speed=speed,
                mean_delay=drop / speed,
                timing="compensate",
                compensation=compensation,
                valuation=shape,
                rng=seed,
            )
            model.run_to_end()
            results.append([(s.winner, s.price) for s in model.sales])
        for other in results[1:]:
            assert [w for w, _ in other] == [w for w, _ in results[0]]
            assert [p for _, p in other] == pytest.approx([p for _, p in results[0]])


@pytest.mark.parametrize("bidders", [8, 20])
@pytest.mark.parametrize(("share", "rule"), [(0, "equilibrium"), (1, "myopic")])
def test_outputs_match_the_exact_expectations(bidders, share, rule):
    """Without a delay and with uniform values, the mean price and trend are known."""
    point = np.array([[bidders, share, 0.0, 0.0, SHAPES.index("uniform")]]).T
    runs = np.array([evaluate(point, range(i, i + 1))[:, 0] for i in range(300)])
    error = runs.std(axis=0, ddof=1) / np.sqrt(len(runs))
    exact = (
        theory.revenue(rule, bidders, LOTS) / LOTS,
        theory.slope(rule, bidders, LOTS),
    )
    assert (np.abs(runs.mean(axis=0)[:2] - exact) < 4 * error[:2]).all()
    assert runs[:, OUTPUTS.index("surplus lost")] == pytest.approx(0)


def test_a_design_point_is_the_mean_of_its_markets():
    """``evaluate`` keeps points and seeds apart, and takes inputs in the right order."""
    points = np.array([[9, 0.4, 0.3, 0.2, 0], [14, 1.0, 0.1, 0.9, 3]]).T
    found = evaluate(points, range(5, 8))
    config = MarketRun(SequentialDutchAuction, until=1)
    names = ("bidders", "share_myopic", "price_drop", "correction", "shape_of_values")
    for column, point in zip(found.T, points.T.tolist()):
        rows = [
            config(Scenario(rng=seed, **dict(zip(names, point))))["market"].to_pandas()
            for seed in range(5, 8)
        ]
        assert column == pytest.approx(np.mean(rows, axis=0)[0])


def test_the_study_gives_the_same_intervals_again(monkeypatch):
    """The points have a seed, and SciPy's bootstrap needs one too."""
    monkeypatch.setattr(study_sensitivity, "POINTS", 16)
    first, again = (study_sensitivity.study(range(1), None)[0] for _ in range(2))
    np.testing.assert_equal(first, again)
