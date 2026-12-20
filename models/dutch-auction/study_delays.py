"""E1: reaction delays. Does the clock speed change who wins and what they pay?

Every run is compared with the same seed without delays (same values), so each
difference below is measured within a market. Hypotheses D1-D3 are in RESEARCH.md.

    python study_delays.py    # about 4 minutes
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from analysis import fmt, mean_ci, write_table
from model import SequentialDutchAuction

N, K, MEAN_DELAY = 10, 5, 0.2
SPEEDS = [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0, 2.0]
MIXES = {0: 10_000, 5: 2_000}  # myopic bidders: replications
FIGURES = __import__("pathlib").Path(__file__).parent / "figures"
LOTS = np.arange(1, K + 1)
SLOPE_WEIGHTS = (LOTS - LOTS.mean()) / ((LOTS - LOTS.mean()) ** 2).sum()


def slope(y) -> float:
    """Least-squares slope of y on the lot number."""
    return float(SLOPE_WEIGHTS @ np.asarray(y))


def run(seed: int, n_myopic: int, speed: float, mean_delay: float):
    model = SequentialDutchAuction(
        n_bidders=N,
        n_lots=K,
        n_myopic=n_myopic,
        clock_speed=speed,
        mean_delay=mean_delay,
        rng=seed,
    )
    model.run_to_end()
    return model


def measures(model) -> dict:
    sales = model.sales
    price = [s.price for s in sales]
    top_k = sorted((b.value for b in model.bidders), reverse=True)[:K]
    return {
        "revenue": sum(price),
        "efficiency": sum(s.value for s in sales) / sum(top_k),
        "slope": slope(price),
        "bid_slope": slope([s.bid for s in sales]),
        "delay_slope": slope([s.delay for s in sales]),
        "floor_slope": slope(
            [max(0, model.clock_speed * s.delay - s.bid) for s in sales]
        ),
        "winners": frozenset(s.winner for s in sales),
        "delay_by_lot": [s.delay for s in sales],
    }


def collect() -> pd.DataFrame:
    rows = []
    for m, reps in MIXES.items():
        for seed in range(reps):
            base = measures(run(seed, m, 0.05, 0.0))
            for speed in SPEEDS:
                d = measures(run(seed, m, speed, MEAN_DELAY))
                rows.append(
                    {
                        "n_myopic": m,
                        "speed": speed,
                        "seed": seed,
                        "revenue_loss": base["revenue"] - d["revenue"],
                        "efficiency_loss": base["efficiency"] - d["efficiency"],
                        "other_winners": d["winners"] != base["winners"],
                        "slope": d["slope"],
                        "bid_slope": d["bid_slope"],
                        "delay_slope": d["delay_slope"],
                        "floor_slope": d["floor_slope"],
                        **{
                            f"delay_lot{lot}": x
                            for lot, x in zip(LOTS, d["delay_by_lot"])
                        },
                    }
                )
    return pd.DataFrame(rows)


def ratio_ci(a, b, draws=2000, seed=0) -> str:
    """mean(a) / mean(b) on paired runs, with a bootstrap percentile interval."""
    a, b = np.asarray(a), np.asarray(b)
    rng = np.random.default_rng(seed)
    idx = rng.integers(len(a), size=(draws, len(a)))
    boot = a[idx].mean(axis=1) / b[idx].mean(axis=1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return f"{a.mean() / b.mean():.2f} [{lo:.2f}, {hi:.2f}]"


def table(df: pd.DataFrame, m: int) -> pd.DataFrame:
    rows = []
    for speed, r in df[df.n_myopic == m].groupby("speed"):
        rows.append(
            {
                "speed s": speed,
                "s x mean delay": f"{speed * MEAN_DELAY:g}",
                "revenue loss": fmt(*mean_ci(r.revenue_loss), digits=4),
                "loss / (k s d)": f"{r.revenue_loss.mean() / (K * speed * MEAN_DELAY):.3f}",
                "efficiency loss": "{:.2e} [{:.2e}, {:.2e}]".format(
                    *mean_ci(r.efficiency_loss)
                ),
                "runs with other winners": f"{r.other_winners.mean():.3f}",
                "slope x (n+1)": fmt(*(np.array(mean_ci(r.slope)) * (N + 1)), digits=3),
                "bid part": fmt(*(np.array(mean_ci(r.bid_slope)) * (N + 1)), digits=3),
                "delay part (-s x delay slope)": fmt(
                    *(-speed * np.array(mean_ci(r.delay_slope)) * (N + 1))[[0, 2, 1]],
                    digits=3,
                ),
                "zero floor": fmt(
                    *(np.array(mean_ci(r.floor_slope)) * (N + 1)), digits=3
                ),
            }
        )
    return pd.DataFrame(rows)


def scaling(df: pd.DataFrame) -> pd.DataFrame:
    """D2: growth of each loss from s = 0.01 to s = 0.02, on the same runs."""
    r = df[df.n_myopic == 0]
    lo, hi = r[r.speed == 0.01], r[r.speed == 0.02]
    return pd.DataFrame(
        [
            {
                "loss": name,
                "loss(0.02) / loss(0.01)": ratio_ci(
                    hi[col].to_numpy(), lo[col].to_numpy()
                ),
                "prediction": pred,
            }
            for name, col, pred in (
                ("revenue", "revenue_loss", "1.8 to 2.2 (about s)"),
                ("efficiency", "efficiency_loss", "3 to 5 (about s^2)"),
            )
        ]
    )


def winner_delays(df: pd.DataFrame) -> pd.DataFrame:
    r = df[df.n_myopic == 0]
    rows = []
    for speed, g in r.groupby("speed"):
        rows.append(
            {
                "speed s": speed,
                **{f"lot {lot}": f"{g[f'delay_lot{lot}'].mean():.4f}" for lot in LOTS},
            }
        )
    return pd.DataFrame(rows)


def figure(df: pd.DataFrame) -> None:
    r = df[df.n_myopic == 0].groupby("speed")
    s = np.array(SPEEDS)
    rev, eff = r.revenue_loss.mean(), r.efficiency_loss.mean()
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.2))
    a.loglog(s, rev, "o-", color="#1b6ca8", label="revenue loss")
    a.loglog(s, eff, "s-", color="#d1495b", label="efficiency loss")
    a.loglog(s, K * MEAN_DELAY * s, ":", color="#1b6ca8", label="k s d (first order)")
    a.loglog(s, eff.iloc[0] * (s / s[0]) ** 2, ":", color="#d1495b", label="slope 2")
    a.set(
        xlabel="clock speed s",
        ylabel="loss per market",
        title="All equilibrium bidders",
    )
    a.legend(fontsize=8)
    for m, color in ((0, "#1b6ca8"), (5, "#6c757d")):
        g = df[df.n_myopic == m].groupby("speed")
        b.semilogx(
            s, g.slope.mean() * (N + 1), "o-", color=color, label=f"{m} myopic: price"
        )
        b.semilogx(
            s,
            g.bid_slope.mean() * (N + 1),
            "--",
            color=color,
            label=f"{m} myopic: bid part",
        )
    b.axhline(0, color="black", lw=0.5)
    b.set(
        xlabel="clock speed s", ylabel="slope x (n+1)", title="Price path across lots"
    )
    b.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES / "4_delays.png", dpi=130)


def main() -> None:
    df = collect()
    write_table(
        table(df, 0),
        "e1_delays_equilibrium.md",
        "Reaction delays, all equilibrium (10,000 runs per speed)",
    )
    write_table(
        table(df, 5),
        "e1_delays_half_myopic.md",
        "Reaction delays, 5 of 10 myopic (2,000 runs per speed)",
    )
    write_table(
        scaling(df),
        "e1_scaling.md",
        "D2: how each loss grows when the clock speed doubles",
    )
    write_table(
        winner_delays(df),
        "e1_winner_delays.md",
        "Mean delay of the winner of each lot, all equilibrium",
    )
    figure(df)


if __name__ == "__main__":
    main()
