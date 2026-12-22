"""A winner who can take several lots at the price on the clock."""

import copy

import numpy as np
import pytest

import study_units
from model import SequentialDutchAuction
from strategies import equilibrium, myopic, option_share


def run(**kwargs):
    model = SequentialDutchAuction(**kwargs)
    model.run_to_end()
    return model


@pytest.mark.parametrize("n,k", [(2, 1), (5, 2), (10, 5), (25, 10)])
def test_the_rule_joins_the_two_old_ones(n, k):
    assert option_share(n, k, 0.0) == pytest.approx(equilibrium(1.0, 1, n, k))
    assert option_share(n, k, 1.0) == pytest.approx(myopic(1.0, 1, n, k))
    between = [option_share(n, k, w) for w in np.linspace(0, 1, 11)]
    assert between == sorted(between)


@pytest.mark.parametrize("seed", range(20))
def test_every_sale_follows_the_rule_and_every_lot_is_sold(seed):
    model = run(n_bidders=9, n_lots=6, take_more=0.5, rng=seed)
    left, active = 6, sorted((b.value for b in model.bidders), reverse=True)
    for j, sale in enumerate(model.sales):
        assert sale.value == active[j]  # highest value left, each winner leaves
        share = option_share(9 - j, left, 0.5)
        assert sale.price == pytest.approx(share * active[j], abs=1e-12)
        assert 1 <= sale.units <= left
        left -= sale.units
    assert left == model.lots_left == 0
    paid = sum(b.units * (b.value - b.paid) for b in model.bidders)
    assert sum(s.units for s in model.sales) == sum(b.units for b in model.bidders) == 6
    assert sum(b.surplus for b in model.bidders) == pytest.approx(paid)


def test_certain_demand_sells_everything_at_the_first_stop():
    model = run(n_bidders=8, n_lots=5, take_more=1.0, rng=3)
    (sale,) = model.sales
    assert sale.units == 5
    assert sale.price == pytest.approx(7 / 8 * max(b.value for b in model.bidders))


def test_the_original_auction_draws_nothing_extra():
    one = run(n_bidders=10, n_lots=5, rng=7)
    before = SequentialDutchAuction(n_bidders=10, n_lots=5, rng=7)
    assert one.rng.bit_generator.state == before.rng.bit_generator.state
    assert [s.units for s in one.sales] == [1] * 5


def test_a_replay_takes_the_same_units():
    model = run(n_bidders=12, n_lots=8, take_more=0.4, record=True, rng=5)
    assert len(model.sales) >= 3
    kept = copy.deepcopy(model.sales)
    assert model.rewind(2).sales == kept
    assert model.sales == kept


@pytest.mark.parametrize("units", [2, 3, 4])
@pytest.mark.parametrize("take_more", [0.0, 0.3, 0.7, 1.0])
def test_no_other_first_bid_pays_more(units, take_more):
    """Integrate the expected surplus over the rivals, without the model.

    A bidder with value v copies the bid of value x in the first sale, against seven
    rivals who follow the rule, and then plays on as well as it can.
    """
    grid = np.linspace(0, 1, 801)
    v = 0.8

    def wins(left):
        return sum(take_more**i for i in range(left))

    def surplus(bidders, left, top):
        """Surplus of each copied value in ``grid`` when rivals are below ``top``."""
        x = np.minimum(grid, top)
        density = (bidders - 1) * grid ** (bidders - 2) / top ** (bidders - 1)
        later = np.zeros_like(grid)
        for taken in range(1, left):
            p = take_more ** (taken - 1) * (1 - take_more)
            later += p * best(bidders - 1, left - taken)
        inside = density * later
        steps = (inside[1:] + inside[:-1]) / 2 * np.diff(grid) * (grid[1:] <= top)
        tail = np.r_[np.cumsum(steps[::-1])[::-1], 0.0]  # from x to top
        bid = option_share(bidders, left, take_more) * x
        won = (x / top) ** (bidders - 1) * wins(left) * (v - bid)
        return won + np.interp(x, grid, tail)

    cache = {}

    def best(bidders, left):
        """Surplus from playing on, for every highest rival value in ``grid``."""
        if (bidders, left) not in cache:
            tops = np.maximum(grid, grid[1])
            cache[bidders, left] = np.array(
                [surplus(bidders, left, top).max() for top in tops]
            )
        return cache[bidders, left]

    first = surplus(8, units, 1.0)
    own = np.interp(v, grid, first)
    assert first.max() - own < 1e-5
    # Skipping the first sale costs nothing if a later one is certain (Weber), and
    # costs something once the winner may take what is left.
    skipping = own - first[0]
    assert skipping > 0.002 if take_more else abs(skipping) < 1e-5
    assert own - first[-1] > 0.001  # copying a very high bid costs too


