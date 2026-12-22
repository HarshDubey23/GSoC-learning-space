"""Predict three-unit rose lots, and longer ones, from two-unit lots.

Tables 4 and 5 of the Aalsmeer roses paper (source in FINDINGS.md) say how many units
winners took and how prices moved between sales. Two numbers are set from two-unit
lots alone: the chance of taking another unit, and the number of bidders. Everything
about lots with three or more units is then a prediction. A third number from the same
lots, how much their price changes vary, is used only for the directions in Table 2.
"""

from math import log
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import study_roses
from model import SequentialDutchAuction
from strategies import option_share

# Table 4: lots by the units taken at each sale, and the mean price change in percent.
TWO = {(2,): 940, (1, 1): 405}
TWO_CHANGE = -3.57
THREE = {(3,): 463, (1, 2): 267, (2, 1): 241, (1, 1, 1): 128}
THREE_CHANGE = {(1, 2): [-4.38], (2, 1): [-2.52], (1, 1, 1): [-0.73, -2.18]}
# Table 5: change from sale 1 to 2, and from 2 to 3, by units left before the earlier one.
FIRST = {
    3: -2.94,
    4: -2.35,
    5: -2.16,
    6: -2.06,
    7: -1.63,
    8: -0.64,
    9: -1.94,
    10: -1.12,
}
SECOND = {
    2: -2.66,
    3: -3.33,
    4: -2.34,
    5: -3.07,
    6: -1.65,
    7: -1.82,
    8: -2.69,
    9: -2.94,
}
# Table 5: the t-value of the two-unit change. Table 8: sales by units left, 1 to 10.
TWO_T = 7.45
SALES = np.array([2485, 3028, 2281, 1843, 1328, 1148, 740, 549, 477, 213])
RUNS = 4000
REPEATS = 40


def path_probability(path, take_more):
    """Chance that the units of a lot go in these portions."""
    left, p = sum(path), 1.0
    for taken in path:
        p *= take_more ** (taken - 1) * (1 - take_more if taken < left else 1)
        left -= taken
    return p


def change(bidders, left, taken, take_more):
    """Mean log price change, in percent, after a winner takes ``taken`` of ``left``.

    The next price-setter's value is the largest of ``bidders - 1`` uniform draws below
    the last one, and the mean log of that ratio is -1 / (bidders - 1).
    """
    before = option_share(bidders, left, take_more)
    after = option_share(bidders - 1, left - taken, take_more)
    return 100 * (log(after / before) - 1 / (bidders - 1))


def mean_change(bidders, left, take_more):
    """``change`` averaged over how many units the winner took, given some are left."""
    taken = range(1, left)
    return float(
        np.average(
            [change(bidders, left, q, take_more) for q in taken],
            weights=[take_more ** (q - 1) for q in taken],
        )
    )


def rises(bidders, left, take_more):
    """Chance that the price goes up after a winner takes one of ``left`` units."""
    before = option_share(bidders, left, take_more)
    after = option_share(bidders - 1, left - 1, take_more)
    return max(0.0, 1 - (before / after) ** (bidders - 1))


def fit():
    take_more = TWO[(2,)] / sum(TWO.values())
    bidders = min(
        range(4, 101), key=lambda n: abs(change(n, 2, 1, take_more) - TWO_CHANGE)
    )
    return take_more, bidders


def field_spread():
    """Standard deviation of the two-unit change in percent, from its t-value."""
    return -TWO_CHANGE / TWO_T * TWO[(1, 1)] ** 0.5


def missing_noise(bidders):
    """Noise per sale, in log price, that gives two-unit changes the field's spread.

    Without it the change is a constant plus log(U) / (bidders - 1), which has a
    standard deviation of 1 / (bidders - 1). A change contains the noise of two sales.
    """
    return (((field_spread() / 100) ** 2 - (bidders - 1) ** -2) / 2) ** 0.5


def lot_sizes(take_more):
    """How many lots of 1 to 10 units give the sales in Table 8.

    A sale with ``left`` units is either the first of a lot or follows a larger one.
    """
    lots = SALES.astype(float)
    for left in range(1, 10):
        for before in range(left + 1, 11):
            taken = before - left
            lots[left - 1] -= (
                SALES[before - 1] * take_more ** (taken - 1) * (1 - take_more)
            )
    return lots


