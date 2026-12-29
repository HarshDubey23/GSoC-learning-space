"""Stop the winter of 2025-26 on 12 December, and try five rules from there on.

Nobody knows how much a ban helps, or how much money the workers have. So each future also gets
its own guess for these numbers. Writes results.csv and paths.png in less than a minute.
"""

import copy
import random
from datetime import date, timedelta
from multiprocessing import Pool

import matplotlib.pyplot as plt
import pandas as pd

from model import DAYS, END, MEMORY, REAL_BANS, START, Delhi, SmogScenario, weather_of

SPLIT = date(2025, 12, 12)
NEVER = 999
RULES = {  # a ban starts above the first AQI and ends at the second one or lower
    "never": (NEVER, NEVER),
    "above 400, until 300": (400, 300),
    "above 350, until 300": (350, 300),
    "above 370, until 370": (370, 370),
    "above 400, until 300, all paid": (400, 300),
}
FUTURES = 400


def guess(number):
    """The numbers that nobody knows well."""
    luck = random.Random(number)
    return {
        "effect": luck.uniform(0, 0.2),
        "delay": luck.choice([0, MEMORY]),
        "savings": luck.uniform(1, 6),
        "wage": luck.uniform(1.1, 1.6),
        "work_in_ban": luck.uniform(0, 0.7),
        "interest": luck.uniform(0, 0.1),
    }


def until_split(number, **settings):
    """The city on the evening of 12 December, after the real smog and the real ban."""
    city = Delhi(SmogScenario(rng=number, **settings))
    city.follow_until = SPLIT
    city.run_for((SPLIT - START).days)
    return city


def go_on(city, rule, number):
    """Go on from a copy. The same number gives the same weather and luck for every rule.

    This works because each worker draws one number per day, whatever the rule is.
    """
    new = copy.deepcopy(city)
    new.random.seed(number)
    luck = random.Random(number)
    new.future = weather_of(luck.choice([2021, 2022, 2024]), luck, luck.randint(-7, 7))
    new.start_above, new.stop_at = RULES[rule]
    if rule.endswith("all paid"):
        for worker in new.agents:
            worker.registered = True
    return new


def try_rules(number):
    city = until_split(number, **guess(number))
    rows = []
    for rule in RULES:
        new = go_on(city, rule, number)
        path, smog = [], 0
        while new.today < END:
            new.run_for(1)
            path.append(new.ban_days)
            smog += new.pm25
        rows.append(
            {
                "future": number,
                "rule": rule,
                "days closed": new.ban_days - city.ban_days,
                "severe days": new.severe_days - city.severe_days,
                "smog": round(smog),
                "in debt": new.in_debt,
                "path": path,
            }
        )
    return rows


def plot(runs):
    colors = {
        "above 350, until 300": "#f47230",
        "above 400, until 300": "#257de0",
        "above 370, until 370": "#00b894",
    }
    figure, (smog, closed) = plt.subplots(
        2, 1, figsize=(8, 6), sharex=True, layout="constrained"
    )
    days = [START + timedelta(days=n) for n in range((END - START).days + 1)]
    smog.plot(days, [DAYS[day] for day in days], color="#191919", lw=1.8)
    smog.axhline(400, color="#dc3c3d", lw=1)
    smog.text(START, 406, "Severe", color="#666666", fontsize=9)
    for first, last in REAL_BANS:
        smog.axvspan(first, last, color="#efefef", lw=0)
    smog.text(date(2025, 11, 12), 180, "ban", color="#666666", fontsize=9)
    smog.set_title("What happened: the AQI of Delhi, and the bans on building work", loc="left")
    smog.set_ylabel("AQI")

    real = Delhi(SmogScenario(workers=1, rng=1))
    path = [0]
    while real.today < END:
        real.run_for(1)
        path.append(real.ban_days)
    split = (SPLIT - START).days
    closed.plot(days[: split + 1], path[: split + 1], color="#191919", lw=2)
    closed.plot(days[split:], path[split:], color="#191919", lw=1.5, ls=":")
    closed.text(date(2025, 12, 31), 36.5, "the real bans", color="#191919")
    for rule, color in colors.items():
        mean = pd.DataFrame(runs[runs["rule"] == rule]["path"].tolist()).mean()
        closed.plot(days[split:], [path[split], *mean], color=color, lw=2)
        closed.annotate(
            rule, (END, mean.iloc[-1]), (6, 0), textcoords="offset points", va="center"
        )
    closed.axvline(SPLIT, color="#9c9c9c", lw=1)
    closed.text(SPLIT, 2, " split here", color="#666666", fontsize=9)
    closed.set(ylim=(0, 45), ylabel="Days with a ban so far")
    closed.set_title(f"From there: the mean of {FUTURES} futures for each rule", loc="left")
    for ax in (smog, closed):
        ax.spines[["top", "right"]].set_visible(False)
    closed.xaxis.set_major_formatter(plt.matplotlib.dates.DateFormatter("%d %b"))
    figure.savefig("paths.png", dpi=130)


def main():
    with Pool(8) as pool:
        rows = pool.map(try_rules, range(FUTURES), chunksize=10)
    runs = pd.DataFrame([row for part in rows for row in part])
    plot(runs)
    runs = runs.drop(columns="path")
    runs.to_csv("results.csv", index=False, lineterminator="\n")

    table = runs.pivot(index="future", columns="rule")[
        ["days closed", "severe days", "smog", "in debt"]
    ]
    for rule in RULES:
        part = table.xs(rule, axis=1, level="rule")
        less = 1 - part["smog"].sum() / table["smog"]["never"].sum()
        debt = part["in debt"]
        print(
            f"{rule}: {part['days closed'].mean():.1f} days closed, "
            f"{part['severe days'].mean():.1f} severe days, {less:.1%} less smog, "
            f"in debt {debt.mean():.0%} ({debt.quantile(0.05):.0%} to {debt.quantile(0.95):.0%})"
        )


if __name__ == "__main__":
    main()
