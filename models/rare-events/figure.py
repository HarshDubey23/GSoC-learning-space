"""Draw results.json, which study.py writes."""

import json

import matplotlib.pyplot as plt
import numpy as np

INK, GRAY, BLUE, ORANGE = "#191919", "#666666", "#257de0", "#f47230"

with open("results.json") as file:
    results = json.load(file)
days = np.arange(0, 201, 10)
saving = np.array([estimate for estimate, _, _ in results["saving"]])
waiting = np.mean([estimate for estimate, _ in results["waiting"]], axis=0)
seen = waiting > 0

fig, ax = plt.subplots(figsize=(7.2, 4.2), layout="constrained")
ax.plot(days, results["exact"], color=INK, lw=1.5, label="exact")
low, high = np.quantile(saving, [0.1, 0.9], axis=0)
ax.vlines(days, low, high, color=BLUE, lw=2, alpha=0.45)
ax.plot(
    days,
    np.mean(saving, axis=0),
    "o",
    color=BLUE,
    ms=6,
    label="from saved runs (mean of 60 estimates, line: 10% to 90%)",
)
ax.plot(
    days[seen],
    waiting[seen],
    "D",
    color=ORANGE,
    ms=8,
    mfc="none",
    mew=1.8,
    label="from 120,000 separate runs",
)
last = days[seen][-1]
ax.annotate(
    f"no separate run\ngot to day {last + 10}",
    (last, waiting[seen][-1]),
    xytext=(last + 12, waiting[seen][-1] * 12),
    color=INK,
    arrowprops={"arrowstyle": "-", "color": GRAY, "lw": 0.8},
)
ax.set(yscale="log", ylim=(3e-10, 2), xlim=(-4, 206), xlabel="day")
ax.set_title("Chance that the virus is still around", loc="left", color=INK)
ax.grid(axis="y", color="#e4e4e4", lw=0.8)
ax.spines[["top", "right"]].set_visible(False)
ax.tick_params(colors=GRAY)
ax.legend(loc="lower left", frameon=False)
fig.savefig("chance.png", dpi=160)

# How the virus lasts, and what that depends on
fig, (ax, right) = plt.subplots(1, 2, figsize=(9.6, 3.9), layout="constrained")
ax.plot(days, results["exact_ill_for"], color=INK, lw=1.5, label="exact")
weights = saving[:, -1:]  # an estimate counts as much as the chance that it found
ill_for = (weights * [ill for _, _, ill in results["saving"]]).sum(axis=0)
ax.plot(days, ill_for / ill_for[0], "o", color=BLUE, ms=6, label="from saved runs")
ax.set(ylim=(0, 1.04), xlabel="ill for at least this many days")
ax.set_title("Share of the people who are ill on day 200", loc="left", color=INK)

limited = np.mean([estimate for estimate, _, _ in results["limited"]], axis=0)
right.plot(days, results["exact"], color=INK, lw=1.5, label="Mesa's example")
right.plot(
    days, limited, "o-", color=ORANGE, ms=4, lw=1.5, label="nobody ill for over 30 days"
)
right.set(yscale="log", ylim=(3e-11, 2), xlabel="day")
right.set_title("Chance that the virus is still around", loc="left", color=INK)
for axes in (ax, right):
    axes.grid(axis="y", color="#e4e4e4", lw=0.8)
    axes.spines[["top", "right"]].set_visible(False)
    axes.tick_params(colors=GRAY)
    axes.legend(loc="lower left", frameon=False)
fig.savefig("how.png", dpi=160)
