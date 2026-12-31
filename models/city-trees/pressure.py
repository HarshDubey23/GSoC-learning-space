"""Can one number say which rule to use, before the heat wave starts?

A city doesn't know next summer. So this study doesn't vary one thing at a time, but draws
trees, trucks, speed, watering time, radio and wrong information all at once.

Writes pressure.csv and pressure.png. Takes about 20 minutes with 4 processes.

What I expected, written down before any of these runs:

The trees of a city ask for a number of hours of work, and the trucks have a number of hours.
`pressure` is the first divided by the second. It only uses what is known in advance:

- A tree starts with 0 to 100 units of water and loses `heat` units per hour. So in every
  hour, a share of `heat / 100` of the trees reaches its last hour.
- A visit to the tree that dies first takes the watering time, and a drive between two
  random places in the city.

1. Below 1 there is time for every tree if the most urgent one goes first. So there, going to
   the tree that dies first is on average at least as good as going to the nearest one.
2. Far above 1 (from 2), the nearest tree is better on average.
3. The best limit for `pressure` is found in one half of the drawn cities. In the other half,
   choosing the rule with it loses fewer trees than always using one rule.
4. It goes wrong most often where the radio is short or the information is wrong. Both hurt
   the tree that dies first more, and `pressure` doesn't know about them.

Added after these runs, but before any run in a city of another size:

5. The limit from cities of 20 x 20 blocks also works in cities of 12 x 12 to 32 x 32, because
   the size is a part of `pressure`. The number of trees per truck doesn't have that.
"""

from concurrent.futures import ProcessPoolExecutor

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyarrow as pa
from mesa.experimental.scenarios import RunConfiguration, rescale_samples, run_scenarios
from scipy.stats import qmc

from model import City, CityScenario

RANGES = {
    "trees": (20, 200),
    "trucks": (1, 6),
    "speed": (5, 40),
    "watering_time": (0.1, 1.5),
    "radio": (0, 38),
    "error": (0, 1),
}
OTHER_SIZES = RANGES | {"trees": (20, 140), "size": (12, 32)}
WHOLE = ["trees", "trucks", "radio", "size", "tank"]


def visits_per_hour(design):
    """Trees that reach their last hour, for each hour that a truck has."""
    middle = (design.size - 1) / 2
    away = abs(np.arange(design.size) - middle)
    heat = 2 - np.maximum.outer(away, away).mean() / middle
    return design.trees * heat / 100 / design.trucks


def blocks_between_trees(design):
    """The mean distance between two random corners."""
    return 2 * (design.size**2 - 1) / (3 * design.size)


def hours_of_work(design):
    """Hours of driving and of watering that come in for each hour that a truck has."""
    visits = visits_per_hour(design)
    driving = blocks_between_trees(design) / design.speed
    return visits * driving, visits * design.watering_time


def pressure(design):
    return sum(hours_of_work(design))


def draw_designs(ranges, number, seed):
    """Draw all inputs at once, spread evenly over their ranges."""
    samples = qmc.Sobol(len(ranges), rng=seed).random(number)
    # One more for whole numbers, so that the highest one is as likely as the others
    bounds = [(low, high + (name in WHOLE)) for name, (low, high) in ranges.items()]
    designs = pd.DataFrame(rescale_samples(samples, bounds), columns=list(ranges))
    return designs.astype({name: int for name in WHOLE if name in ranges})


class Saved(RunConfiguration):
    """Run a city until the end of the heat wave, and keep how many trees it saved."""

    def __init__(self):
        super().__init__(City, until=100)

    def extract_output(self, model):
        return {"trees": pa.table({"saved": [model.saved]})}


def try_both_rules(designs, rng, cities):
    both = pd.concat([designs.assign(first_to_die=rule) for rule in (False, True)])
    # The same seed for all, so both rules get the same cities
    scenarios = CityScenario.from_dataframe(
        both.assign(skip_lost=True), rng=rng, replications=cities
    )
    with ProcessPoolExecutor(4) as pool:
        store = run_scenarios(scenarios, Saved(), executor=pool)
    saved = [store.retrieve_output(run)["trees"].saved[0] for run in store.succeeded()]
    nearest, first = np.reshape(saved, (2, len(designs), cities)).mean(axis=2)
    return designs.assign(rng=rng, nearest=nearest, first_to_die=first)


def lost(gain, first):
    """Trees lost by a choice. `first` is True where it is the tree that dies first."""
    return np.where(first, -gain, gain).clip(0).mean()


def best_limit(number, gain):
    return min(np.sort(number), key=lambda limit: lost(gain, number < limit))


