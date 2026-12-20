"""Paired policy experiments. Run with python study_timing.py."""

from pathlib import Path

import numpy as np
from scipy.stats import t

from model import SequentialDutchAuction

RUNS = 2000
SPEEDS = (0.2, 0.5, 1.0, 2.0)


def simulate(seed, speed, lots, timing="naive", delay=0.2):
    model = SequentialDutchAuction(
        n_lots=lots, rng=seed, clock_speed=speed, timing=timing, mean_delay=delay
    )
    model.run_to_end()
    return model


def interval(values):
    values = np.asarray(values)
    mu = values.mean()
    half = t.ppf(0.975, len(values) - 1) * values.std(ddof=1) / np.sqrt(len(values))
    if max(abs(mu), half) < 1e-12:
        return "0"
    return f"{mu:.5f} [{mu - half:.5f}, {mu + half:.5f}]"


def market(model):
    return sum(s.price for s in model.sales), [s.winner for s in model.sales]


def experiment(speed):
    naive_loss, remaining, changed, clipped = [], [], [], []
    vs_naive, vs_early = [], []
    for seed in range(RUNS):
        revenue, winners = market(simulate(seed, speed, 5, delay=0))
        naive, _ = market(simulate(seed, speed, 5))
        early = simulate(seed, speed, 5, "compensate")
        paid, order = market(early)
        naive_loss.append(revenue - naive)
        remaining.append(revenue - paid)
        changed.append(order != winners)
        clipped.append(
            any(
                b.target_price(j) + speed * b.delay > 1
                for b in early.bidders
                for j in range(1, (b.lot_won or 5) + 1)
            )
        )

        # Use the same opponents for all three focal decisions.
        game = simulate(seed, speed, 1, "best_response")
        focal = game.bidders[0]
        best = focal.surplus
        for mode, gains in (("naive", vs_naive), ("compensate", vs_early)):
            # Compare only the focal decision against the same realized rival bids.
            bid = focal.target_price(1)
            if mode == "compensate":
                bid = min(1, bid + speed * focal.delay)
            landed = bid - speed * focal.delay
            rival = max(b.target_price(1) - speed * b.delay for b in game.bidders[1:])
            payoff = focal.value - max(0, landed) if landed > rival else 0
            gains.append(best - payoff)
    return (
        f"| {speed} | {interval(naive_loss)} | {interval(remaining)} | "
        f"{np.mean(clipped):.2%} | {np.mean(changed):.2%} |",
        f"| {speed} | {interval(vs_naive)} | {interval(vs_early)} |",
    )


def main():
    rows = [experiment(speed) for speed in SPEEDS]
    lines = [
        "# Timing decisions with known delays",
        "",
        f"10 bidders, uniform values, delays uniform on [0, 0.4], seeds 0 through {RUNS - 1}.",
        "Brackets give paired 95% t intervals across markets. Zero means below 1e-12.",
        "",
        "## Five lots, all bidders use the same timing policy",
        "",
        "Revenue loss is relative to the same market without delay. Clipping counts",
        "markets with at least one desired decision before opening, including losers.",
        "Order compares the full winner sequence under compensation to zero delay.",
        "",
        "| Speed | Naive loss | Compensated loss | Clipping | Order changed |",
        "|---|---|---|---|---|",
        *[x for x, _ in rows],
        "",
        "## One lot, only bidder 1 changes timing",
        "",
        "Mean surplus gain of the best response against nine naive rivals.",
        "",
        "| Speed | Over naive | Over compensation |",
        "|---|---|---|",
        *[y for _, y in rows],
    ]
    Path(__file__).with_name("results").joinpath("timing.md").write_text(
        "\n".join(lines) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    main()
