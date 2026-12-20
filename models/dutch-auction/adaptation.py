"""E4: bidders who copy the rule of a better-earning bidder (A1-A3 in RESEARCH.md).

Each day fresh values are drawn and the lots are sold. Then every bidder looks at one
other bidder picked at random and copies its rule with probability
max(0, surplus_other - surplus_own). This is Schlag's (1998) proportional imitation;
surplus lies in [0, 1), so no rescaling is needed.

Only the number of myopic bidders ``m`` matters for the next day, because values are
drawn afresh every day and bidders are otherwise identical.

    python adaptation.py    # about 4 minutes
"""

from __future__ import annotations

import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from analysis import RESULTS, fmt, mean_ci, write_table
from model import SequentialDutchAuction

N, K = 10, 5
FIGURES = Path(__file__).parent / "figures"
LOTS = np.arange(1, K + 1)
SLOPE_WEIGHTS = (LOTS - LOTS.mean()) / ((LOTS - LOTS.mean()) ** 2).sum()


def revise(myopic: np.ndarray, surplus: np.ndarray, rng) -> np.ndarray:
    """One round of proportional imitation. Returns who is myopic afterwards."""
    n = len(surplus)
    other = rng.integers(n - 1, size=n)
    other += other >= np.arange(n)  # pick anyone but yourself
    copies = rng.random(n) < np.maximum(0.0, surplus[other] - surplus)
    return np.where(copies, myopic[other], myopic)


def expected_change(myopic: np.ndarray, surplus: np.ndarray) -> float:
    """Exact expected change in the number of myopic bidders from ``revise``.

    Summing over ordered pairs, the positive parts cancel into plain differences:
    m (n - m) / (n - 1) * (mean myopic surplus - mean equilibrium surplus).
    """
    n, m = len(myopic), int(myopic.sum())
    if m in (0, n):
        return 0.0
    return m * (n - m) / (n - 1) * (surplus[myopic].mean() - surplus[~myopic].mean())


def trajectory(m0: int, run: int, days: int | None = None, max_days: int = 5_000):
    """Days of one population. Without ``days``, run until one rule has taken over."""
    rng = np.random.default_rng([run, 1])  # the imitation draws
    m, rows = m0, []
    for day in range(days if days is not None else max_days):
        seed = int(np.random.SeedSequence([run, day]).generate_state(1)[0])
        model = SequentialDutchAuction(n_bidders=N, n_lots=K, n_myopic=m, rng=seed)
        model.run_to_end()
        myopic = np.array([b.strategy == "myopic" for b in model.bidders])
        surplus = np.array([b.surplus for b in model.bidders])
        after = int(revise(myopic, surplus, rng).sum())
        rows.append(
            {
                "run": run,
                "day": day,
                "m": m,
                "change": after - m,
                "expected": expected_change(myopic, surplus),
                "slope": SLOPE_WEIGHTS @ np.array([s.price for s in model.sales]),
            }
        )
        m = after
        if days is None and m in (0, N):
            break
    return rows, m


def h3_gap() -> dict[int, tuple[float, float]]:
    """Equilibrium minus myopic surplus by m, with its standard error, from round one."""
    gap = {}
    for line in (RESULTS / "mixtures_n10_k5.md").read_text().splitlines():
        cells = [c.strip() for c in line.strip("|").split("|")]
        if not cells[0].isdigit() or not cells[8]:
            continue
        mean, lo, hi = map(float, re.findall(r"-?\d+\.\d+", cells[8]))
        gap[int(cells[0])] = (mean, (hi - lo) / 2 / 1.96)
    return gap


def drift(days: pd.DataFrame) -> pd.DataFrame:
    """A1: observed mean change at each m against the drift predicted from round one."""
    gap, rows = h3_gap(), []
    for m, g in days[days.m.between(1, N - 1)].groupby("m"):
        c = m * (N - m) / (N - 1)
        pred, pred_se = -c * gap[m][0], c * gap[m][1]
        mean, lo, hi = mean_ci(g.change)
        se = (hi - lo) / 2 / 1.96
        rows.append(
            {
                "myopic bidders m": m,
                "days observed": len(g),
                "mean change": fmt(mean, lo, hi, digits=3),
                "predicted from the H3 table": f"{pred:.3f} (se {pred_se:.3f})",
                "z": f"{(mean - pred) / np.hypot(se, pred_se):.2f}",
                "mean of the exact expected change": f"{g.expected.mean():.3f}",
            }
        )
    return pd.DataFrame(rows)


