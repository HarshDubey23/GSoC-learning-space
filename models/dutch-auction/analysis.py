"""Statistics and figures from the experiment output.

    python experiments.py   # writes results/sales.csv.gz and results/bidders.csv.gz
    python analysis.py      # writes results/*.md tables and figures/*.png

Every number in RESEARCH.md comes from a table this script writes. Intervals are 95%
t-intervals over the 2,000 replications of a configuration; each replication gives one
value of each measure, so replications are the independent units.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

import theory

HERE = Path(__file__).parent
RESULTS, FIGURES = HERE / "results", HERE / "figures"
CONFIG = ["n", "k", "n_myopic", "n_truthful"]
COLORS = {"equilibrium": "#1b6ca8", "myopic": "#d1495b", "truthful": "#6c757d"}


def mean_ci(x) -> tuple[float, float, float]:
    x = np.asarray(x, dtype=float)
    half = stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))
    return x.mean(), x.mean() - half, x.mean() + half


def fmt(m, lo, hi, digits=4) -> str:
    return f"{m:.{digits}f} [{lo:.{digits}f}, {hi:.{digits}f}]"


def per_replication(sales: pd.DataFrame, bidders: pd.DataFrame) -> pd.DataFrame:
    """One row per (configuration, seed) with every measure used below."""
    keys = [*CONFIG, "seed"]
    sales = sales.sort_values([*keys, "lot"])
    rows = []
    bidder_groups = dict(iter(bidders.groupby(keys)))
    for key, s in sales.groupby(keys):
        b = bidder_groups[key]
        k = key[1]
        top_k = np.sort(b["value"].to_numpy())[::-1][:k].sum()
        surplus = b.groupby("strategy")["surplus"].mean()
        rows.append(
            {
                **dict(zip(keys, key)),
                "slope": np.polyfit(s["lot"], s["price"], 1)[0],
                "first_minus_last": s["price"].iloc[0] - s["price"].iloc[-1],
                "revenue": s["price"].sum(),
                "bidder_surplus": b["surplus"].sum(),
                "efficiency": s["value"].sum() / top_k,
                "surplus_equilibrium": surplus.get("equilibrium", np.nan),
                "surplus_myopic": surplus.get("myopic", np.nan),
                "myopic_wins": (s["strategy"] == "myopic").sum(),
            }
        )
    return pd.DataFrame(rows)


def rule_of(config) -> str | None:
    n, _, m, t = config
    if t == n:
        return "truthful"
    if m == n:
        return "myopic"
    if m == 0 and t == 0:
        return "equilibrium"
    return None


def validation(sales: pd.DataFrame) -> pd.DataFrame:
    """Homogeneous markets at n = 10, k = 5 against the exact distribution."""
    rows = []
    main = sales[(sales.n == 10) & (sales.k == 5)]
    for config, s in main.groupby(CONFIG):
        rule = rule_of(config)
        if rule is None:
            continue
        for lot, p in s.groupby("lot")["price"]:
            m, lo, hi = mean_ci(p)
            exact = theory.price_mean(rule, lot, 10, 5)
            se = p.std(ddof=1) / np.sqrt(len(p))
            ks = stats.kstest(p, theory.price_distribution(rule, lot, 10, 5).cdf)
            rows.append(
                {
                    "rule": rule,
                    "lot": lot,
                    "simulated mean [95% CI]": fmt(m, lo, hi),
                    "exact mean": f"{exact:.4f}",
                    "z": f"{(m - exact) / se:+.2f}",
                    "variance ratio": f"{p.var(ddof=1) / theory.price_var(rule, lot, 10, 5):.3f}",
                    "KS p": f"{ks.pvalue:.3f}",
                }
            )
    return pd.DataFrame(rows)


def slopes_vs_theory(reps: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for config, r in reps.groupby(CONFIG):
        rule = rule_of(config)
        if rule is None:
            continue
        n, k = config[0], config[1]
        m, lo, hi = mean_ci(r["slope"])
        rows.append(
            {
                "n": n,
                "k": k,
                "rule": rule,
                "simulated slope [95% CI]": fmt(m, lo, hi),
                "exact slope": f"{theory.slope(rule, n, k):+.4f}",
                "simulated revenue": fmt(*mean_ci(r["revenue"]), digits=3),
                "exact revenue": f"{theory.revenue(rule, n, k):.3f}",
            }
        )
    return pd.DataFrame(rows)


def mixtures(reps: pd.DataFrame, n: int, k: int) -> pd.DataFrame:
    rows = []
    grid = reps[(reps.n == n) & (reps.k == k) & (reps.n_truthful == 0)]
    for m, r in grid.groupby("n_myopic"):
        both = r.dropna(subset=["surplus_equilibrium", "surplus_myopic"])
        gap = both["surplus_equilibrium"] - both["surplus_myopic"]
        rows.append(
            {
                "myopic bidders": m,
                "slope x (n+1)": fmt(
                    *(np.array(mean_ci(r["slope"])) * (n + 1)), digits=3
                ),
                "first - last lot": fmt(*mean_ci(r["first_minus_last"]), digits=3),
                "revenue": fmt(*mean_ci(r["revenue"]), digits=3),
                "efficiency": fmt(*mean_ci(r["efficiency"]), digits=4),
                "total bidder surplus": fmt(*mean_ci(r["bidder_surplus"]), digits=3),
                "surplus per equilibrium bidder": fmt(
                    *mean_ci(r["surplus_equilibrium"]), digits=4
                )
                if m < n
                else "",
                "surplus per myopic bidder": fmt(
                    *mean_ci(r["surplus_myopic"]), digits=4
                )
                if m > 0
                else "",
                "equilibrium minus myopic": fmt(*mean_ci(gap), digits=4)
                if len(both)
                else "",
                "lots won by myopic": f"{r['myopic_wins'].mean():.2f}",
            }
        )
    return pd.DataFrame(rows)


def price_paths(sales: pd.DataFrame) -> pd.DataFrame:
    """Mean price of each lot for every mix at n = 10, k = 5."""
    grid = sales[(sales.n == 10) & (sales.k == 5) & (sales.n_truthful == 0)]
    table = grid.groupby(["n_myopic", "lot"])["price"].mean().unstack("lot")
    table.columns = [f"lot {c}" for c in table.columns]
    table = table.map(lambda v: f"{v:.3f}").reset_index()
    return table.rename(columns={"n_myopic": "myopic bidders"})


def write_table(df: pd.DataFrame, name: str, title: str) -> None:
    lines = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    lines += [
        "| " + " | ".join(str(v) for v in row) + " |"
        for row in df.itertuples(index=False)
    ]
    (RESULTS / name).write_text(
        f"# {title}\n\n" + "\n".join(lines) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def figure_validation(sales: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(6.4, 4))
    lots = np.arange(1, 6)
    main = sales[(sales.n == 10) & (sales.k == 5)]
    for config, s in main.groupby(CONFIG):
        rule = rule_of(config)
        if rule is None:
            continue
        stats_ = np.array([mean_ci(s[s.lot == lot]["price"]) for lot in lots])
        ax.plot(lots, theory.price_path(rule, 10, 5), "--", color=COLORS[rule], lw=1)
        ax.errorbar(
            lots,
            stats_[:, 0],
            yerr=stats_[:, 0] - stats_[:, 1],
            fmt="o",
            color=COLORS[rule],
            label=rule,
            capsize=3,
        )
    ax.set(
        xlabel="lot",
        ylabel="price",
        xticks=lots,
        title="Price of each lot, n = 10 bidders, k = 5 lots\n"
        "points: 2,000 runs with 95% CI; dashed: exact expectation",
    )
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(FIGURES / "1_validation.png", dpi=150)


def figure_paths(sales: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(6.4, 4))
    lots = np.arange(1, 6)
    grid = sales[(sales.n == 10) & (sales.k == 5) & (sales.n_truthful == 0)]
    cmap = plt.get_cmap("coolwarm")
    for m in (0, 2, 4, 6, 8, 10):
        means = grid[grid.n_myopic == m].groupby("lot")["price"].mean()
        ax.plot(
            lots, means.to_numpy(), "o-", color=cmap(m / 10), label=f"{m} of 10 myopic"
        )
    ax.set(
        xlabel="lot",
        ylabel="mean price",
        xticks=lots,
        title="Mean price path as the share of myopic bidders grows",
    )
    ax.legend(frameon=False, fontsize=8, ncol=2)
    fig.tight_layout()
    fig.savefig(FIGURES / "2_price_paths.png", dpi=150)


def figure_mixtures(reps: pd.DataFrame) -> None:
    grid = reps[(reps.n == 10) & (reps.k == 5) & (reps.n_truthful == 0)]
    ms = np.arange(11)
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.8))

    slope = np.array([mean_ci(grid[grid.n_myopic == m]["slope"]) for m in ms]) * 11
    axes[0].fill_between(ms, slope[:, 1], slope[:, 2], alpha=0.3, color="k")
    axes[0].plot(ms, slope[:, 0], "k.-")
    axes[0].plot(
        [0, 10], [0, -1], "x", color="C1", ms=10, mew=2, label="exact endpoints"
    )
    axes[0].set(
        xlabel="myopic bidders (of 10)",
        ylabel="slope x (n + 1)",
        title="Price decline per lot",
    )
    axes[0].legend(frameon=False)

    for rule, col in (
        ("equilibrium", "surplus_equilibrium"),
        ("myopic", "surplus_myopic"),
    ):
        rows = [
            (m, *mean_ci(grid[grid.n_myopic == m][col].dropna()))
            for m in ms
            if grid[grid.n_myopic == m][col].notna().any()
        ]
        x, mean, lo, hi = np.array(rows).T
        axes[1].fill_between(x, lo, hi, alpha=0.3, color=COLORS[rule])
        axes[1].plot(x, mean, ".-", color=COLORS[rule], label=f"{rule} bidder")
    axes[1].set(
        xlabel="myopic bidders (of 10)",
        ylabel="mean surplus per bidder",
        title="Surplus per bidder",
    )
    axes[1].legend(frameon=False)

    rev = np.array([mean_ci(grid[grid.n_myopic == m]["revenue"]) for m in ms])
    eff = np.array([mean_ci(grid[grid.n_myopic == m]["efficiency"]) for m in ms])
    axes[2].fill_between(ms, rev[:, 1], rev[:, 2], alpha=0.3, color="C2")
    axes[2].plot(ms, rev[:, 0], ".-", color="C2", label="seller revenue")
    axes[2].set(
        xlabel="myopic bidders (of 10)",
        ylabel="revenue (5 lots)",
        title="Seller and efficiency",
    )
    twin = axes[2].twinx()
    twin.fill_between(ms, eff[:, 1], eff[:, 2], alpha=0.3, color="C4")
    twin.plot(ms, eff[:, 0], ".-", color="C4", label="efficiency")
    twin.set_ylabel("efficiency (value won / top-5 value)")
    handles = (
        axes[2].get_legend_handles_labels()[0] + twin.get_legend_handles_labels()[0]
    )
    axes[2].legend(
        handles, ["seller revenue", "efficiency"], frameon=False, loc="lower center"
    )
    fig.tight_layout()
    fig.savefig(FIGURES / "3_mixtures.png", dpi=150)


def main() -> None:
    FIGURES.mkdir(exist_ok=True)
    sales = pd.read_csv(RESULTS / "sales.csv.gz")
    bidders = pd.read_csv(RESULTS / "bidders.csv.gz")
    reps = per_replication(sales, bidders)

    write_table(
        validation(sales),
        "validation.md",
        "Homogeneous markets (n = 10, k = 5) against the exact price distribution",
    )
    write_table(
        slopes_vs_theory(reps),
        "slopes.md",
        "Slope of price on lot number and total revenue, against theory",
    )
    write_table(
        price_paths(sales),
        "price_paths_n10_k5.md",
        "Mean price of each lot (n = 10, k = 5, 2,000 runs each)",
    )
    write_table(
        mixtures(reps, 10, 5),
        "mixtures_n10_k5.md",
        "Equilibrium and myopic bidders mixed (n = 10, k = 5)",
    )
    for n, k in ((6, 3), (20, 10)):
        write_table(
            mixtures(reps, n, k),
            f"mixtures_n{n}_k{k}.md",
            f"Robustness: equilibrium and myopic bidders mixed (n = {n}, k = {k})",
        )
    figure_validation(sales)
    figure_paths(sales)
    figure_mixtures(reps)
    print("tables in", RESULTS, "figures in", FIGURES)


if __name__ == "__main__":
    main()
