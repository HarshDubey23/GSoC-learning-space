"""What changes if a truck has to go back to the depot to fill its tank?

Writes tank.csv, tank_designs.csv and tank.png. Takes about 5 minutes with 4 processes.

What I expected, written down before the runs with drawn cities:

1. A small tank costs trees with both rules, but doesn't change which rule is better. A first try
   with 12 cities already looked like that.
2. `pressure` goes wrong if it doesn't count the refills. With a small tank it says that there
   is time for every tree, while the truck is on its way to the depot.
3. If it does count them, the limit that was found without a tank still works.

Only the first one was right.
"""

from multiprocessing import Pool

import matplotlib.pyplot as plt
import pandas as pd

from model import City, CityScenario
from pressure import (
    RANGES,
    best_limit,
    blocks_between_trees,
    draw_designs,
    lost,
    pressure,
    try_both_rules,
    visits_per_hour,
)

TANKS = [1, 2, 3, 5, 10, 20, None]
CITIES = 30


def one_city(job):
    trees, trucks, tank, first_to_die, seed = job
    city = City(
        CityScenario(
            trees=trees,
            trucks=trucks,
            tank=tank,
            first_to_die=first_to_die,
            skip_lost=True,
            rng=seed,
        )
    )
    city.run_until(city.scenario.hours)
    return trees, trucks, tank or "no limit", first_to_die, seed, city.saved


def hours_of_refilling(design):
    """Hours of refilling that come in for each hour that a truck has.

    After `tank` trees, a truck drives to the depot in the corner and from there to the next
    tree, instead of straight to it.
    """
    detour = 2 * (design.size - 1) - blocks_between_trees(design)
    hours = design.refill_time + detour / design.speed
    return visits_per_hour(design) / design.tank * hours


def report(designs):
    """Which number chooses the better rule, with the limit from cities without a tank?"""
    before = pd.read_csv("pressure.csv").query("rng < 3")  # the cities of 20 x 20
    before = before.groupby("pressure").gain.mean()
    limit = best_limit(before.index.to_numpy(), before.to_numpy())
    print(f"limit {limit:.2f}, trees lost in % for all tanks, and for a tank of 1 or 2")
    small = designs.tank <= 2
    for name in ["pressure", "with_refills"]:
        first = designs[name] < limit
        all_, few = (lost(designs.gain[p], first[p]) for p in (small | True, small))
        print(f"{name:16}{all_:6.2f}{few:6.2f}")
    for name, first in {"always first": True, "always nearest": False}.items():
        few = lost(designs.gain[small], first)
        print(f"{name:16}{lost(designs.gain, first):6.2f}{few:6.2f}")


def draw(results):
    share = results.saved / results.trees * 100
    mean = share.groupby(
        [results[c] for c in ("trees", "trucks", "first", "tank")]
    ).mean()
    fig, axes = plt.subplots(1, 2, figsize=(9, 4), sharey=True, layout="constrained")
    for ax, trees in zip(axes, (40, 120), strict=True):
        for first, color, name in [
            (False, "#2a78d6", "nearest"),
            (True, "#eb6834", "first to die, skip lost"),
        ]:
            for trucks, line in [(1, "-"), (2, "--")]:
                y = [mean[trees, trucks, first, tank or "no limit"] for tank in TANKS]
                label = f"{name}, {trucks} truck{'s' * (trucks > 1)}"
                ax.plot(y, line, color=color, linewidth=2, label=label)
        ax.set_title(f"{trees} trees", loc="left", fontsize=11)
        ax.set_xticks(range(len(TANKS)), [str(tank or "no limit") for tank in TANKS])
        ax.set(xlabel="Trees that a full tank can water", ylim=(0, 100))
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#e1e0d9", linewidth=0.8)
    axes[0].set_ylabel("Trees saved (%)")
    axes[0].legend(frameon=False, loc="lower right", fontsize=9)
    fig.savefig("tank.png", dpi=150)


if __name__ == "__main__":
    jobs = [
        (trees, trucks, tank, first, seed)
        for trees in (40, 120)
        for trucks in (1, 2)
        for tank in TANKS
        for first in (False, True)
        for seed in range(CITIES)
    ]
    with Pool(4) as pool:
        rows = pool.map(one_city, jobs, 20)
    results = pd.DataFrame(
        rows, columns=["trees", "trucks", "tank", "first", "city", "saved"]
    )
    results.to_csv("tank.csv", index=False, lineterminator="\n")
    draw(results)

    ranges = RANGES | {"tank": (1, 10), "refill_time": (0.1, 1)}
    designs = try_both_rules(draw_designs(ranges, 512, seed=21), rng=31, cities=4)
    designs["size"] = 20
    designs["gain"] = (designs.first_to_die - designs.nearest) / designs.trees * 100
    designs["pressure"] = [pressure(d) for d in designs.itertuples()]
    refilling = [hours_of_refilling(d) for d in designs.itertuples()]
    designs["with_refills"] = designs.pressure + refilling
    designs.round(4).to_csv("tank_designs.csv", index=False, lineterminator="\n")
    report(designs)
