"""The clock before mesa#5045: one threshold, whose limit moves from bidder to bidder."""

from __future__ import annotations

import math

from mesa.experimental.mesa_signals import HasEmitters, Observable
from mesa.experimental.states import ContinuousState, Threshold

from .base import START_PRICE, BaseClock


def _falling(clock: Clock) -> float:
    return -clock.speed


class Clock(BaseClock, HasEmitters):
    price = ContinuousState(fallback_value=START_PRICE, rate=_falling)
    # Observable, or the price would keep falling at the old speed after a change.
    speed = Observable()
    # The next price where something happens: a stop price, or the start of the slow part.
    best_bid = Observable()
    _decide = Threshold(
        state=price, limit=best_bid, callback="decide", direction="falling"
    )

    def __init__(self, model, lot, bids):
        super().__init__(model, lot, bids)
        self.speed = model.clock_speed
        self._slow_from = model.slow_from
        # Set the limit before the price: setting the price arms the threshold,
        # and arming reads the limit (mesa#4336 discusses this order).
        self.best_bid = self._next_limit()
        self.price = START_PRICE
        # A limit at the opening price has no future crossing. Dispatch all
        # opening decisions now, while their presses still incur the full delay.
        if self.best_bid == START_PRICE:
            self.decide()

    def _next_limit(self) -> float:
        """-inf means nothing is left to wait for."""
        bid = self.bids[self._waiting[0]] if self._waiting else -math.inf
        return max(bid, self._slow_from)

    def decide(self) -> None:
        """The clock reached ``best_bid``: those bidders press."""
        reached = self.best_bid
        if reached == self._slow_from:
            self._slow_from = -math.inf
            self.speed = self.model.slow_speed
        while self._waiting and self.bids[self._waiting[0]] >= reached:
            self.send(self._waiting.pop(0))
        # Moving the limit makes Mesa schedule the next crossing.
        self.best_bid = self._next_limit()

    def close(self) -> None:
        self.best_bid = -math.inf
