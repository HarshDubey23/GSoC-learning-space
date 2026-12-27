"""Exact checks of the auction mechanics. None of these is statistical."""

import copy
import pickle

import pytest

import clocks
from model import START_PRICE, SequentialDutchAuction
from strategies import STRATEGIES, equilibrium, myopic, truthful

MIXES = [
    (0, 0),
    (10, 0),
    (0, 10),
    (4, 3),
    (1, 0),
    (9, 1),
]  # (n_myopic, n_truthful) of 10


def run(**kwargs):
    model = SequentialDutchAuction(**kwargs)
    model.run_to_end()
    return model


def sealed_bid_ledger(model):
    """Who wins each lot and at what price, worked out without any clock.

    A Dutch auction where bidders fix their stop price in advance is a sealed
    first-price auction, so the clock must give exactly this ledger.
    """
    left = sorted(model.bidders, key=lambda b: b.unique_id)
    ledger = []
    for lot in range(1, model.n_lots + 1):
        bids = [(b.stop_price(lot), -b.unique_id, b) for b in left]
        price, _, winner = max(bids, key=lambda t: t[:2])
        ledger.append((lot, winner.unique_id, price))
        left.remove(winner)
    return ledger


@pytest.mark.parametrize(("n_myopic", "n_truthful"), MIXES)
@pytest.mark.parametrize("seed", range(20))
def test_clock_gives_the_sealed_bid_outcome_at_the_exact_time(
    seed, n_myopic, n_truthful
):
    model = run(n_myopic=n_myopic, n_truthful=n_truthful, rng=seed)

    assert [(s.lot, s.winner, s.price) for s in model.sales] == sealed_bid_ledger(model)
    for sale in model.sales:
        assert sale.clock_price == pytest.approx(sale.price, abs=1e-12)
        expected_wait = (START_PRICE - sale.price) / model.clock_speed
        assert sale.sold_at - sale.opened_at == pytest.approx(expected_wait, abs=1e-9)


@pytest.mark.parametrize(("n_myopic", "n_truthful"), MIXES)
def test_bookkeeping(n_myopic, n_truthful):
    model = run(n_myopic=n_myopic, n_truthful=n_truthful, rng=7)
    winners = [s.winner for s in model.sales]

    assert len(model.sales) == model.n_lots
    assert len(set(winners)) == model.n_lots  # nobody wins twice
    assert [s.bidders for s in model.sales] == list(range(10, 5, -1))
    for b in model.bidders:
        if b.unique_id in winners:
            sale = model.sales[winners.index(b.unique_id)]
            assert (b.lot_won, b.paid, b.surplus) == (
                sale.lot,
                sale.price,
                b.value - sale.price,
            )
            assert 0 <= sale.price <= b.value  # no rule bids above its value
        else:
            assert (b.lot_won, b.paid, b.surplus) == (None, 0.0, 0.0)
    revenue = sum(s.price for s in model.sales)
    surplus = sum(b.surplus for b in model.bidders)
    assert revenue + surplus == pytest.approx(
        sum(s.value for s in model.sales), abs=1e-12
    )
    assert model.stopped


def test_next_lot_opens_one_gap_after_a_sale():
    model = run(gap=3.5, rng=2)
    for before, after in zip(model.sales, model.sales[1:]):
        assert after.opened_at == pytest.approx(before.sold_at + 3.5, abs=1e-12)
    assert model.sales[0].opened_at == 0.0


@pytest.mark.parametrize("rule", ["equilibrium", "myopic", "truthful"])
def test_one_rule_for_all_sells_lot_l_to_the_lth_highest_value(rule):
    for seed in range(30):
        mix = {"myopic": (10, 0), "truthful": (0, 10), "equilibrium": (0, 0)}[rule]
        model = run(n_myopic=mix[0], n_truthful=mix[1], rng=seed)
        ranked = sorted(model.bidders, key=lambda b: b.value, reverse=True)
        assert [s.winner for s in model.sales] == [b.unique_id for b in ranked[:5]]


def test_clock_speed_moves_the_times_but_not_the_outcome():
    ledgers, durations = [], []
    for speed in (0.01, 0.05, 0.4):
        model = run(n_myopic=4, clock_speed=speed, rng=11)
        ledgers.append([(s.winner, s.price) for s in model.sales])
        durations.append([(s.sold_at - s.opened_at) * speed for s in model.sales])
    assert ledgers[0] == ledgers[1] == ledgers[2]
    # the clock covers the same price distance, so time * speed is the same
    assert durations[1] == pytest.approx(durations[0], abs=1e-9)
    assert durations[2] == pytest.approx(durations[0], abs=1e-9)


