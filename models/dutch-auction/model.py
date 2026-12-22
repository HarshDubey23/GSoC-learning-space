"""Sequential Dutch auctions on Mesa.

``k`` identical lots are sold one after another to ``n`` bidders who each want one lot.
For every lot a clock starts at 1.0 and the price falls at a constant speed, or at a
second, slower speed once it reaches ``slow_from``. With ``take_more`` a winner can
take several lots at the price on the clock, as at the Aalsmeer flower auction. Each bidder
still in the market picks a stop price when the lot opens (``valuations.py`` gives the
rules for each value distribution). When the clock reaches a bidder's stop price the
bidder decides to buy, and the button press reaches the clock ``delay`` time units later.
The first press stops the clock; that bidder pays what the clock shows and leaves, and
the next lot opens after a short gap. With no delays this is a sealed-bid auction; with
delays the clock speed changes who wins and what they pay.

The clock uses a Mesa ``ContinuousState``. Decisions at opening run immediately.
Later decisions use a ``Threshold`` crossing and each press is one scheduled event.
"""

from __future__ import annotations

import copy
import math
from dataclasses import asdict, dataclass

import mesa
from mesa.experimental.mesa_signals import HasEmitters, Observable
from mesa.experimental.scenarios import Scenario
from mesa.experimental.states import ContinuousState, Threshold

from strategies import STRATEGIES, best_response_stop, option_share
from valuations import VALUATIONS

START_PRICE = 1.0


def _falling(clock: Clock) -> float:
    return -clock.speed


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


class Bidder(mesa.Agent):
    """A bidder with a private value who wants one lot."""

    def __init__(
        self,
        model: SequentialDutchAuction,
        value: float,
        strategy: str,
        delay: float = 0.0,
    ):
        super().__init__(model)
        if strategy not in STRATEGIES:
            raise ValueError(f"unknown strategy {strategy!r}")
        self.value = value
        self.strategy = strategy
        self.delay = delay
        self.lot_won: int | None = None
        self.units = 0
        self.paid = 0.0  # per lot taken

    def target_price(self, lot: int) -> float:
        if self.strategy == "truthful":
            return self.value
        model = self.model
        if model.take_more and self.strategy == "equilibrium":
            left = model.n_bidders - lot + 1
            return self.value * option_share(left, model.lots_left, model.take_more)
        rule = getattr(self.model.valuation, self.strategy)
        return float(rule(self.value, lot, model.n_bidders, model.n_lots))

    def stop_price(self, lot: int) -> float:
        """The decision threshold, before the press travels to the clock."""
        model = self.model
        if model.timing != "naive" and model.slow_from > 0:
            raise ValueError("a slow part needs timing='naive'")
        if model.timing == "best_response" and self is model.bidders[0]:
            return best_response_stop(
                self.value,
                self.delay,
                model.clock_speed,
                model.mean_delay,
                model.n_bidders,
            )
        target = self.target_price(lot)
        if model.timing == "compensate":
            shift = model.compensation * model.clock_speed * self.delay
            return min(START_PRICE, target + shift)
        return target

    def press(self) -> None:
        """The button press reaches the clock."""
        self.model.clock.press(self)

    @property
    def surplus(self) -> float:
        return self.units * (self.value - self.paid)


class Clock(mesa.Agent, HasEmitters):
    """The Dutch clock for one lot."""

    price = ContinuousState(fallback_value=START_PRICE, rate=_falling)
    # Observable, or the price would keep falling at the old speed after a change.
    speed = Observable()
    # The next price where something happens: a stop price, or the start of the slow part.
    best_bid = Observable()
    _decide = Threshold(
        state=price, limit=best_bid, callback="decide", direction="falling"
    )

    def __init__(
        self, model: SequentialDutchAuction, lot: int, bids: dict, speed: float
    ):
        super().__init__(model)
        self.lot = lot
        self.bids = bids
        self.speed = self._fast = speed
        self._slow_from = model.slow_from
        self.opened_at = model.time
        self.sale: Sale | None = None
        # Highest stop price first; an exact tie keeps the bidder created first ahead.
        self._waiting = sorted(bids, key=lambda b: (-bids[b], b.unique_id))
        self._presses = []
        # Set the limit before the price: setting the price arms the threshold,
        # and arming reads the limit (mesa#4336 discusses this order).
        self.best_bid = self._next_limit()
        self.price = START_PRICE
        # A limit at the opening price has no future crossing. Dispatch all
        # opening decisions now, while their presses still incur the full delay.
        if self.best_bid == START_PRICE:
            self.decide()

    def reading(self) -> float:
        """The price shown on the clock: falling while open, frozen once sold."""
        return self.price if self.sale is None else self.sale.price

    def shown_after(self, price: float, delay: float) -> float:
        """What the clock shows ``delay`` after it showed ``price``."""
        slow_from = self.model.slow_from
        fast = min(delay, max(0.0, (price - slow_from) / self._fast))
        slow = self.model.slow_speed * (delay - fast)
        return max(0.0, price - self._fast * fast - slow)

    def _next_limit(self) -> float:
        """-inf means nothing is left to wait for."""
        bid = self.bids[self._waiting[0]] if self._waiting else -math.inf
        return max(bid, self._slow_from)

    def decide(self) -> None:
        """The clock reached ``best_bid``: those bidders press, each after its delay."""
        reached = self.best_bid
        if reached == self._slow_from:
            self._slow_from = -math.inf
            self.speed = self.model.slow_speed
        while self._waiting and self.bids[self._waiting[0]] >= reached:
            bidder = self._waiting.pop(0)
            # A method of the bidder and not a partial: Mesa holds callbacks weakly,
            # and a deep copy of the model could lose a partial.
            press = self.model.schedule_event(bidder.press, after=bidder.delay)
            self._presses.append(press)
        # Moving the limit makes Mesa schedule the next crossing.
        self.best_bid = self._next_limit()

    def press(self, winner: Bidder) -> None:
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
        self.best_bid = -math.inf
        for press in self._presses:
            press.cancel()
        self.model.close_lot(self.sale, winner)


