"""Does it help to try both rules on a copy of the city before each choice?

One truck that skips lost trees, in the same 30 cities as study.py. Then the same for 120
trees, when the truck is wrong about the water in each tree. And in cities with 12 trees
and a slow truck, it compares the rules with the best of all routes.
Writes ahead.csv, best_route.csv and ahead.png. Takes about an hour with 4 processes.
"""

from multiprocessing import Pool

import matplotlib.pyplot as plt
import pandas as pd

from model import City, CityScenario, blocks_between

RULES = {
    "nearest": {"first_to_die": False},
    "first": {"first_to_die": True},
    "ahead": {"look_ahead": True},
}
SIZES = [40, 80, 120, 160, 200]
ERRORS = [0.25, 0.5, 1.0]
SMALL = {"trees": 12, "speed": 4.0, "watering_time": 2.0}
CITIES = 30


def saved_by_all_rules(seed, **scenario):
    saved = []
    for rule in RULES.values():
        city = City(
            CityScenario(trucks=1, skip_lost=True, rng=seed, **scenario, **rule)
        )
        city.run_until(city.scenario.hours)
        saved.append(city.saved)
    return saved


def one_city(job):
    trees, error, seed = job
    return [*job, *saved_by_all_rules(seed, trees=trees, error=error)]


def best_route(city):
    """The most trees that one truck can save, found by trying all routes."""
    most = 0

    def drive_on(cell, now, trees, saved):
        nonlocal most
        most = max(most, saved)
        in_time = []
        for tree, dies_at in trees:
            hours = blocks_between(cell, tree.cell) / city.scenario.speed
            done = now + hours + city.scenario.watering_time
            if done < dies_at:
                in_time.append((tree, dies_at, done))
        if saved + len(in_time) <= most:
            return  # not even saving all of these would be better
        for tree, _, done in in_time:
            others = [(t, dies_at) for t, dies_at, _ in in_time if t is not tree]
            drive_on(tree.cell, done, others, saved + 1)

    trees = sorted(((t, t.time_left) for t in city.trees), key=lambda pair: pair[1])
    drive_on(city.trucks[0].cell, 0, trees, 0)
    return most


def small_city(seed):
    best = best_route(City(CityScenario(trucks=1, rng=seed, **SMALL)))
    return [seed, *saved_by_all_rules(seed, **SMALL), best]


def draw(results):
    looks = {
        "nearest": ("#2a78d6", "nearest"),
        "first": ("#eb6834", "first to die"),
        "ahead": ("#0b7a3b", "look ahead"),
    }
    exact = results[results.error == 0]
    sizes = exact.groupby("trees")[list(RULES)].mean()
    errors = results[results.trees == 120].groupby("error")[list(RULES)].mean()
    errors.index = errors.index * 100
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8), layout="constrained")
    for ax, mean in zip(axes, [sizes, errors], strict=True):
        for rule, (color, name) in looks.items():
            ax.plot(mean.index, mean[rule], "o-", color=color, linewidth=2, label=name)
        ax.set_xticks(mean.index)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#e1e0d9", linewidth=0.8)
    axes[0].set(xlabel="Trees in the city", ylabel="Trees saved", ylim=(0, None))
    axes[1].set(xlabel="The truck is wrong about the water by up to (%)")
    axes[1].set_ylim(0, 100)
    axes[0].set_title("It knows the water", loc="left", fontsize=11)
    axes[1].set_title("It has to guess, 120 trees", loc="left", fontsize=11)
    axes[0].legend(frameon=False)
    fig.savefig("ahead.png", dpi=150)


if __name__ == "__main__":
    jobs = [(n, 0.0, seed) for n in SIZES for seed in range(CITIES)]
    jobs += [(120, error, seed) for error in ERRORS for seed in range(CITIES)]
    with Pool(4) as pool:
        rows = pool.map(one_city, jobs, 1)
        small = pool.map(small_city, range(CITIES), 1)
    results = pd.DataFrame(rows, columns=["trees", "error", "city", *RULES])
    results.to_csv("ahead.csv", index=False, lineterminator="\n")
    draw(results)
    small = pd.DataFrame(small, columns=["city", *RULES, "best_route"])
    small.to_csv("best_route.csv", index=False, lineterminator="\n")
