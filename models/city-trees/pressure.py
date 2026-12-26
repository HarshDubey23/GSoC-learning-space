"""Can one number say which rule to use, before the heat wave starts?

A city doesn't know next summer. So this study doesn't vary one thing at a time, but draws
trees, trucks, speed, watering time, radio and wrong information all at once.

What I expect, written down before any of these runs:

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

import numpy as np
import pandas as pd
from mesa.experimental.scenarios import RunConfiguration, rescale_samples, run_scenarios
from scipy.stats import qmc

from model import City, CityScenario

DESIGNS = 512
CITIES = 5
RANGES = {
    "trees": (20, 200),
    "trucks": (1, 6),
    "speed": (5, 40),
    "watering_time": (0.1, 1.5),
    "radio": (0, 38),
    "error": (0, 1),
}


def pressure(design, size=20):
    """Hours of work that come in for each hour that a truck has."""
    middle = (size - 1) / 2
    away = np.abs(np.arange(size) - middle)
    heat = 2 - np.maximum.outer(away, away).mean() / middle
    drive = 2 * (size**2 - 1) / (3 * size)  # mean distance of two random corners
    visit = design.watering_time + drive / design.speed
    return design.trees * heat / 100 * visit / design.trucks


def draw_designs():
    """Draw all inputs at once, spread evenly over their ranges."""
    samples = qmc.Sobol(len(RANGES), rng=1).random(DESIGNS)
    # One more for whole numbers, so that the highest one is as likely as the others
    whole = ["trees", "trucks", "radio"]
    ranges = [(a, b + (name in whole)) for name, (a, b) in RANGES.items()]
    designs = pd.DataFrame(rescale_samples(samples, ranges), columns=list(RANGES))
    return designs.astype(dict.fromkeys(whole, int))


class Saved(RunConfiguration):
    """Run a city until the end of the heat wave, and keep how many trees it saved."""

    def __init__(self):
        super().__init__(City, until=100)

    def extract_output(self, model):
        return {"trees": pd.DataFrame({"saved": [model.saved]})}


if __name__ == "__main__":
    designs = draw_designs()
    both = pd.concat([designs.assign(first_to_die=rule) for rule in (False, True)])
    # The same seed for all, so both rules get the same cities
    scenarios = CityScenario.from_dataframe(
        both.assign(skip_lost=True), rng=1, replications=CITIES
    )
    with ProcessPoolExecutor(4) as pool:
        store = run_scenarios(scenarios, Saved(), executor=pool)
    saved = [store.retrieve_output(run)["trees"].saved[0] for run in store.succeeded()]
    saved = np.array(saved).reshape(2, DESIGNS, CITIES).mean(axis=2)
    results = designs.assign(nearest=saved[0], first_to_die=saved[1])
    results.round(4).to_csv("pressure.csv", index=False, lineterminator="\n")
