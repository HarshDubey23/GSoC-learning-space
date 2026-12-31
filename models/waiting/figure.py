"""Draw results.json, which study.py writes."""

import json

import matplotlib.pyplot as plt

INK, GRAY, BLUE, ORANGE = "#191919", "#666666", "#257de0", "#f47230"

with open("results.json") as file:
    results = json.load(file)

fig, ax = plt.subplots(figsize=(7.2, 3.8), layout="constrained")


def draw(times, color, **options):
    """Draw how many patients were treated so far."""
    ax.step(
        [0, *times, 400], [*range(len(times) + 1), len(times)], color=color, **options
    )


draw([t for t in results["same order"][0] if t < 400], BLUE, lw=2, where="post")
for run in results["mixed order"]:
    draw(run, ORANGE, lw=1.2, alpha=0.7, where="post")
    ax.plot(run[-1], len(run), "o", color=ORANGE, ms=4)
ax.text(225, 268, "everybody asks for\nthe room first", color=BLUE, ha="right")
ax.text(
    262, 142, "half ask for the doctor first:\nall 20 runs stop for good", color=ORANGE
)
ax.set(xlim=(0, 400), ylim=(0, 420), xlabel="time", ylabel="patients treated")
ax.spines[["top", "right"]].set_visible(False)
ax.tick_params(colors=GRAY)
fig.savefig("stuck.png", dpi=160)
