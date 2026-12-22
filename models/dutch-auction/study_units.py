"""Predict three-unit rose lots, and longer ones, from two-unit lots.

Tables 4 and 5 of the Aalsmeer roses paper (source in FINDINGS.md) say how many units
winners took and how prices moved between sales. Two numbers are set from two-unit
lots alone: the chance of taking another unit, and the number of bidders. Everything
about lots with three or more units is then a prediction.
"""

from math import log
from pathlib import Path

import numpy as np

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
RUNS = 4000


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
    up = [100 * rises(n, r, take_more) for r in range(2, 11)]
    lines += [
        "",
        "## How often the price rises",
        "",
        "After a winner takes one unit, the model raises the next price in "
        f"{min(up):.0f}% of two-unit lots, up to {max(up):.0f}% of ten-unit lots. "
        "Table 2 of the paper has 46% between sales 1 and 2.",
    ]
    Path(__file__).with_name("results").joinpath("units.md").write_text(
        "\n".join(lines) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    main()
