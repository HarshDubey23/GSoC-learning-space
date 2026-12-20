"""The Dutch clock, live.

    solara run app.py

Each step moves time on by one unit. Left: the bidders still in the market, each with
its value (light bar) and the price at which it will stop the clock (dot, coloured by
rule); the black line is the clock, falling. When it reaches the highest dot, that
bidder buys the lot. Right: the price of every lot sold so far, against the exact
expected path of an all-equilibrium and an all-myopic market of the same size.
"""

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
        rng=None,
    ):
        n_lots = max(1, min(n_lots, n_bidders - 1))
        n_myopic = min(n_myopic, n_bidders)
        n_truthful = min(n_truthful, n_bidders - n_myopic)
        super().__init__(
            n_bidders, n_lots, n_myopic, n_truthful, clock_speed=clock_speed, rng=rng
        )


@solara.component
def ClockView(model):
    update_counter.get()
    clock = model.clock
    left = sorted(clock.bids, key=lambda b: b.value)
    fig = Figure(figsize=(6.5, 4))
    ax = fig.subplots()
    x = range(len(left))
    ax.bar(x, [b.value for b in left], color="#dddddd", label="value")
    for i, b in enumerate(left):
        ax.plot(i, clock.bids[b], "o", color=COLORS[b.strategy], ms=8)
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
    ax.legend(fontsize=7, loc="upper left", frameon=False)
    solara.FigureMatplotlib(fig)


@solara.component
def PricePath(model):
    update_counter.get()
    n, k = model.n_bidders, model.n_lots
    lots = range(1, k + 1)
    fig = Figure(figsize=(5, 4))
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
        "max": 0.2,
        "step": 0.01,
        "label": "clock speed (price per step)",
    },
}

page = SolaraViz(
    LiveAuction(),
    components=[ClockView, PricePath],
    model_params=model_params,
    name="Sequential Dutch auctions",
)
