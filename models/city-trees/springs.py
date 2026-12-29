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

The first one was right and the second one was wrong. In the first 256 cities, going to the
tree that dies first hardly ever helped if no tree was nearly dry at the start. So I added this
one, before I drew 256 other cities to test it:

3. Going to the tree that dies first only if `pressure` is below its limit and the driest tree
   has less than 20 units loses fewer trees than always going to the nearest one.

That was wrong too. It lost 1.1% in the new cities, and always the nearest 0.9%.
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
DRY = 20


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
    limit = limit_from_before()
    for rng, group in results.groupby("rng"):
        gain = group.gain.to_numpy()
        first = {
            "pressure": group.pressure < limit,
            "busiest": group.busiest < limit,
            "pressure and a dry tree": (group.pressure < limit) & (group.driest < DRY),
            "always first": True,
            "always nearest": False,
        }
        print(f"cities {rng}, first to die is better in {(gain > 0).mean():.0%}:")
        for name, choice in first.items():
            print(f"  {name} loses {lost(gain, choice):.2f}%")
        for name, part in (
            ("under", group.driest < DRY),
            ("over", group.driest >= DRY),
        ):
            gain = group.gain[part].to_numpy()
            print(
                f"  driest tree {name} {DRY}: first is better in {(gain > 0).mean():.0%} "
                f"of {len(gain)}, always nearest loses {lost(gain, False):.2f}%"
            )


def draw(results):
    fig, ax = plt.subplots(figsize=(7, 4), layout="constrained")
    ax.scatter(results.driest, results.gain, s=12, color="#2a78d6", alpha=0.7)
    ax.axhline(0, color="#6b6a66", linewidth=0.8)
    ax.axvline(DRY, color="#6b6a66", linewidth=0.8, linestyle="--")
    ax.set_xlabel("Water of the driest tree at the start (a full tree has 100)")
    ax.set_ylabel("Extra trees saved by\ngoing to the first to die (%)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e1e0d9", linewidth=0.8)
    fig.savefig("springs.png", dpi=150)


def main():
    results = [
        try_both_rules(draw_springs(256, seed=rng), rng=rng, cities=5)
        for rng in (21, 22)
    ]
    results = pd.concat(results).assign(size=20)
    results["gain"] = (results.first_to_die - results.nearest) / results.trees * 100
    for number in (pressure, busiest):
        results[number.__name__] = [number(design) for design in results.itertuples()]
    results.round(4).to_csv("springs.csv", index=False, lineterminator="\n")
    report(results)
    draw(results)


if __name__ == "__main__":
    main()
