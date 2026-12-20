"""Exercise the same components and interventions used in the interactive demo."""

import pytest
import solara

from app import CHANGES, ClockView, Counterfactual, LiveAuction, PricePath
from study_delays import measures


@pytest.mark.parametrize("bidders,lots", [(3, 1), (10, 5), (20, 19)])
def test_panels_and_replays(bidders, lots):
    live = LiveAuction(
        n_bidders=bidders, n_lots=lots, clock_speed=2, mean_delay=0.5, rng=42
    )
    live.run_for(1)
    snapshot = live.sale_rows()
    for component in (ClockView, PricePath, Counterfactual):
        _, context = solara.render(component(live), handle_error=False)
        context.close()
    assert live.sale_rows() == snapshot
    live.run_to_end()
    lot = min(3, lots)
    for change in CHANGES.values():
        replay = live.rewind(lot, change)
        assert len(replay.sales) == lots
        assert replay.sales[: lot - 1] == live.sales[: lot - 1]


def test_zero_floor_is_needed_to_reconcile_slopes():
    # Use a five-lot game for the E1 regression weights.
    model = LiveAuction(
        n_bidders=10, n_lots=5, n_myopic=0, clock_speed=2, mean_delay=0.5, rng=3
    )
    model.run_to_end()
    r = measures(model)
    assert r["floor_slope"] != 0
    assert r["slope"] == pytest.approx(
        r["bid_slope"] - 2 * r["delay_slope"] + r["floor_slope"]
    )
