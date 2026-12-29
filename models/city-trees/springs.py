"""Does `pressure` still work after a wet or a dry spring?

In pressure.py each tree starts with 0 to 100 units of water. After a dry spring all of them
could have little, and after a wet one a lot. So this study also draws the driest and the
wettest tree of a city. Writes springs.csv and springs.png. Takes about 5 minutes.

What I expected, written down before any of these runs:

`pressure` counts the work that comes in per hour. What matters is if there is an hour before
which more work has to be done than the trucks can do. `busiest` is the largest share of the
time until some hour that is needed for the trees that would die before it. If the water goes
from 0 to 100, that is the same number as `pressure`. After a wet spring from 50 to 100 it is
only 16% lower. But if all trees have 0 to 50, it is twice as high.

1. With `pressure` and its limit from pressure.csv, the choice of the rule loses more trees in
   these cities than the 0.6% it lost before.
2. With `busiest` and the same limit it loses less than half of that.
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from pressure import (
    RANGES,
    best_limit,
    blocks_between_trees,
    draw_designs,
    lost,
    pressure,
    try_both_rules,
)

HOURS = np.arange(1, 101)


def busiest(design):
    """The largest share of the time until some hour that is needed for the trees due before."""
    middle = (design.size - 1) / 2
    away = abs(np.arange(design.size) - middle)
    heat = 2 - np.maximum.outer(away, away).ravel() / middle
    lost_water = heat[:, None] * HOURS
    due = (lost_water - design.driest) / (design.wettest - design.driest)
    visit = blocks_between_trees(design) / design.speed + design.watering_time
    work = design.trees * due.clip(0, 1).mean(axis=0) * visit
    return (work / HOURS).max() / design.trucks


def draw_springs(number, seed):
    designs = draw_designs(RANGES | {"driest": (0, 80), "spread": (0, 1)}, number, seed)
    # At least 10 units between the driest and the wettest tree, and at most 100 in a tree
    room = 90 - designs["driest"]
    designs["wettest"] = designs["driest"] + 10 + designs.pop("spread") * room
    return designs


def limit_from_before():
    """The best limit for `pressure` in the first two groups of pressure.csv."""
    before = pd.read_csv("pressure.csv")
    one, two = (before[before["rng"] == rng] for rng in (1, 2))
    return best_limit(
        one.pressure.to_numpy(), (one.gain.to_numpy() + two.gain.to_numpy()) / 2
    )


def report(results):
    limit, gain = limit_from_before(), results.gain.to_numpy()
    print(f"limit from pressure.csv: {limit:.2f}")
    for name in ("pressure", "busiest"):
        first = results[name].to_numpy() < limit
        right = (first == (gain > 0))[gain != 0].mean()
        own = best_limit(results[name].to_numpy(), gain)
        print(
            f"{name}: loses {lost(gain, first):.2f}%, right in {right:.0%}. Its best limit "
            f"here is {own:.2f} and loses {lost(gain, results[name].to_numpy() < own):.2f}%"
        )
    print(
        f"always first {lost(gain, True):.2f}%, always nearest {lost(gain, False):.2f}%"
    )


def draw(results):
    limit = limit_from_before()
    fig, axes = plt.subplots(1, 2, figsize=(9, 4), sharey=True, layout="constrained")
    names = {
        "pressure": "Work that comes in per hour",
        "busiest": "Work in the busiest time",
    }
    for ax, (name, title) in zip(axes, names.items(), strict=True):
        dry = results.wettest <= 60
        for part, color, label in [
            (results[~dry], "#2a78d6", "other springs"),
            (results[dry], "#eb6834", "no tree has more than 60"),
        ]:
            ax.scatter(part[name], part.gain, s=12, color=color, alpha=0.7, label=label)
        ax.axhline(0, color="#6b6a66", linewidth=0.8)
        ax.axvline(limit, color="#6b6a66", linewidth=0.8, linestyle="--")
        ax.set_title(title, loc="left", fontsize=11)
        ax.set(xscale="log", xlabel="Hours of work for each hour of a truck")
        ax.set_xticks([0.1, 0.3, 1, 3, 10], ["0.1", "0.3", "1", "3", "10"])
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#e1e0d9", linewidth=0.8)
    axes[0].set_ylabel("Extra trees saved by\ngoing to the first to die (%)")
    axes[0].legend(frameon=False, loc="lower left", fontsize=9)
    fig.savefig("springs.png", dpi=150)


if __name__ == "__main__":
    results = try_both_rules(draw_springs(256, seed=21), rng=21, cities=5)
    results["size"] = 20
    results["gain"] = (results.first_to_die - results.nearest) / results.trees * 100
    for number in (pressure, busiest):
        results[number.__name__] = [number(design) for design in results.itertuples()]
    results.round(4).to_csv("springs.csv", index=False, lineterminator="\n")
    report(results)
    draw(results)
