"""How far must the trucks be able to talk? The same 30 cities with 200 trees each.

Writes radio.csv and radio.png. Takes about five minutes with 4 processes.
"""

from itertools import product
from multiprocessing import Pool

import matplotlib.pyplot as plt
import pandas as pd

from model import City, CityScenario

RANGES = [-1, 0, 1, 2, 4, 8, 16, 38]
CITIES = 30
STARTS = {True: "All trucks start at one depot", False: "Each truck starts elsewhere"}


def saved(job):
    trucks, radio, one_depot, first_to_die, seed = job
    city = City(
        CityScenario(
            trees=200,
            trucks=trucks,
            radio=radio,
            one_depot=one_depot,
            first_to_die=first_to_die,
            skip_lost=True,
            rng=seed,
        )
    )
    city.run_until(city.scenario.hours)
    return *job, city.saved


def draw(results):
    share = results[results.trucks == 4].groupby(["one_depot", "first_to_die", "radio"])
    share = share.saved.mean() / 200 * 100
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8), sharey=True, layout="constrained")
    for ax, (one_depot, title) in zip(axes, STARTS.items(), strict=True):
        for first_to_die, color, name in [
            (False, "#2a78d6", "nearest"),
            (True, "#eb6834", "first to die"),
        ]:
            line = share[one_depot, first_to_die]
            ax.plot(range(len(RANGES)), line, "o-", color=color, linewidth=2)
            ax.annotate(
                name,
                (len(RANGES) - 1, line.iloc[-1]),
                xytext=(0, 7),
                textcoords="offset points",
                ha="right",
            )
        ax.set_title(title, loc="left", fontsize=11)
        ax.set_xticks(range(len(RANGES)), ["no\nradio", *RANGES[1:-1], "whole\ncity"])
        ax.set(xlabel="Trucks can talk within this many blocks", ylim=(0, 105))
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#e1e0d9", linewidth=0.8)
    axes[0].set_ylabel("Trees saved by 4 trucks (%)")
    fig.savefig("radio.png", dpi=150)


if __name__ == "__main__":
    both = [True, False]
    jobs = list(product([4], RANGES, both, both, range(CITIES)))
    jobs += product([1, 2, 3, 5], [-1, 38], both, both, range(CITIES))
    with Pool(4) as pool:
        rows = pool.map(saved, jobs, 8)
    names = ["trucks", "radio", "one_depot", "first_to_die", "city", "saved"]
    results = pd.DataFrame(rows, columns=names)
    results.to_csv("radio.csv", index=False, lineterminator="\n")
    draw(results)
