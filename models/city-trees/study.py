"""Compare the three rules in the same 30 cities, for one truck and 20 to 200 trees.

Writes results.csv and rules.png. Takes about a minute with 4 processes.
"""

from multiprocessing import Pool

import matplotlib.pyplot as plt
import pandas as pd

from model import City, CityScenario

RULES = {
    "nearest": (False, False),
    "first to die": (True, False),
    "first to die, skip lost": (True, True),
}
CITIES = 30


def one_city(job):
    trees, seed = job
    rows = []
    for rule, (first_to_die, skip_lost) in RULES.items():
        city = City(
            CityScenario(
                trees=trees,
                trucks=1,
                first_to_die=first_to_die,
                skip_lost=skip_lost,
                rng=seed,
            )
        )
        city.run_until(city.scenario.hours)
        rows.append((trees, seed, rule, city.saved, city.trucks[0].too_late))
    return rows


def draw(results):
    share = results.saved / results.trees
    mean = share.groupby([results.trees, results.rule]).mean().unstack() * 100
    fig, ax = plt.subplots(figsize=(7, 4), layout="constrained")
    looks = {
        "nearest": ("#2a78d6", "-"),
        "first to die": ("#eb6834", "-"),
        "first to die, skip lost": ("#eb6834", "--"),
    }
    for rule, (color, line) in looks.items():
        ax.plot(mean.index, mean[rule], color=color, linestyle=line, linewidth=2)
        ax.annotate(
            rule,
            (mean.index[-1], mean[rule].iloc[-1]),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
        )
    ax.set(xlabel="Trees in the city", ylabel="Trees saved (%)", ylim=(0, 100))
    ax.set_xlim(20, 200)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e1e0d9", linewidth=0.8)
    fig.savefig("rules.png", dpi=150)


if __name__ == "__main__":
    jobs = [(n, seed) for n in range(20, 201, 20) for seed in range(CITIES)]
    with Pool(4) as pool:
        rows = [row for rows in pool.imap(one_city, jobs, 20) for row in rows]
    results = pd.DataFrame(rows, columns=["trees", "city", "rule", "saved", "too_late"])
    results.to_csv("results.csv", index=False, lineterminator="\n")
    draw(results)
