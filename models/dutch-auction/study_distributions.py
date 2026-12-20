"""E3: do the first-round results depend on uniform values? (R1-R3 in RESEARCH.md)

python study_distributions.py    # about 2 minutes
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import special

from analysis import fmt, mean_ci, write_table
from model import SequentialDutchAuction
from valuations import VALUATIONS, Power

N, K, REPS = 10, 5, 2_000
MYOPIC = [0, 1, 3, 5, 7, 10]
FIGURES = Path(__file__).parent / "figures"
LOTS = np.arange(1, K + 1)
SLOPE_WEIGHTS = (LOTS - LOTS.mean()) / ((LOTS - LOTS.mean()) ** 2).sum()
ORDER = ["power 0.5", "uniform", "power 2", "power 4", "beta(2,2)"]


def collect() -> pd.DataFrame:
    rows = []
    for name in ORDER:
        for m in MYOPIC:
            for seed in range(REPS):
                model = SequentialDutchAuction(
                    n_bidders=N, n_lots=K, n_myopic=m, valuation=name, rng=seed
                )
                model.run_to_end()
                price = np.array([s.price for s in model.sales])
                surplus = {"myopic": [], "equilibrium": []}
                for b in model.bidders:
                    surplus[b.strategy].append(b.surplus)
                rows.append(
                    {
                        "valuation": name,
                        "m": m,
                        "seed": seed,
                        "slope": SLOPE_WEIGHTS @ price,
                        "revenue": price.sum(),
                        "surplus_myopic": np.mean(surplus["myopic"]) if m else np.nan,
                        "surplus_eq": np.mean(surplus["equilibrium"])
                        if m < N
                        else np.nan,
                        **{f"p{lot}": p for lot, p in zip(LOTS, price)},
                    }
                )
    return pd.DataFrame(rows)


def exact_price(dist: Power, rule: str, lot: int) -> float:
    """Mean price of lot ``lot`` when everybody follows ``rule``: factor * E[V(lot)]."""
    a = dist.a
    mean_value = np.exp(
        special.betaln(N - lot + 1 + 1 / a, lot) - special.betaln(N - lot + 1, lot)
    )
    factor = (
        dist.equilibrium_factor(lot, N, K)
        if rule == "equilibrium"
        else dist.myopic_factor(lot, N, K)
    )
    return factor * mean_value


def exact_check(df: pd.DataFrame) -> pd.DataFrame:
    """R1 (and the same check for all myopic): simulated vs exact mean price per lot."""
    rows = []
    for name in ORDER:
        dist = VALUATIONS[name]
        for m, rule in ((0, "equilibrium"), (N, "myopic")):
            g = df[(df.valuation == name) & (df.m == m)]
            slope = fmt(*(np.array(mean_ci(g.slope)) * (N + 1)), digits=3)
            if isinstance(dist, Power):
                z = [
                    (g[f"p{lot}"].mean() - exact_price(dist, rule, lot))
                    / (g[f"p{lot}"].std(ddof=1) / np.sqrt(len(g)))
                    for lot in LOTS
                ]
                exact = " ".join(f"{exact_price(dist, rule, lot):.4f}" for lot in LOTS)
                worst = f"{max(abs(x) for x in z):.2f}"
            else:
                exact, worst = "no closed form", ""
            rows.append(
                {
                    "valuation": name,
                    "everybody": rule,
                    "slope x (n+1)": slope,
                    "simulated mean prices": " ".join(
                        f"{g[f'p{lot}'].mean():.4f}" for lot in LOTS
                    ),
                    "exact mean prices": exact,
                    "largest abs(z)": worst,
                }
            )
    return pd.DataFrame(rows)


def ratio_ci(a, b, draws=2000, seed=0):
    a, b = np.asarray(a), np.asarray(b)
    idx = np.random.default_rng(seed).integers(len(a), size=(draws, len(a)))
    boot = a[idx].mean(axis=1) / b[idx].mean(axis=1)
    return a.mean() / b.mean(), *np.percentile(boot, [2.5, 97.5])


def shape(df: pd.DataFrame) -> pd.DataFrame:
    """R2 and R3: the decline relative to all myopic, and the surplus gap, per mix."""
    rows = []
    for name in ORDER:
        d = df[df.valuation == name]
        full = d[d.m == N].slope.to_numpy()
        row = {"valuation": name}
        for m in MYOPIC[1:-1]:
            part = d[d.m == m].slope.to_numpy()  # same seeds as ``full``: paired
            row[f"decline share, {m} myopic"] = fmt(*ratio_ci(part, full), digits=3)
        for m in MYOPIC[1:-1]:
            g = d[d.m == m]
            row[f"eq minus myopic surplus, {m} myopic"] = fmt(
                *mean_ci(g.surplus_eq - g.surplus_myopic), digits=4
            )
        rows.append(row)
    return pd.DataFrame(rows)


def figure(df: pd.DataFrame) -> None:
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.2))
    colors = plt.cm.plasma(np.linspace(0.05, 0.85, len(ORDER)))
    for name, color in zip(ORDER, colors):
        d = df[df.valuation == name].groupby("m")
        a.plot(
            MYOPIC, d.slope.mean() / d.slope.mean()[N], "o-", color=color, label=name
        )
        gap = d.surplus_eq.mean() - d.surplus_myopic.mean()
        b.plot(MYOPIC[1:-1], gap[MYOPIC[1:-1]], "o-", color=color, label=name)
    a.plot([0, N], [0, 1], ":", color="black", lw=0.8, label="linear")
    a.set(
        xlabel="myopic bidders (of 10)",
        ylabel="decline / all-myopic decline",
        title="The decline is concave in every distribution",
    )
    a.legend(fontsize=8)
    b.axhline(0, color="black", lw=0.5)
    b.set(
        xlabel="myopic bidders (of 10)",
        ylabel="equilibrium minus myopic surplus",
        title="Myopic bidders always earn less",
    )
    b.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES / "6_distributions.png", dpi=130)


def main() -> None:
    df = collect()
    write_table(
        exact_check(df),
        "e3_exact.md",
        "R1: homogeneous markets under each distribution (2,000 runs each)",
    )
    write_table(
        shape(df),
        "e3_shape.md",
        "R2 and R3: decline share and surplus gap under each distribution",
    )
    figure(df)


if __name__ == "__main__":
    main()
