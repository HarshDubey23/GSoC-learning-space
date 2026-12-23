"""What the clock does in every version: carry the presses, stop, and note the sale."""

import math
from dataclasses import dataclass

import mesa

START_PRICE = 1.0


@dataclass(frozen=True)
class Sale:
    """One stop of the clock: one lot, or more when the winner takes several."""

    lot: int  # counts the stops
    opened_at: float
    sold_at: float
    price: float  # what the clock shows one delay after the stop price
    clock_price: float  # the clock's own reading at the press, for checking
    winner: int  # unique_id of the winning bidder
    strategy: str
    value: float
    bidders: int  # bidders still in the market when the lot opened
    bid: float = math.nan  # the winner's stop price
    delay: float = 0.0  # the winner's reaction delay
    units: int = 1  # lots taken at this price


class BaseClock(mesa.Agent):
    """The Dutch clock for one lot.

    A version has a ``price`` that falls from ``START_PRICE``, calls ``send`` for each
    bidder whose stop price it reaches, and stops watching in ``close``.
    """

    def __init__(self, model, lot: int, bids: dict):
        super().__init__(model)
        self.lot = lot
        self.bids = bids
        self.opened_at = model.time
        self.sale: Sale | None = None
        self._presses = []
        # Highest stop price first; an exact tie keeps the bidder created first ahead.
        self._waiting = sorted(bids, key=lambda b: (-bids[b], b.unique_id))

    def reading(self) -> float:
        """The price shown on the clock: falling while open, frozen once sold."""
        return self.price if self.sale is None else self.sale.price

    def shown_after(self, price: float, delay: float) -> float:
        """What the clock shows ``delay`` after it showed ``price``."""
        model = self.model
        fast = min(delay, max(0.0, (price - model.slow_from) / model.clock_speed))
        slow = model.slow_speed * (delay - fast)
        return max(0.0, price - model.clock_speed * fast - slow)

    def send(self, bidder) -> None:
        """The bidder presses now. The press arrives after the bidder's delay."""
        # A method of the bidder and not a partial: Mesa holds callbacks weakly,
        # and a deep copy of the model could lose a partial.
        press = self.model.schedule_event(bidder.press, after=bidder.delay)
        self._presses.append(press)

    def press(self, winner) -> None:
        """The first press to arrive stops the clock."""
        bid = self.bids[winner]
        self.sale = Sale(
            lot=self.lot,
            opened_at=self.opened_at,
            sold_at=self.model.time,
            price=self.shown_after(bid, winner.delay),
            clock_price=self.price,
            winner=winner.unique_id,
            strategy=winner.strategy,
            value=winner.value,
            bidders=len(self.bids),
            bid=bid,
            delay=winner.delay,
            units=self.model.units_taken(),
        )
        self.close()
        for press in self._presses:
            press.cancel()
        self.model.close_lot(self.sale, winner)
