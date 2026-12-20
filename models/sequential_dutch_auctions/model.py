"""Sequential Dutch auctions on Mesa.

``k`` identical lots are sold one after another to ``n`` bidders who each want one lot.
For every lot a clock starts at 1.0 and the price falls at a constant speed. Each bidder
still in the market picks a stop price when the lot opens (``strategies.py``); the clock
stops at the highest one, that bidder pays it and leaves, and the next lot opens after a
short gap.

The price is a Mesa ``ContinuousState``, so it can be read at any moment, and the stop is
a ``Threshold`` on it: Mesa schedules the sale as one event at the exact time the price
reaches the highest bid, so the sale does not wait for a time step.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import mesa
from mesa.experimental.mesa_signals import HasEmitters, Observable
from mesa.experimental.states import ContinuousState, Threshold

from strategies import STRATEGIES

START_PRICE = 1.0


def _falling(clock: Clock) -> float:
    return -clock.speed


@dataclass(frozen=True)
class Sale:
    """One sold lot."""

    lot: int
    opened_at: float
    sold_at: float
    price: float  # the winning stop price, which is what the winner pays
    clock_price: float  # what the clock read when the threshold fired
    winner: int  # unique_id of the winning bidder
    strategy: str
    value: float
    bidders: int  # bidders still in the market when the lot opened


class Bidder(mesa.Agent):
    """A bidder with a private value who wants one lot."""

    def __init__(self, model: SequentialDutchAuction, value: float, strategy: str):
        super().__init__(model)
        if strategy not in STRATEGIES:
            raise ValueError(f"unknown strategy {strategy!r}")
        self.value = value
        self.strategy = strategy
        self.lot_won: int | None = None
        self.paid = 0.0

    def stop_price(self, lot: int) -> float:
        rule = STRATEGIES[self.strategy]
        return rule(self.value, lot, self.model.n_bidders, self.model.n_lots)

    @property
    def surplus(self) -> float:
        return self.value - self.paid if self.lot_won is not None else 0.0


class Clock(mesa.Agent, HasEmitters):
    """The Dutch clock for one lot."""

    price = ContinuousState(fallback_value=START_PRICE, rate=_falling)
    best_bid = Observable()
    _stop = Threshold(state=price, limit=best_bid, callback="stop", direction="falling")

    def __init__(
        self, model: SequentialDutchAuction, lot: int, bids: dict, speed: float
    ):
        super().__init__(model)
        self.lot = lot
        self.bids = bids
        self.speed = speed
        self.opened_at = model.time
        self.sale: Sale | None = None
        # Set the limit before the price: setting the price arms the threshold,
        # and arming reads the limit (mesa#4336 discusses this order).
        self.best_bid = max(bids.values())
        self.price = START_PRICE

    def reading(self) -> float:
        """The price shown on the clock: falling while open, frozen once sold."""
        return self.price if self.sale is None else self.sale.price

    def stop(self) -> None:
        # Highest bid wins; an exact tie goes to the bidder created first.
        winner = max(self.bids, key=lambda b: (self.bids[b], -b.unique_id))
        self.sale = Sale(
            lot=self.lot,
            opened_at=self.opened_at,
            sold_at=self.model.time,
            price=self.bids[winner],
            clock_price=self.price,
            winner=winner.unique_id,
            strategy=winner.strategy,
            value=winner.value,
            bidders=len(self.bids),
        )
        self.model.close_lot(self.sale, winner)


class SequentialDutchAuction(mesa.Model):
    """``n_bidders`` bidders, ``n_lots`` lots, one Dutch clock per lot.

    The first ``n_myopic`` bidders follow ``myopic``, the next ``n_truthful`` follow
    ``truthful`` and the rest follow ``equilibrium``. Values are drawn before the rules
    are assigned, so two runs with the same seed and different mixes face the same
    values (common random numbers).
    """

    def __init__(
        self,
        n_bidders: int = 10,
        n_lots: int = 5,
        n_myopic: int = 0,
        n_truthful: int = 0,
        clock_speed: float = 0.05,
        gap: float = 2.0,
        values=None,
        rng=None,
    ):
        super().__init__(rng=rng)
        if not 1 <= n_lots < n_bidders:
            raise ValueError("need 1 <= n_lots < n_bidders")
        if n_myopic < 0 or n_truthful < 0 or n_myopic + n_truthful > n_bidders:
            raise ValueError("n_myopic and n_truthful must fit in n_bidders")
        if clock_speed <= 0 or gap < 0:
            raise ValueError("clock_speed must be positive and gap non-negative")
        if values is None:
            values = self.rng.random(n_bidders)
        if len(values) != n_bidders or not all(0 <= v < START_PRICE for v in values):
            raise ValueError(f"need {n_bidders} values in [0, {START_PRICE})")

        self.n_bidders = n_bidders
        self.n_lots = n_lots
        self.clock_speed = clock_speed
        self.gap = gap
        rules = ["myopic"] * n_myopic + ["truthful"] * n_truthful
        rules += ["equilibrium"] * (n_bidders - len(rules))
        self.bidders = [Bidder(self, float(v), r) for v, r in zip(values, rules)]
        self.sales: list[Sale] = []
        self.clock: Clock | None = None
        self.open_lot()

    def open_lot(self) -> None:
        lot = len(self.sales) + 1
        bids = {b: b.stop_price(lot) for b in self.bidders if b.lot_won is None}
        self.clock = Clock(self, lot, bids, self.clock_speed)

    def close_lot(self, sale: Sale, winner: Bidder) -> None:
        winner.lot_won = sale.lot
        winner.paid = sale.price
        self.sales.append(sale)
        if len(self.sales) < self.n_lots:
            self.schedule_event(self.open_lot, after=self.gap)
        else:
            self.running = False

    def run_to_end(self) -> None:
        """Run until every lot is sold. A lot takes at most 1 / clock_speed + gap."""
        while self.running:
            self.run_for(START_PRICE / self.clock_speed + self.gap)

    def sale_rows(self) -> list[dict]:
        return [asdict(s) for s in self.sales]

    def bidder_rows(self) -> list[dict]:
        return [
            {
                "bidder": b.unique_id,
                "strategy": b.strategy,
                "value": b.value,
                "lot_won": b.lot_won,
                "paid": b.paid,
                "surplus": b.surplus,
            }
            for b in self.bidders
        ]
