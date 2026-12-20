"""Independent timing, best-response and field-comparison checks."""

import numpy as np
import pytest

from model import SequentialDutchAuction
from strategies import best_response_stop
from study_roses import COUNTS, distance, fit, ledger, shares, simulate
from test_delays import MIXES, delayed_ledger


def run(**params):
    model = SequentialDutchAuction(**params)
    model.run_for(1000)
    assert len(model.sales) == model.n_lots
    return model


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("myopic", [0, 5, 10])
def test_compensation_recovers_prices_and_times_when_feasible(seed, myopic):
    params = dict(n_myopic=myopic, rng=seed, clock_speed=0.2)
    zero = run(**params)
    early = run(**params, mean_delay=0.2, timing="compensate")
    for a, b in zip(zero.sales, early.sales):
        assert a.winner == b.winner
        assert a.price == pytest.approx(b.price, abs=1e-12)
        assert a.sold_at == pytest.approx(b.sold_at, abs=1e-12)


def test_opening_cap_preserves_travel_and_cancels_losing_presses():
    m = run(
        n_bidders=3,
        n_lots=2,
        n_truthful=3,
        values=[0.98, 0.91, 0.3],
        delays=[0.4, 0.2, 0],
        timing="compensate",
        clock_speed=1,
        gap=0,
    )
    assert [s.winner for s in m.sales] == [
        b.unique_id for b in (m.bidders[1], m.bidders[0])
    ]
    assert [s.price for s in m.sales] == pytest.approx([0.8, 0.6])
    assert [s.sold_at for s in m.sales] == pytest.approx([0.2, 0.6])


def test_rewind_recomputes_timing_and_keeps_original():
    m = run(record=True, mean_delay=0.2, clock_speed=0.5, rng=1)
    before = m.sales.copy()
    replay = m.rewind(3, lambda r: setattr(r, "timing", "compensate"))
    assert replay.sales[:2] == before[:2]
    assert replay.sales[2:] != before[2:]
    assert m.sales == before
    assert m.timing == "naive"
    for lot in (0, 6):
        with pytest.raises(ValueError):
            m.rewind(lot)


@pytest.mark.parametrize("n", [2, 4, 10])
@pytest.mark.parametrize(
    "v,d,s,mean",
    [
        (0.8, 0.1, 0.5, 0),
        (0.1, 0.05, 2, 0.3),
        (0.61, 0.3, 0.5, 0.2),
        (0.99, 0.01, 1, 0.35),
        (0.99, 0.65, 1, 0.35),
        (0.7, 0.4, 3, 0.5),
        (0.9, 0.01, 3, 0.5),
        (0, 0, 0.2, 0.1),
    ],
)
def test_optimum_beats_grid_using_independent_integration(n, v, d, s, mean):
    # Integrate over rival delay with Gauss-Legendre quadrature, splitting
    # exactly where the conditional win probability saturates at one.
    stop = best_response_stop(v, d, s, mean, n)
    assert 0 <= stop <= 1
    if s * d >= 1:
        assert stop == 1
        return
    x = np.r_[stop - s * d, np.linspace(0, min(1 - s * d, v), 10001)]
    a = (n - 1) / n
    width = 2 * mean * s
    cut = np.clip((a - x) / width, 0, 1) if width else np.ones_like(x)
    nodes, weights = np.polynomial.legendre.leggauss(3)
    win = 1 - cut
    for node, weight in zip(nodes, weights):
        win += cut * weight / 2 * np.minimum(1, (x + width * cut * (1 + node) / 2) / a)
    payoff = (v - x) * win ** (n - 1)
    assert payoff[0] >= payoff[1:].max() - 1e-12


def test_only_one_focal_bidder_and_zero_delay_reduction():
    plain = run(n_lots=1, rng=19)
    br = run(n_lots=1, rng=19, timing="best_response")
    assert br.sales == plain.sales
    game = run(
        n_lots=1, rng=19, timing="best_response", mean_delay=0.2, clock_speed=0.5
    )
    assert game.bidders[0].stop_price(1) != game.bidders[0].target_price(1)
    assert all(b.stop_price(1) == b.target_price(1) for b in game.bidders[1:])


@pytest.mark.parametrize(
    "kwargs", [dict(n_lots=2), dict(n_truthful=1), dict(n_myopic=1)]
)
def test_unsupported_games_fail(kwargs):
    with pytest.raises(ValueError, match="best_response"):
        SequentialDutchAuction(**{"n_lots": 1, **kwargs}, timing="best_response")


@pytest.mark.parametrize("k", range(2, 8))
@pytest.mark.parametrize(
    "myopic,delay,early",
    [
        (0, 0, False),
        (5, 0, False),
        (10, 0, False),
        (0, 0.2, False),
        (0, 0.2, True),
        (5, 1, True),
    ],
)
def test_field_ledger_against_mesa(k, myopic, delay, early):
    rng = np.random.default_rng(k)
    v, d = rng.random((2, 3, 10))
    d *= 2 * delay
    for values, delays, path in zip(v, d, ledger(v, d, k, myopic, compensate=early)):
        model = run(
            values=values,
            delays=delays,
            n_lots=k,
            n_myopic=myopic,
            clock_speed=0.5,
            timing="compensate" if early else "naive",
        )
        np.testing.assert_allclose(
            [s.price for s in model.sales], path, atol=1e-12, rtol=0
        )


def test_rose_count_weights_and_separation(monkeypatch):
    monkeypatch.setattr("study_roses.REPEATS", 1)
    pairs = simulate()
    assert [len(p) for p in pairs] == COUNTS.tolist()
    assert COUNTS.sum() == 7058
    tick, pred = fit(pairs)
    pairs[-1][:] = 0
    assert fit(pairs)[0] == tick
    changed = pred.copy()
    changed[0] = [1, 0, 0]
    assert distance(changed) == distance(pred)
    np.testing.assert_allclose(
        shares(np.array([[0.3, 0.2], [0.2, 0.21], [0.1, 0.4]]), 0.1), [1 / 3] * 3
    )


@pytest.mark.parametrize("seed", range(10))
@pytest.mark.parametrize("speed", [0.2, 2.0])
@pytest.mark.parametrize("mix", MIXES)
def test_partial_compensation_follows_the_effective_bid_ledger(mix, speed, seed):
    """Half the delay corrected, including bidders capped at the opening price."""
    model = SequentialDutchAuction(
        n_myopic=mix[0],
        n_truthful=mix[1],
        clock_speed=speed,
        mean_delay=0.2,
        rng=seed,
        timing="compensate",
        compensation=0.5,
    )
    model.run_to_end()
    expected = delayed_ledger(model)
    assert [(s.lot, s.winner) for s in model.sales] == [e[:2] for e in expected]
    for sale, (_, _, price, arrival) in zip(model.sales, expected):
        assert sale.price == pytest.approx(price, abs=1e-12)
        assert sale.sold_at - sale.opened_at == pytest.approx(arrival, abs=1e-9)


@pytest.mark.parametrize("share", [-0.1, 1.5, float("nan")])
def test_compensation_outside_zero_to_one_is_rejected(share):
    with pytest.raises(ValueError):
        SequentialDutchAuction(timing="compensate", compensation=share)
