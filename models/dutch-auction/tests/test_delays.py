"""Exact checks of reaction delays and of the rewind tape. None of these is statistical.

A bidder decides when the clock reaches its stop price b and its press reaches the
clock ``delay`` later, when the clock shows b - speed * delay. So a Dutch auction with
delays is a sealed-bid auction with effective bids b - speed * delay: the first press to
arrive is the highest effective bid.
"""

import pytest

from model import START_PRICE, SequentialDutchAuction

MIXES = [(0, 0), (10, 0), (5, 0), (3, 3)]  # (n_myopic, n_truthful) of 10
SPEEDS = [0.01, 0.2, 1.0, 5.0]


def run(**kwargs):
    model = SequentialDutchAuction(**kwargs)
    model.run_to_end()
    return model


def delayed_ledger(model):
    """Winner and price of each lot, from the effective bids, without any clock."""
    left = list(model.bidders)
    speed = model.clock_speed
    ledger = []
    for lot in range(1, model.n_lots + 1):
        arrival = {b: (START_PRICE - b.stop_price(lot)) / speed + b.delay for b in left}
        winner = min(left, key=lambda b: (arrival[b], b.unique_id))
        price = max(0.0, winner.stop_price(lot) - speed * winner.delay)
        ledger.append((lot, winner.unique_id, price, arrival[winner]))
        left.remove(winner)
    return ledger


@pytest.mark.parametrize("seed", range(15))
@pytest.mark.parametrize("speed", SPEEDS)
@pytest.mark.parametrize("mix", MIXES)
def test_clock_gives_the_effective_bid_ledger(mix, speed, seed):
    model = run(
        n_myopic=mix[0], n_truthful=mix[1], clock_speed=speed, mean_delay=0.2, rng=seed
    )
    expected = delayed_ledger(model)
    assert [(s.lot, s.winner) for s in model.sales] == [e[:2] for e in expected]
    for sale, (_, _, price, arrival) in zip(model.sales, expected):
        assert sale.price == pytest.approx(price, abs=1e-12)
        assert sale.sold_at - sale.opened_at == pytest.approx(arrival, abs=1e-9)
        if sale.price > 0:  # the clock shows the price that was paid
            assert sale.clock_price == pytest.approx(sale.price, abs=1e-12)


def test_speed_decides_the_winner_in_a_hand_worked_case():
    """A bids 0.60 but reacts in 0.5; B bids 0.58 and reacts at once.

    A's press arrives at 0.40 / s + 0.5 and B's at 0.42 / s, so B wins exactly when
    0.02 / s < 0.5, that is when the clock is faster than 0.04.
    """
    kwargs = dict(
        n_bidders=3,
        n_lots=1,
        n_truthful=3,
        values=[0.60, 0.58, 0.10],
        delays=[0.5, 0.0, 0.0],
    )
    slow = run(clock_speed=0.03, **kwargs)
    fast = run(clock_speed=0.05, **kwargs)
    assert slow.sales[0].winner == slow.bidders[0].unique_id  # A
    assert slow.sales[0].price == pytest.approx(0.60 - 0.03 * 0.5)
    assert fast.sales[0].winner == fast.bidders[1].unique_id  # B
    assert fast.sales[0].price == pytest.approx(0.58)


def test_tied_stop_prices_both_press_and_the_faster_one_wins():
    """Both bidders decide at the same moment, so the one with the shorter delay buys."""
    model = run(
        n_bidders=3,
        n_lots=2,
        n_truthful=3,
        values=[0.5, 0.5, 0.1],
        delays=[0.3, 0.1, 0.0],
        clock_speed=0.2,
    )
    first, second = model.sales
    assert first.winner == model.bidders[1].unique_id
    assert first.price == pytest.approx(0.5 - 0.2 * 0.1)
    assert second.winner == model.bidders[0].unique_id


