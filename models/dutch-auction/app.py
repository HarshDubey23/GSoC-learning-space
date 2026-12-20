"""The Dutch clock, live.

    solara run app.py

Each step moves time on by one unit. Left: the bidders still in the market, each with
its value (light bar) and the price at which it decides to buy (dot, coloured by rule);
the black line is the clock, falling. With reaction delays a bidder's press lands lower,
at the cross: the first cross the clock reaches buys the lot. Middle: the price of every
lot sold so far, against the exact expected path of an all-equilibrium and an
all-myopic market of the same size. Right: rewind this market to a lot, change one
thing, and replay it from there.
"""

import copy

import solara
from matplotlib.figure import Figure
from mesa.visualization import SolaraViz
from mesa.visualization.utils import update_counter

import theory
from model import START_PRICE, SequentialDutchAuction

COLORS = {"equilibrium": "#1b6ca8", "myopic": "#d1495b", "truthful": "#6c757d"}


class LiveAuction(SequentialDutchAuction):
    """The model, with slider combinations it would reject turned into valid ones."""

    def __init__(
        self,
        n_bidders=10,
        n_lots=5,
        n_myopic=3,
        n_truthful=0,
        clock_speed=0.05,
        mean_delay=0.0,
        rng=None,
    ):
        n_lots = max(1, min(n_lots, n_bidders - 1))
        n_myopic = min(n_myopic, n_bidders)
        n_truthful = min(n_truthful, n_bidders - n_myopic)
        super().__init__(
            n_bidders,
            n_lots,
            n_myopic,
            n_truthful,
            clock_speed=clock_speed,
            mean_delay=mean_delay,
            record=True,
            rng=rng,
        )


@solara.component
def ClockView(model):
    update_counter.get()
    clock = model.clock
    left = sorted(clock.bids, key=lambda b: b.value)
    fig = Figure(figsize=(6.5, 3.65), layout="constrained")
    ax = fig.subplots()
    x = range(len(left))
    ax.bar(x, [b.value for b in left], color="#dddddd", label="value")
    for i, b in enumerate(left):
        ax.plot(i, clock.bids[b], "o", color=COLORS[b.strategy], ms=8)
        if (
            b.delay > 0
        ):  # where the press lands: bid minus what the clock falls meanwhile
            ax.plot(
                i,
                max(0.0, clock.bids[b] - clock.speed * b.delay),
                "x",
                color="black",
                ms=6,
            )
    for rule, color in COLORS.items():  # legend entries
        ax.plot([], [], "o", color=color, label=f"{rule} stop price")
    ax.axhline(clock.reading(), color="black", lw=2, label="clock")
    state = (
        f"sold to bidder {clock.sale.winner} at {clock.sale.price:.3f}"
        if clock.sale
        else f"clock at {clock.reading():.3f}"
    )
    ax.set(
        ylim=(0, START_PRICE),
        xticks=list(x),
        xticklabels=[str(b.unique_id) for b in left],
        xlabel="bidder (still in the market, by value)",
        ylabel="price",
        title=f"Lot {clock.lot} of {model.n_lots}: {state}   (t = {model.time:.0f})",
    )
    ax.legend(
        fontsize=7,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.24),
        ncol=3,
        frameon=False,
    )
    solara.FigureMatplotlib(fig)


@solara.component
def PricePath(model):
    update_counter.get()
    n, k = model.n_bidders, model.n_lots
    lots = range(1, k + 1)
    fig = Figure(figsize=(5.6, 3.6), layout="constrained")
    ax = fig.subplots()
    for rule in ("equilibrium", "myopic"):
        ax.plot(
            lots,
            theory.price_path(rule, n, k),
            "--",
            color=COLORS[rule],
            label=f"expected, all {rule}",
        )
    for sale in model.sales:
        ax.plot(sale.lot, sale.price, "o", color=COLORS[sale.strategy], ms=9)
    ax.set(
        xlim=(0.5, k + 0.5),
        ylim=(0, START_PRICE),
        xticks=list(lots),
        xlabel="lot",
        ylabel="price paid",
        title="This run (dots: colour of the winner's rule)",
    )
    ax.legend(fontsize=8, frameon=False)
    solara.FigureMatplotlib(fig)