def test_the_study_formulas_match_simulated_lots():
    take_more, bidders = 0.5, 12
    lots = study_units.simulate(bidders, 3, take_more, runs=1500)
    for path in study_units.THREE:
        p = study_units.path_probability(path, take_more)
        share = np.mean([q == path for q, _ in lots])
        assert abs(share - p) < 4 * np.sqrt(p * (1 - p) / len(lots))
    assert sum(
        study_units.path_probability(p, take_more) for p in study_units.THREE
    ) == pytest.approx(1)
    for taken in (1, 2):
        moves = np.array([d[0] for q, d in lots if q[0] == taken])
        expected = study_units.change(bidders, 3, taken, take_more)
        assert abs(moves.mean() - expected) < 4 * moves.std() / np.sqrt(len(moves))
    ones = np.array([d[0] > 0 for q, d in lots if q[0] == 1])
    p = study_units.rises(bidders, 3, take_more)
    assert abs(ones.mean() - p) < 4 * np.sqrt(p * (1 - p) / len(ones))


def test_the_lot_sizes_give_back_the_sales_of_table_8():
    take_more = 0.7
    lots = study_units.lot_sizes(take_more)
    sales = np.zeros(11)
    for size, count in enumerate(lots, 1):
        reach = np.zeros(11)  # chance that a sale starts with this many units left
        reach[size] = 1
        for left in range(size, 1, -1):
            for taken in range(1, left):
                reach[left - taken] += (
                    reach[left] * take_more ** (taken - 1) * (1 - take_more)
                )
        sales += count * reach
    assert sales[1:] == pytest.approx(study_units.SALES)
    assert (lots > 0).all()


def test_the_batch_matches_simulated_lots():
    take_more, bidders, units = 0.5, 12, 4
    lots = study_units.simulate(bidders, units, take_more, runs=1500)
    prices = study_units.batch(bidders, [units] * 200_000, take_more)
    moves = 100 * np.diff(np.log(prices), axis=1)
    for j in range(units - 1):
        mesa = np.array([d[j] for _, d in lots if len(d) > j])
        fast = moves[~np.isnan(moves[:, j]), j]
        assert abs(mesa.mean() - fast.mean()) < 4 * mesa.std() / np.sqrt(len(mesa))
        goes_on = len(fast) / len(prices)
        assert abs(len(mesa) / len(lots) - goes_on) < 4 * np.sqrt(
            goes_on * (1 - goes_on) / len(lots)
        )
        rise = (fast > 0).mean()
        assert abs((mesa > 0).mean() - rise) < 4 * np.sqrt(
            rise * (1 - rise) / len(mesa)
        )


def test_the_noise_fills_the_spread_and_changes_nothing_else():
    take_more, bidders = study_units.fit()
    sizes = [2] * 200_000
    quiet = study_units.batch(bidders, sizes, take_more)
    noisy = study_units.batch(
        bidders, sizes, take_more, study_units.missing_noise(bidders)
    )
    assert (np.isnan(quiet) == np.isnan(noisy)).all()
    before, after = (100 * np.diff(np.log(p))[:, 0] for p in (quiet, noisy))
    assert np.nanstd(before) == pytest.approx(100 / (bidders - 1), rel=0.02)
    assert np.nanstd(after) == pytest.approx(study_units.field_spread(), rel=0.02)
    assert np.nanmean(after) == pytest.approx(np.nanmean(before), abs=0.15)


@pytest.mark.parametrize(
    "bad",
    [
        {"take_more": -0.1},
        {"take_more": 1.1},
        {"take_more": 0.5, "valuation": "beta22"},
        {"take_more": 0.5, "n_lots": 1, "timing": "best_response"},
    ],
)
def test_unsupported_choices_are_rejected(bad):
    with pytest.raises(ValueError):
        SequentialDutchAuction(**bad)