@pytest.mark.parametrize("seed", range(40))
def test_one_lot_revenue_loss_is_bounded_by_the_top_bidders_delay(seed):
    """With one lot, price = max(b_i - s d_i), which lies in [b_top - s d_top, b_top]."""
    kwargs = dict(n_lots=1, n_myopic=4, rng=seed)
    plain = run(**kwargs)
    delayed = run(clock_speed=0.5, mean_delay=0.2, **kwargs)
    top = next(b for b in delayed.bidders if b.unique_id == plain.sales[0].winner)
    loss = plain.sales[0].price - delayed.sales[0].price
    assert -1e-12 <= loss <= 0.5 * top.delay + 1e-12


@pytest.mark.parametrize("seed", range(10))
def test_delays_do_not_change_the_values(seed):
    plain = run(rng=seed)
    delayed = run(mean_delay=0.3, rng=seed)
    assert [b.value for b in plain.bidders] == [b.value for b in delayed.bidders]
    assert all(0 <= b.delay <= 0.6 for b in delayed.bidders)


@pytest.mark.parametrize("seed", range(10))
def test_a_slow_clock_brings_back_the_sealed_bid_outcome(seed):
    """At speed 0.001 a delay of at most 0.4 moves a price by at most 0.0004."""
    plain = run(n_myopic=5, rng=seed)
    slow = run(n_myopic=5, clock_speed=1e-3, mean_delay=0.2, rng=seed)
    assert [s.winner for s in slow.sales] == [s.winner for s in plain.sales]
    for a, b in zip(slow.sales, plain.sales):
        assert 0 <= b.price - a.price <= 1e-3 * 0.4 + 1e-12


@pytest.mark.parametrize("seed", range(8))
@pytest.mark.parametrize("delay", [0.0, 0.2])
def test_rewinding_without_a_change_replays_the_same_sales(delay, seed):
    model = run(n_myopic=4, clock_speed=0.3, mean_delay=delay, record=True, rng=seed)
    assert len(model.tape) == model.n_lots
    before = [tuple(row.values()) for row in model.sale_rows()]
    for lot in range(1, model.n_lots + 1):
        resumed = model.rewind(lot)
        assert [tuple(r.values()) for r in resumed.sale_rows()] == before
    assert [tuple(row.values()) for row in model.sale_rows()] == before  # untouched


def _all_equilibrium(model):
    for bidder in model.bidders:
        bidder.strategy = "equilibrium"


@pytest.mark.parametrize("seed", range(8))
def test_rewinding_to_lot_one_with_a_change_equals_a_fresh_run(seed):
    model = run(n_myopic=6, mean_delay=0.2, clock_speed=0.3, record=True, rng=seed)
    counterfactual = model.rewind(1, _all_equilibrium)
    fresh = run(
        values=[b.value for b in model.bidders],
        delays=[b.delay for b in model.bidders],
        clock_speed=0.3,
    )
    # Bidders are the first agents of both models, so their ids agree.
    assert [(s.winner, s.price) for s in counterfactual.sales] == [
        (s.winner, s.price) for s in fresh.sales
    ]


@pytest.mark.parametrize("seed", range(8))
@pytest.mark.parametrize("lot", [2, 3, 4])
def test_a_change_at_a_lot_leaves_the_earlier_lots_alone(lot, seed):
    model = run(n_myopic=6, record=True, rng=seed)
    counterfactual = model.rewind(lot, _all_equilibrium)
    assert counterfactual.sales[: lot - 1] == model.sales[: lot - 1]


@pytest.mark.parametrize("seed", range(8))
def test_switching_rules_at_the_last_lot_changes_nothing(seed):
    """On the last lot the myopic and the equilibrium rule are the same bid."""
    model = run(n_myopic=6, record=True, rng=seed)
    last = model.rewind(model.n_lots, _all_equilibrium)
    assert [s.price for s in last.sales] == [s.price for s in model.sales]


def test_rewind_needs_a_tape():
    with pytest.raises(ValueError):
        run(rng=1).rewind(1)


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(mean_delay=-0.1),
        dict(delays=[0.1] * 9),
        dict(delays=[-0.1] + [0.0] * 9),
        dict(valuation="lognormal"),
    ],
)
def test_bad_delay_and_valuation_parameters_are_rejected(kwargs):
    with pytest.raises(ValueError):
        SequentialDutchAuction(**kwargs)
