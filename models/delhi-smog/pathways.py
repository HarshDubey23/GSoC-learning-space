"""Should the city pay the building workers from the start, or wait until many are in debt?

This follows the idea of adaptive pathways: watch one number, and change the plan when it gets too
high. Here that is the share of the workers in debt. Takes about a minute.
"""

import copy
from datetime import timedelta
from multiprocessing import Pool

import pandas as pd

from model import END
from study import FUTURES, SPLIT, go_on, guess, until_split

RULE = "above 400, until 300"
TOO_MANY = 0.2  # share of the workers in debt
LATER = SPLIT + timedelta(days=15)


def finish(city, pay):
    """Go on to the end. Returns the share in debt, and the days that were paid because of `pay`."""
    new = [worker for worker in city.agents if pay and not worker.registered]
    for worker in new:
        worker.registered = True
    before = city.ban_days
    city.run_for((END - city.today).days)
    return city.in_debt, len(new) * (city.ban_days - before)


def pathways(number):
    """The same future with four plans. The copies share everything until they split."""
    city = go_on(until_split(number, **guess(number)), RULE, number)
    plans = {"from 12 December": finish(copy.deepcopy(city), pay=True)}
    split = None
    while city.today < END:
        if city.today == LATER:
            plans["from 27 December"] = finish(copy.deepcopy(city), pay=True)
        if split is None and city.in_debt >= TOO_MANY:
            split = city.today
            plans["once 20% are in debt"] = finish(copy.deepcopy(city), pay=True)
        city.run_for(1)
    plans["never"] = finish(city, pay=False)
    plans.setdefault("once 20% are in debt", plans["never"])
    return split, plans


def main():
    with Pool(8) as pool:
        futures = pool.map(pathways, range(FUTURES), chunksize=10)
    for plan in ["never", "from 12 December", "from 27 December", "once 20% are in debt"]:
        runs = pd.DataFrame([plans[plan] for _, plans in futures], columns=["debt", "paid"])
        print(
            f"pay everyone {plan}: {runs['paid'].mean():.0f} extra paid days per 100 workers, "
            f"in debt {runs['debt'].mean():.1%} (95%: {runs['debt'].quantile(0.95):.0%})"
        )
    splits = [split for split, _ in futures if split]
    print(f"{len(splits)} futures split, from {min(splits)} to {max(splits)},", end=" ")
    print(f"{sum(split == SPLIT for split in splits)} of them on the first evening")


if __name__ == "__main__":
    main()