def batch(bidders, sizes, take_more, noise=0.0, seed=study_roses.SEED):
    """Prices of many lots at once, one row per lot, nan once a lot is sold.

    ``noise`` moves each recorded price by its own random amount. Bids ignore it.
    """
    rng = np.random.default_rng(seed)
    left = np.array(sizes)
    prices = np.full((len(left), left.max()), np.nan)
    highest = rng.random(len(left)) ** (1 / bidders)
    for j in range(left.max()):
        m = bidders - j
        share = [0] + [option_share(m, r, take_more) for r in range(1, left.max() + 1)]
        shift = np.exp(noise * rng.standard_normal(len(left)))
        prices[:, j] = np.where(
            left > 0, highest * np.take(share, left) * shift, np.nan
        )
        left = np.maximum(left - rng.geometric(1 - take_more, len(left)), 0)
        if not left.any():
            break
        highest = highest * rng.random(len(left)) ** (1 / (m - 1))
    return prices


def directions(prices):
    """Shares of falls, ties and rises for sales 1 to 7, as in Table 2."""
    pairs = [prices[:, j : j + 2] for j in range(len(study_roses.COUNTS))]
    pairs = [p[~np.isnan(p[:, 1])] for p in pairs]
    tick, rounded = study_roses.fit(pairs)
    return tick, np.array([study_roses.shares(p, 0) for p in pairs]), rounded


def figure(bidders, take_more, results):
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.2))
    ink, blue, orange = "#191919", "#257de0", "#f47230"
    left = list(FIRST)
    a.plot(left, list(FIRST.values()), "o", color=ink, ms=7, label="rose auctions")
    a.plot(
        left,
        [mean_change(bidders, r, take_more) for r in left],
        color=blue,
        lw=2,
        label="model, set on two-unit lots only",
    )
    a.axhline(0, color="#9c9c9c", lw=0.8)
    a.set(
        xlabel="units left before the first sale",
        ylabel="mean price change, sale 1 to 2 (%)",
        title="The model predicts the average change",
        ylim=(-4, 0.4),
    )
    pairs = [f"{j}→{j + 1}" for j in range(1, 7)]
    up = study_roses.FIELD[:, 2]
    error = 196 * np.sqrt(up * (1 - up) / study_roses.COUNTS)
    b.errorbar(
        pairs, 100 * up, error, fmt="o", color=ink, ms=7, lw=1, label="rose auctions"
    )
    for name, color, style in (("Model", blue, "-"), ("With noise", orange, "--")):
        b.plot(
            pairs,
            100 * results[name][2][:, 2],
            style,
            color=color,
            lw=2,
            label="model" if name == "Model" else "model, each sale with its own noise",
        )
    b.set(
        xlabel="sales compared",
        ylabel="price rises (% of sales)",
        title="Rises need noise, and the first ones need more",
        ylim=(0, 55),
    )
    for ax in (a, b):
        ax.legend(fontsize=8, frameon=False)
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(Path(__file__).with_name("figures") / "8_units.png", dpi=130)


def simulate(bidders, units, take_more, runs=RUNS):
    """Portions and log price changes in percent, from the Mesa model."""
    lots = []
    for seed in range(runs):
        model = SequentialDutchAuction(bidders, units, take_more=take_more, rng=seed)
        model.run_to_end()
        prices = np.array([s.price for s in model.sales])
        lots.append(
            (tuple(s.units for s in model.sales), 100 * np.diff(np.log(prices)))
        )
    return lots


