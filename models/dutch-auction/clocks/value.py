"""The clock on Mesa main: every bidder watches the price with their own threshold."""

from mesa.experimental.continuous_values import ContinuousValue

from .base import START_PRICE, BaseClock


class Clock(BaseClock):
    def __init__(self, model, lot, bids):
        super().__init__(model, lot, bids)
        self._price = ContinuousValue(model, START_PRICE, rate=-model.clock_speed)
        self._price.when_below(model.slow_from, self.slow_down)
        for bidder in self._waiting:
            # A limit at the opening price has no future crossing.
            if bids[bidder] >= START_PRICE:
                self.send(bidder)
            else:
                self._price.when_below(bids[bidder], bidder.decide)

    @property
    def price(self) -> float:
        return self._price.value

    def slow_down(self) -> None:
        self._price.rate = -self.model.slow_speed

    def close(self) -> None:
        self._price.rate = 0