def test_with_one_lot_the_mix_does_not_matter():
    # With k = 1 the myopic and equilibrium rules are the same rule.
    for seed in range(20):
        ledgers = {
            tuple(
                (s.winner, s.price) for s in run(n_lots=1, n_myopic=m, rng=seed).sales
            )
            for m in range(11)
        }
        assert len(ledgers) == 1


def test_same_seed_same_run_and_values_shared_across_mixes():
    assert run(n_myopic=3, rng=5).sale_rows() == run(n_myopic=3, rng=5).sale_rows()
    assert run(rng=5).sale_rows() != run(rng=6).sale_rows()
    values = [[b.value for b in run(n_myopic=m, rng=5).bidders] for m in (0, 5, 10)]
    assert values[0] == values[1] == values[2]


def test_rules():
    n, k, v = 10, 5, 0.8
    assert equilibrium(v, 1, n, k) == pytest.approx(0.5 * v)  # (n - k) / n
    assert equilibrium(v, 5, n, k) == pytest.approx(5 / 6 * v)  # (n - k) / (n - k + 1)
    assert myopic(v, 1, n, k) == pytest.approx(0.9 * v)  # (n - 1) / n
    assert truthful(v, 3, n, k) == v
    for lot in range(1, k):
        assert myopic(v, lot, n, k) > equilibrium(v, lot, n, k)
    assert myopic(v, k, n, k) == pytest.approx(equilibrium(v, k, n, k))  # last lot
    for rule in STRATEGIES.values():
        assert rule(0.0, 1, n, k) == 0.0


def test_exact_tie_goes_to_the_first_bidder():
    model = run(n_bidders=4, n_lots=2, values=[0.5, 0.5, 0.5, 0.5])
    assert [s.winner for s in model.sales] == [
        model.bidders[0].unique_id,
        model.bidders[1].unique_id,
    ]


def test_clock_reading_freezes_after_the_sale():
    model = SequentialDutchAuction(n_bidders=3, n_lots=2, values=[0.2, 0.6, 0.4], rng=0)
    model.run_for(1.0)
    assert model.clock.reading() == pytest.approx(START_PRICE - model.clock_speed)
    while not model.sales:
        model.run_for(1.0)
    model.run_until(model.sales[0].sold_at + model.gap / 2)
    assert model.clock.reading() == model.sales[0].price


@pytest.mark.parametrize(
    "kwargs",
    [
        {"n_lots": 10},
        {"n_lots": 0},
        {"n_myopic": 6, "n_truthful": 5},
        {"n_myopic": -1},
        {"clock_speed": 0},
        {"gap": -1},
        {"values": [0.5] * 9},
        {"values": [1.0] + [0.5] * 9},
    ],
)
def test_bad_parameters_are_rejected(kwargs):
    with pytest.raises(ValueError):
        SequentialDutchAuction(**kwargs)


def test_a_deepcopy_taken_mid_lot_finishes_like_the_original():
    whole = run(n_myopic=4, rng=21)
    third = whole.sales[2]
    cut = SequentialDutchAuction(n_myopic=4, rng=21)
    cut.run_for((third.opened_at + third.sold_at) / 2)  # halfway down the third clock
    assert len(cut.sales) == 2 and cut.clock.sale is None
    resumed = copy.deepcopy(cut)
    resumed.run_to_end()
    assert resumed.sale_rows() == whole.sale_rows()


@pytest.mark.xfail(
    clocks.API == "state",
    strict=True,
    raises=AttributeError,
    reason="Mesa before #5045 cannot pickle a ContinuousState with a callable rate (mesa#4907)",
)
def test_a_pickle_taken_mid_lot_finishes_like_the_original():
    whole = run(n_myopic=4, rng=21)
    third = whole.sales[2]
    cut = SequentialDutchAuction(n_myopic=4, rng=21)
    cut.run_for((third.opened_at + third.sold_at) / 2)
    resumed = pickle.loads(pickle.dumps(cut))
    resumed.run_to_end()
    assert resumed.sale_rows() == whole.sale_rows()