class SequentialDutchAuction(mesa.Model):
    """``n_bidders`` bidders, ``n_lots`` lots, one Dutch clock per lot.

    The first ``n_myopic`` bidders follow ``myopic``, the next ``n_truthful`` follow
    ``truthful`` and the rest follow ``equilibrium``. Values are drawn before the rules
    are assigned, so two runs with the same seed and different mixes face the same
    values (common random numbers). Delays are drawn after the values, uniform on
    ``[0, 2 * mean_delay]``, so turning delays on does not change the values either.

    Timing is independent of the value rule. "naive" ignores latency.
    "compensate" advances every decision by the bidder's known delay, or by the
    share ``compensation`` of it.
    "best_response" optimizes bidder 0 against naive rivals in a single
    uniform auction. Explicit draws do not change its distributional beliefs.

    ``take_more`` is the chance that a winner takes one more lot at the same price,
    asked again after each lot. The winner still leaves after one stop of the clock.
    ``equilibrium`` bidders then follow ``strategies.option_share``.

    ``slow_from`` and ``slow_speed`` slow every clock down once its price reaches
    ``slow_from``. The other timing policies assume one speed, so they reject this.

    With ``record=True`` the model keeps a tape: a copy of the market just before each
    lot opens. ``rewind(lot, change)`` resumes a copy from there, after ``change`` has
    been applied to it, which is how the counterfactuals are run.
    """

    def __init__(
        self,
        n_bidders: int = 10,
        n_lots: int = 5,
        n_myopic: int = 0,
        n_truthful: int = 0,
        clock_speed: float = 0.05,
        gap: float = 2.0,
        valuation: str = "uniform",
        mean_delay: float = 0.0,
        values=None,
        delays=None,
        record: bool = False,
        rng=None,
        *,
        timing: str = "naive",
        compensation: float = 1.0,
        slow_from: float | None = None,
        slow_speed: float | None = None,
        take_more: float = 0.0,
        scenario: Scenario | None = None,
    ):
        # ``scenario`` carries the seed and run id when run_scenarios builds the model
        super().__init__(rng=rng, scenario=Scenario if scenario is None else scenario)
        if not 1 <= n_lots < n_bidders:
            raise ValueError("need 1 <= n_lots < n_bidders")
        if n_myopic < 0 or n_truthful < 0 or n_myopic + n_truthful > n_bidders:
            raise ValueError("n_myopic and n_truthful must fit in n_bidders")
        if timing not in ("naive", "compensate", "best_response"):
            raise ValueError("unknown timing policy")
        if timing == "best_response" and (
            n_lots != 1 or valuation != "uniform" or n_truthful or n_myopic
        ):
            raise ValueError(
                "best_response requires one uniform lot and equilibrium rivals"
            )
        if not 0 <= compensation <= 1:
            raise ValueError("need 0 <= compensation <= 1")
        if not 0 <= take_more <= 1:
            raise ValueError("need 0 <= take_more <= 1")
        if take_more and (valuation != "uniform" or timing == "best_response"):
            raise ValueError("take_more needs uniform values and no best_response")
        self.take_more = take_more
        self.timing = timing
        self.compensation = compensation
        self.mean_delay = mean_delay
        if not (
            math.isfinite(clock_speed)
            and math.isfinite(mean_delay)
            and math.isfinite(gap)
            and clock_speed > 0
            and gap >= 0
            and mean_delay >= 0
        ):
            raise ValueError("need clock_speed > 0, gap >= 0 and mean_delay >= 0")
        if (slow_from is None) != (slow_speed is None):
            raise ValueError("give both slow_from and slow_speed, or neither")
        if slow_from is not None and not (
            0 < slow_from < START_PRICE and 0 < slow_speed <= clock_speed
        ):
            raise ValueError(
                f"need 0 < slow_from < {START_PRICE} and 0 < slow_speed <= clock_speed"
            )
        self.slow_from = -math.inf if slow_from is None else slow_from
        self.slow_speed = clock_speed if slow_speed is None else slow_speed
        if valuation not in VALUATIONS:
            raise ValueError(f"unknown valuation {valuation!r}")
        self.valuation = VALUATIONS[valuation]
        if values is None:
            values = self.valuation.sample(self.rng, n_bidders)
        if len(values) != n_bidders or not all(0 <= v < START_PRICE for v in values):
            raise ValueError(f"need {n_bidders} values in [0, {START_PRICE})")
        if delays is None:
            delays = (
                self.rng.uniform(0.0, 2 * mean_delay, n_bidders)
                if mean_delay > 0
                else [0.0] * n_bidders
            )
        if len(delays) != n_bidders or not all(
            math.isfinite(d) and d >= 0 for d in delays
        ):
            raise ValueError(f"need {n_bidders} delays >= 0")

        self.n_bidders = n_bidders
        self.n_lots = n_lots
        self.clock_speed = clock_speed
        self.gap = gap
        rules = ["myopic"] * n_myopic + ["truthful"] * n_truthful
        rules += ["equilibrium"] * (n_bidders - len(rules))
        self.bidders = [
            Bidder(self, float(v), r, float(d))
            for v, r, d in zip(values, rules, delays)
        ]
        self.sales: list[Sale] = []
        self.clock: Clock | None = None
        self.tape: list[SequentialDutchAuction] | None = [] if record else None
        self.open_lot()

    @property
    def lots_left(self) -> int:
        return self.n_lots - sum(s.units for s in self.sales)

    def units_taken(self) -> int:
        """How many of the lots left the winner takes."""
        taken = 1
        while (
            self.take_more
            and taken < self.lots_left
            and self.rng.random() < self.take_more
        ):
            taken += 1
        return taken

    def _record(self) -> None:
        if self.tape is None:
            return
        tape, self.tape = self.tape, None  # a copy should not carry the tape
        tape.append(copy.deepcopy(self))
        self.tape = tape

    def rewind(self, lot: int, change=None) -> SequentialDutchAuction:
        """Resume a copy of the market from just before ``lot`` opened.

        ``change(copy)`` runs first, so it can swap rules, delays or the clock speed
        for the rest of the sale. The original model is not touched.
        """
        if self.tape is None:
            raise ValueError("build the model with record=True to rewind it")
        if not 1 <= lot <= len(self.tape):
            raise ValueError("lot must have opened before it can be replayed")
        resumed = copy.deepcopy(self.tape[lot - 1])
        if change is not None:
            change(resumed)
        resumed.open_lot(record=False)
        resumed.run_to_end()
        return resumed

    def open_lot(self, record: bool = True) -> None:
        if record:
            self._record()
        lot = len(self.sales) + 1
        bids = {b: b.stop_price(lot) for b in self.bidders if b.lot_won is None}
        self.clock = Clock(self, lot, bids, self.clock_speed)

    def close_lot(self, sale: Sale, winner: Bidder) -> None:
        winner.lot_won = sale.lot
        winner.units = sale.units
        winner.paid = sale.price
        self.sales.append(sale)
        if self.lots_left:
            self.schedule_event(self.open_lot, after=self.gap)
        else:
            self.running = False

    def run_to_end(self) -> None:
        """Run until every lot is sold.

        A lot takes at most 1 / clock_speed + the longest delay + gap.
        """
        longest = max(b.delay for b in self.bidders)
        # Not self.running: mesa#4905 removes it, and the sales say when to stop.
        while self.lots_left:
            self.run_for(START_PRICE / self.clock_speed + longest + self.gap)

    def sale_rows(self) -> list[dict]:
        return [asdict(s) for s in self.sales]

    def bidder_rows(self) -> list[dict]:
        return [
            {
                "bidder": b.unique_id,
                "strategy": b.strategy,
                "value": b.value,
                "delay": b.delay,
                "lot_won": b.lot_won,
                "paid": b.paid,
                "surplus": b.surplus,
            }
            for b in self.bidders
        ]