def decay(days: pd.DataFrame) -> pd.DataFrame:
    """A2: from 5 myopic bidders, day by day."""
    rows = []
    for day in (0, 5, 10, 20, 30, 40, 59):
        g = days[days.day == day]
        rows.append(
            {
                "day": day,
                "mean myopic bidders": fmt(*mean_ci(g.m), digits=2),
                "runs with no myopic bidder": f"{(g.m == 0).mean():.3f}",
                "runs with only myopic bidders": f"{(g.m == N).mean():.3f}",
                "slope x (n+1)": fmt(*(np.array(mean_ci(g.slope)) * (N + 1)), digits=3),
            }
        )
    return pd.DataFrame(rows)


def fixation(ends: list[tuple[int, int]]) -> pd.DataFrame:
    """A3: from 9 myopic and 1 equilibrium bidder, which rule takes over."""
    final = np.array([m for m, _ in ends])
    length = np.array([d for _, d in ends])
    runs, wins = len(final), int((final == 0).sum())
    p, z = wins / runs, 1.96  # Wilson interval
    centre = (p + z * z / (2 * runs)) / (1 + z * z / runs)
    half = (
        z * np.sqrt(p * (1 - p) / runs + z * z / (4 * runs * runs)) / (1 + z * z / runs)
    )
    return pd.DataFrame(
        [
            {
                "runs": runs,
                "equilibrium takes over": f"{p:.3f} [{centre - half:.3f}, {centre + half:.3f}]",
                "myopic takes over": f"{(final == N).mean():.3f}",
                "not settled after 5,000 days": int(((final > 0) & (final < N)).sum()),
                "days until settled (median, 90th percentile)": f"{np.median(length):.0f}, {np.percentile(length, 90):.0f}",
                "neutral benchmark": "0.100",
            }
        ]
    )


def figure(a2: pd.DataFrame) -> None:
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.2))
    by_day = a2.groupby("day")
    a.plot(by_day.m.mean(), color="#d1495b")
    a.fill_between(
        by_day.m.mean().index,
        by_day.m.quantile(0.1),
        by_day.m.quantile(0.9),
        color="#d1495b",
        alpha=0.2,
        label="10th-90th percentile of runs",
    )
    a.set(
        xlabel="day",
        ylabel="myopic bidders (of 10)",
        title="Imitation removes myopic bidding",
    )
    a.legend(fontsize=8)
    b.plot(by_day.slope.mean() * (N + 1), color="#1b6ca8")
    b.axhline(0, color="black", lw=0.5)
    b.set(xlabel="day", ylabel="slope x (n+1)", title="and the price decline with it")
    fig.tight_layout()
    fig.savefig(FIGURES / "7_imitation.png", dpi=130)


def main() -> None:
    a2 = []
    for run in range(1_000):
        a2 += trajectory(5, run, days=60)[0]
    a2 = pd.DataFrame(a2)
    a3_rows, ends = [], []
    for run in range(1_000):
        rows, final = trajectory(9, 10_000 + run)
        a3_rows += rows
        ends.append((final, len(rows)))
    days = pd.concat([a2, pd.DataFrame(a3_rows)])
    write_table(
        drift(days),
        "e4_drift.md",
        "A1: mean daily change in the number of myopic bidders",
    )
    write_table(
        decay(a2),
        "e4_from_five.md",
        "A2: 1,000 populations starting with 5 myopic bidders",
    )
    write_table(
        fixation(ends),
        "e4_fixation.md",
        "A3: 1,000 populations starting with 9 myopic and 1 equilibrium bidder",
    )
    figure(a2)


if __name__ == "__main__":
    main()