def report(results):
    """Print the numbers in the README. All losses are in % of the trees."""
    one, two, sizes = (group for _, group in results.groupby("rng"))
    gain = (one.gain.to_numpy() + two.gain.to_numpy()) / 2
    for name, part in {
        "below 1": one.pressure < 1,
        "above 2": one.pressure > 2,
    }.items():
        part = part.to_numpy()
        print(f"{name}: first to die saves {gain[part].mean():+.1f}, better in "
              f"{(gain[part] > 0).mean():.0%} of {part.sum()} designs")  # fmt: skip

    generator, losses = np.random.default_rng(0), []
    for _ in range(200):
        half = generator.permutation(len(one)) < len(one) // 2
        limit = best_limit(one.pressure[half].to_numpy(), one.gain[half].to_numpy())
        test = two[~half]
        choices = test.pressure < limit, test.gain < np.inf, test.gain == np.inf
        losses.append([limit, *(lost(test.gain, choice) for choice in choices)])
    print("half of the designs: limit, lost with it, always first, always nearest")
    print(np.mean(losses, axis=0).round(2))

    print("other sizes: limit from 20 x 20, lost with it, right in")
    for name in ["pressure", "driving", "trees_per_truck"]:
        limit = best_limit(one[name].to_numpy(), gain)
        first = sizes[name] < limit
        right = (first == (sizes.gain > 0))[sizes.gain != 0].mean()
        print(f"{name:16}{limit:6.2f}{lost(sizes.gain, first):6.2f}{right:6.0%}")
    print(f"always first    {lost(sizes.gain, True):12.2f}")
    print(f"always nearest  {lost(sizes.gain, False):12.2f}")

    limit = best_limit(one.pressure.to_numpy(), gain)
    alone = ((one.radio <= 4) & (one.trucks > 1)).to_numpy()
    for error, wrong in {
        "up to 50%": one.error <= 0.5,
        "above": one.error > 0.5,
    }.items():
        for radio, part in {"short radio": alone, "other": ~alone}.items():
            part = part & wrong.to_numpy()
            loss = lost(gain[part], one.pressure[part] < limit)
            print(f"error {error}, {radio}: {loss:.1f} lost, {part.sum()} designs")


def draw(results):
    one, two, sizes = (group for _, group in results.groupby("rng"))
    one = one.assign(gain=(one.gain.to_numpy() + two.gain.to_numpy()) / 2)
    limit = best_limit(one.pressure.to_numpy(), one.gain.to_numpy())
    fig, axes = plt.subplots(1, 2, figsize=(9, 4), sharey=True, layout="constrained")
    titles = "Cities of 20 x 20 blocks", "Cities of 12 x 12 to 32 x 32 blocks"
    for ax, title, group in zip(axes, titles, (one, sizes), strict=True):
        short = (group.radio <= 4) & (group.trucks > 1)
        for part, color, name in [
            (group[~short], "#2a78d6", "other cities"),
            (group[short], "#eb6834", "radio of 4 blocks or less"),
        ]:
            ax.scatter(
                part.pressure, part.gain, s=12, color=color, alpha=0.7, label=name
            )
        ax.axhline(0, color="#6b6a66", linewidth=0.8)
        ax.axvline(limit, color="#6b6a66", linewidth=0.8, linestyle="--")
        ax.set_title(title, loc="left", fontsize=11)
        ax.set(xscale="log", xlabel="Pressure: hours of work for each hour of a truck")
        ax.set_xticks([0.1, 0.3, 1, 3], ["0.1", "0.3", "1", "3"])
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#e1e0d9", linewidth=0.8)
    axes[0].set_ylabel("Extra trees saved by\ngoing to the first to die (%)")
    axes[0].legend(frameon=False, loc="lower left", fontsize=9)
    fig.savefig("pressure.png", dpi=150)


if __name__ == "__main__":
    designs = draw_designs(RANGES, 512, seed=1)
    results = [
        try_both_rules(designs, rng=1, cities=5),
        try_both_rules(designs, rng=2, cities=5),
        try_both_rules(draw_designs(OTHER_SIZES, 256, seed=7), rng=11, cities=4),
    ]
    results = pd.concat(results).fillna({"size": 20}).astype({"size": int})
    results["gain"] = (results.first_to_die - results.nearest) / results.trees * 100
    work = np.array([hours_of_work(design) for design in results.itertuples()])
    results["driving"], results["pressure"] = work[:, 0], work.sum(axis=1)
    results["trees_per_truck"] = results.trees / results.trucks
    results.round(4).to_csv("pressure.csv", index=False, lineterminator="\n")
    report(results)
    draw(results)
