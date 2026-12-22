"""A clock that falls fast at first and slows down at ``slow_from``."""

import numpy as np
import pytest

from model import SequentialDutchAuction


def one_lot(values, delays=None, **kwargs):
    params = {"clock_speed": 0.1, "slow_from": 0.5, "slow_speed": 0.02} | kwargs
    model = SequentialDutchAuction(
        n_bidders=len(values),
        n_lots=1,
        n_truthful=len(values),
        values=values,
        delays=delays,
        **params,
    )
    model.run_to_end()
    return model.sales[0]


@pytest.mark.parametrize("bid, sold_at", [(0.6, 4), (0.5, 5), (0.4, 10)])
def test_sale_time_above_at_and_below_the_change(bid, sold_at):
    sale = one_lot([bid, 0.1])
    assert (sale.price, sale.sold_at) == pytest.approx((bid, sold_at))
    assert sale.clock_price == pytest.approx(sale.price)


def test_press_that_travels_across_the_change():
    # Decided at 0.6: one time unit to 0.5, then two more at the slow speed.
    sale = one_lot([0.6, 0.1], delays=[3, 0])
    assert sale.price == pytest.approx(0.46)
    assert sale.clock_price == pytest.approx(0.46)


def test_slowing_down_can_change_the_winner():
    # At one speed the second bidder overtakes; the slow part lets the first press land.
    values, delays = [0.49, 0.46], [1, 0]
    steady = one_lot(values, delays, slow_from=None, slow_speed=None)
    assert steady.value == 0.46
    assert one_lot(values, delays).value == 0.49


@pytest.mark.parametrize("seed", range(30))
def test_prices_match_the_clock_and_a_direct_calculation(seed):
    fast, slow, start = 2.0, 0.1, 0.4
    model = SequentialDutchAuction(
        clock_speed=fast, slow_from=start, slow_speed=slow, mean_delay=0.2, rng=seed
    )
    model.run_to_end()

    def when(price):
        return (1 - max(price, start)) / fast + max(0, start - price) / slow

    left = list(model.bidders)
    for sale in model.sales:
        # Independent of the events: every bidder's landing time, earliest first.
        lands = [when(b.target_price(sale.lot)) + b.delay for b in left]
        first = int(np.argmin(lands))
        assert sale.winner == left.pop(first).unique_id
        assert sale.sold_at - sale.opened_at == pytest.approx(min(lands))
        assert sale.price == pytest.approx(max(0, sale.clock_price), abs=1e-12)


@pytest.mark.parametrize("seed", range(5))
def test_equal_speeds_change_nothing(seed):
    params = {"clock_speed": 0.5, "mean_delay": 0.2, "rng": seed}
    split = SequentialDutchAuction(**params, slow_from=0.4, slow_speed=0.5)
    plain = SequentialDutchAuction(**params)
    for model in (split, plain):
        model.run_to_end()
    for a, b in zip(split.sales, plain.sales, strict=True):
        assert a.winner == b.winner
        assert (a.price, a.sold_at) == pytest.approx((b.price, b.sold_at))


@pytest.mark.parametrize(
    "bad",
    [
        {"slow_from": 0.5},
        {"slow_speed": 0.01},
        {"slow_from": 1.0, "slow_speed": 0.01},
        {"slow_from": 0.5, "slow_speed": 0.06},
        {"slow_from": 0.5, "slow_speed": 0},
        {"slow_from": 0.5, "slow_speed": 0.01, "timing": "compensate"},
    ],
)
def test_rejects_slow_parts_that_do_not_make_sense(bad):
    with pytest.raises(ValueError):
        SequentialDutchAuction(rng=1, **bad)