def _to_equilibrium(model):
    for bidder in model.bidders:
        if bidder.strategy == "myopic":
            bidder.strategy = "equilibrium"


def _no_delays(model):
    for bidder in model.bidders:
        bidder.delay = 0.0


def _slower(model):
    model.clock_speed /= 2


def _compensate(model):
    model.timing = "compensate"


CHANGES = {
    "Switch myopic bidders": _to_equilibrium,
    "Compensate for delay": _compensate,
    "Halve clock speed": _slower,
    "Remove delays": _no_delays,
}


@solara.component
def Counterfactual(model):
    """Finish a copy of this market, rewind it to a lot, change one thing, replay."""
    update_counter.get()
    lot, set_lot = solara.use_state(1)
    change, set_change = solara.use_state(next(iter(CHANGES)))
    lot = min(lot, model.n_lots)
    finished = copy.deepcopy(model)  # the live market is never touched
    finished.run_to_end()
    replay = finished.rewind(lot, CHANGES[change])

    def revenue(m):
        return sum(s.price for s in m.sales)

    def surplus(m):
        return sum(b.surplus for b in m.bidders)

    lots = range(1, model.n_lots + 1)
    # SolaraViz puts each component in a fixed card (about 390 px high), so the
    # controls share one row and the figure is wide and short enough to fit.
    fig = Figure(figsize=(6, 2.55), layout="constrained")
    ax = fig.subplots()
    ax.plot(
        lots, [s.price for s in finished.sales], "o-", color="black", label="as run"
    )
    ax.plot(
        lots, [s.price for s in replay.sales], "s--", color="#f4a259", label="replayed"
    )
    ax.axvline(lot - 0.5, color="#f4a259", lw=0.8)
    ax.set(
        xlim=(0.5, model.n_lots + 0.5),
        ylim=(0, START_PRICE),
        xticks=list(lots),
        xlabel="lot",
        ylabel="price paid",
    )
    ax.set_title(f"Rewind to lot {lot}: {change}", fontsize=10)
    ax.legend(fontsize=8, frameon=False, loc="lower left")
    moved = [
        b.unique_id
        for a, b in zip(finished.bidders, replay.bidders)
        if a.lot_won != b.lot_won
    ]
    with solara.Column(
        gap="2px", style={"max-height": "365px", "overflow-y": "auto", "min-width": "0"}
    ):
        with solara.Row(
            gap="12px", style={"align-items": "center", "flex-wrap": "wrap"}
        ):
            with solara.Column(style={"flex": "1 1 135px", "min-width": "0"}):
                solara.SliderInt(
                    "rewind to lot",
                    value=lot,
                    on_value=set_lot,
                    min=1,
                    max=model.n_lots,
                    thumb_label="always",
                )
            solara.Select(
                "change", value=change, values=list(CHANGES), on_value=set_change
            )
        solara.FigureMatplotlib(fig)
        solara.Text(
            f"Seller {revenue(finished):.3f} -> {revenue(replay):.3f}, "
            f"bidders {surplus(finished):.3f} -> {surplus(replay):.3f}; "
            f"bidders reassigned: {len(moved)}",
            style={"font-size": "13px"},
        )


model_params = {
    "n_bidders": {
        "type": "SliderInt",
        "value": 10,
        "min": 3,
        "max": 20,
        "label": "bidders",
    },
    "n_lots": {"type": "SliderInt", "value": 5, "min": 1, "max": 19, "label": "lots"},
    "n_myopic": {
        "type": "SliderInt",
        "value": 3,
        "min": 0,
        "max": 20,
        "label": "myopic",
    },
    "n_truthful": {
        "type": "SliderInt",
        "value": 0,
        "min": 0,
        "max": 20,
        "label": "truthful",
    },
    "clock_speed": {
        "type": "SliderFloat",
        "value": 0.05,
        "min": 0.01,
        "max": 2.0,
        "step": 0.01,
        "label": "clock speed (price per step)",
    },
    "mean_delay": {
        "type": "SliderFloat",
        "value": 0.0,
        "min": 0.0,
        "max": 0.5,
        "step": 0.05,
        "label": "mean reaction delay (steps)",
    },
}

page = SolaraViz(
    LiveAuction(),
    components=[ClockView, PricePath, Counterfactual],
    model_params=model_params,
    name="Sequential Dutch auctions",
)
