"""Stop the winter of 2025-26 on 12 December, and try six rules from there on.

Writes results.csv and paths.png. Takes about a minute with 8 processes.
"""

import copy
import random
from datetime import date, timedelta
from multiprocessing import Pool

import matplotlib.pyplot as plt
import pandas as pd

from model import DAYS, END, REAL_BANS, START, Delhi, SmogScenario, weather_of

SPLIT = date(2025, 12, 12)
NEVER = 999
RULES = {  # a ban starts above the first AQI and ends at the second one or lower
    "no ban": (NEVER, NEVER),
    "above 400, until 400": (400, 400),
    "above 400, until 350": (400, 350),
    "above 400, until 300": (400, 300),
    "above 350, until 300": (350, 300),
    "above 400, until 300, all paid": (400, 300),
}
FUTURES = 100
# The first four differ in what nobody knows well: how much a ban helps against the smog
CASES = {
    "effect 0%": {"effect": 0.0},
    "effect 5%": {"effect": 0.05},
    "effect 10%": {},
    "effect 20%": {"effect": 0.2},
    "half of the work goes on": {"open_sites": 0.5},
    "three times the savings": {"savings": 3.0},
    "wage 1.5": {"wage": 1.5},
}


def until_split(rng, **settings):
    """The city on the evening of 12 December, after the real smog and the real ban."""
    city = Delhi(SmogScenario(rng=rng, **settings))
    city.follow_until = SPLIT
    city.run_for((SPLIT - START).days)
    return city


def go_on(city, rule, number):
    """Go on from a copy. The same number gives the same weather and luck for every rule."""
    new = copy.deepcopy(city)
    new.random.seed(number)
    luck = random.Random(number)
    new.future = weather_of(luck.choice([2021, 2022, 2024]), luck, luck.randint(-7, 7))
    new.start_above, new.stop_at = RULES[rule]
    if rule.endswith("all paid"):
        for worker in new.agents:
            worker.registered = True
    debts = []
    while new.today < END:
        new.run_for(1)
        debts.append(new.in_debt)
    return new, debts


def try_rules(job):
    case, first = job
    city = until_split(first, **CASES[case])
    rows = []
    for number in range(first, first + 10):
        for rule in RULES:
            new, debts = go_on(city, rule, number)
            rows.append(
                {
                    "case": case,
                    "rule": rule,
                    "future": number,
                    "days closed": new.ban_days - city.ban_days,
                    "severe days": new.severe_days - city.severe_days,
                    "in debt": debts[-1],
                    "path": debts,
                }
            )
    return rows


def plot(paths):
    colors = {
        "above 350, until 300": "#f47230",
        "above 400, until 300": "#257de0",
        "above 400, until 300, all paid": "#00b894",
        "no ban": "#666666",
    }
    figure, (smog, debt) = plt.subplots(2, 1, figsize=(8, 6), sharex=True, layout="constrained")
    days = [START + timedelta(days=n) for n in range((END - START).days + 1)]
    smog.plot(days, [DAYS.get(day) for day in days], color="#191919", lw=1.8)
    smog.axhline(400, color="#dc3c3d", lw=1)
    smog.text(START, 406, "Severe", color="#666666", fontsize=9)
    for first, last in REAL_BANS:
        smog.axvspan(first, last, color="#efefef", lw=0)
    smog.text(date(2025, 11, 12), 180, "sites\nclosed", color="#666666", fontsize=9)
    smog.set_title(
        "What happened: the AQI of Delhi, and when building sites were closed", loc="left"
    )
    smog.set_ylabel("AQI")

    city = until_split(0)
    before = Delhi(SmogScenario(rng=0))
    history = [before.in_debt]
    while before.today < SPLIT:
        before.run_for(1)
        history.append(before.in_debt)
    assert history[-1] == city.in_debt
    debt.plot(days[: len(history)], [100 * share for share in history], color="#191919", lw=2)
    later = days[len(history) :]
    for rule, color in colors.items():
        mean = pd.DataFrame(paths[rule].tolist()).mean() * 100
        debt.plot(later, mean, color=color, lw=2)
        debt.annotate(
            rule, (later[-1], mean.iloc[-1]), (6, 0), textcoords="offset points", va="center"
        )
    debt.axvline(SPLIT, color="#9c9c9c", lw=1)
    debt.text(SPLIT, 90, " split here", color="#666666", fontsize=9)
    debt.set(ylim=(0, 100), ylabel="Workers in debt (%)")
    debt.set_title(
        "What could have happened: the mean of 100 futures for each rule", loc="left"
    )
    for ax in (smog, debt):
        ax.spines[["top", "right"]].set_visible(False)
    debt.xaxis.set_major_formatter(plt.matplotlib.dates.DateFormatter("%d %b"))
    figure.savefig("paths.png", dpi=130)


def main():
    jobs = [
        (case, first)
        for case in CASES
        for first in range(0, FUTURES if case.startswith("effect") else 40, 10)
    ]
    with Pool(8) as pool:
        runs = pd.DataFrame([row for rows in pool.imap(try_rules, jobs) for row in rows])
    plot(
        {
            rule: part["path"]
            for rule, part in runs[runs["case"] == "effect 10%"].groupby("rule")
        }
    )
    runs = runs.drop(columns="path")
    runs.to_csv("results.csv", index=False, lineterminator="\n")
    columns = ["days closed", "severe days", "in debt"]
    print(runs.groupby(["case", "rule"], sort=False)[columns].mean().round(2).to_string())

    # What if you only make one copy for each rule?
    severe = runs[runs["case"] == "effect 10%"].pivot(
        index="future", columns="rule", values="severe days"
    )
    early, none = severe["above 350, until 300"], severe["no ban"]
    own = [(e, n) for i, e in early.items() for j, n in none.items() if i != j]
    print(
        f"early ban has more severe days than no ban: {sum(e > n for e, n in own) / len(own):.0%}"
    )
    print(f"the same with one future for both: {(early > none).mean():.0%}")


if __name__ == "__main__":
    main()