def main():
    take_more, n = fit()
    lots = simulate(n, 3, take_more)
    total = sum(THREE.values())
    lines = [
        "# Taking several units at one price",
        "",
        f"Two-unit lots give a {take_more:.3f} chance of taking another unit and {n} bidders.",
        f"The Mesa columns are {RUNS} simulated lots of three units.",
        "",
        "## How three units were split",
        "",
        "| Units per sale | Field lots | Field % | Predicted % | Mesa % |",
        "|---|---:|---:|---:|---:|",
    ]
    for path, count in THREE.items():
        share = np.mean([p == path for p, _ in lots])
        lines.append(
            f"| {' + '.join(map(str, path))} | {count} | {100 * count / total:.1f} | "
            f"{100 * path_probability(path, take_more):.1f} | {100 * share:.1f} |"
        )
    lines += [
        "",
        "## Price change between sales, three-unit lots (%)",
        "",
        "| Units per sale | Change | Field | Predicted | Mesa (± 2 s.e.) |",
        "|---|---|---:|---:|---:|",
    ]
    for path, field in THREE_CHANGE.items():
        left, runs = 3, np.array([d for p, d in lots if p == path])
        for j, observed in enumerate(field):
            predicted = change(n - j, left, path[j], take_more)
            se = runs[:, j].std(ddof=1) / np.sqrt(len(runs))
            lines.append(
                f"| {' + '.join(map(str, path))} | {j + 1}→{j + 2} | {observed:.2f} | "
                f"{predicted:.2f} | {runs[:, j].mean():.2f} ± {2 * se:.2f} |"
            )
            left -= path[j]
    lines += [
        "",
        "## Price change by units left before the earlier sale (%)",
        "",
        "| Units left | Field 1→2 | Predicted 1→2 | Field 2→3 | Predicted 2→3 |",
        "|---:|---:|---:|---:|---:|",
        f"| 2 (used to set the bidders) | {TWO_CHANGE:.2f} | {change(n, 2, 1, take_more):.2f}"
        f" | {SECOND[2]:.2f} | {mean_change(n - 1, 2, take_more):.2f} |",
    ]
    for left, observed in FIRST.items():
        second = f"{SECOND[left]:.2f}" if left in SECOND else ""
        predicted = f"{mean_change(n - 1, left, take_more):.2f}" if second else ""
        lines.append(
            f"| {left} | {observed:.2f} | {mean_change(n, left, take_more):.2f} | "
            f"{second} | {predicted} |"
        )
    for name, field, bidders in (("1→2", FIRST, n), ("2→3", SECOND, n - 1)):
        miss = [abs(mean_change(bidders, r, take_more) - f) for r, f in field.items()]
        same = [abs(TWO_CHANGE - f) for f in field.values()]
        lines += [
            "",
            f"Mean miss {name}, without the fitted change: {np.mean(miss):.2f} points. "
            f"Repeating the two-unit change for every length misses by {np.mean(same):.2f}.",
        ]
    lots = lot_sizes(take_more)
    sizes = np.repeat(np.arange(1, 11), np.rint(REPEATS * lots).astype(int))
    noise = missing_noise(n)
    prices = {
        "Model": batch(n, sizes, take_more),
        "With noise": batch(n, sizes, take_more, noise),
    }
    # No auction at all: the same spread around a price that never moves.
    prices["Noise only"] = np.where(
        np.isnan(prices["Model"]),
        np.nan,
        np.exp(
            field_spread()
            / 100
            / 2**0.5
            * np.random.default_rng(study_roses.SEED).standard_normal(
                prices["Model"].shape
            )
        ),
    )
    results = {name: directions(p) for name, p in prices.items()}
    figure(n, take_more, results)
    up = [100 * rises(n, r, take_more) for r in range(2, 11)]
    lines += [
        "",
        "## Falls, ties and rises in all lots",
        "",
        f"Table 8 and the chance above give {lots.sum():.0f} lots of 1 to 10 units. "
        "The paper has 7,034.",
        f"The t-value of the two-unit change puts its spread at {field_spread():.2f}%. "
        f"The model has {100 / (n - 1):.2f}%. Noise of {100 * noise:.2f}% per sale "
        "fills the gap.",
        "Shares are falls / ties / rises in percent, after rounding prices to a tick that "
        "gives the ties between sales 1 and 2. Table 2 is used for nothing else.",
        "",
        "| Sales | Field | " + " | ".join(results) + " |",
        "|---|---:" + "|---:" * len(results) + "|",
    ]
    for j, field in enumerate(study_roses.FIELD):
        cells = [study_roses.triplet(rounded[j]) for _, _, rounded in results.values()]
        lines.append(
            f"| {j + 1}→{j + 2} | {study_roses.triplet(field)} | {' | '.join(cells)} |"
        )
    for label, value in (
        ("Tick", lambda r: f"{r[0]:.3f}"),
        ("Rises 1→2 before rounding", lambda r: f"{100 * r[1][0, 2]:.1f}"),
        ("Distance after sale 2", lambda r: f"{study_roses.distance(r[2]):.2f}"),
    ):
        cells = " | ".join(value(r) for r in results.values())
        lines.append(f"| {label} | | {cells} |")
    lines += [
        "",
        "Distance is the weighted total variation of [the first comparison](roses.md).",
        "",
        f"After a winner takes exactly one unit the model raises the next price in "
        f"{min(up):.0f}% to {max(up):.0f}% of lots. With 100 bidders in place of {n} "
        f"it is {100 * rises(100, 2, take_more):.0f}% to "
        f"{100 * rises(100, 10, take_more):.0f}%.",
    ]
    Path(__file__).with_name("results").joinpath("units.md").write_text(
        "\n".join(lines) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    main()
