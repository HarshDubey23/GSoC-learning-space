"""E2: what moves the price when some bidders are myopic? (M1-M3 in RESEARCH.md)

Each mixed market is compared with all equilibrium on the same values (bidder ``i`` has
the same value in both), so every difference is measured bidder by bidder.

    python study_mechanism.py    # about 2 minutes
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from analysis import fmt, mean_ci, write_table
from model import SequentialDutchAuction

N, K, REPS = 10, 5, 2_000
MYOPIC = [1, 5, 9]
FIGURES = Path(__file__).parent / "figures"
LOTS = np.arange(1, K + 1)
SLOPE_WEIGHTS = (LOTS - LOTS.mean()) / ((LOTS - LOTS.mean()) ** 2).sum()


def run(seed: int, n_myopic: int, record: bool = False) -> SequentialDutchAuction:
    model = SequentialDutchAuction(
        n_bidders=N, n_lots=K, n_myopic=n_myopic, record=record, rng=seed
    )
    model.run_to_end()
    return model


def switch_to_equilibrium(model: SequentialDutchAuction) -> None:
    for bidder in model.bidders:
        if bidder.strategy == "myopic":
            bidder.strategy = "equilibrium"


def outcome(model) -> list[tuple]:
    return [(s.winner, s.price) for s in model.sales]


def collect():
    lots, bidders, rewinds = [], [], []
    for m in MYOPIC:
        for seed in range(REPS):
            base, mix = run(seed, 0), run(seed, m, record=True)
            lots += [
                {
                    "m": m,
                    "seed": seed,
                    "lot": s.lot,
                    "price": s.price,
                    "myopic": s.strategy == "myopic",
                }
                for s in mix.sales
            ]
            row = {
                "m": m,
                "seed": seed,
                "out": 0.0,
                "later": 0.0,
                "gained": 0.0,
                "earlier": 0,
                "paid_myopic": 0.0,
                "paid_eq": 0.0,
            }
            for i, (b0, b1) in enumerate(zip(base.bidders, mix.bidders)):
                assert b0.value == b1.value
                if i < m:
                    row["paid_myopic"] += b1.paid - b0.paid
                    continue
                row["paid_eq"] += b1.paid - b0.paid
                if b0.lot_won and not b1.lot_won:
                    row["out"] += b0.surplus
                elif b0.lot_won and b1.lot_won:
                    row["later"] += b0.surplus - b1.surplus
                    row["earlier"] += b1.lot_won < b0.lot_won
                elif b1.lot_won:
                    row["gained"] += b1.surplus
            row["eq_loss"] = sum(
                b0.surplus - b1.surplus
                for b0, b1 in zip(base.bidders[m:], mix.bidders[m:])
            )
            bidders.append(row)
            revenue = sum(s.price for s in mix.sales)
            base_revenue = sum(s.price for s in base.sales)
            for L in range(1, K + 2):
                cf = mix if L == K + 1 else mix.rewind(L, switch_to_equilibrium)
                rewinds.append(
                    {
                        "m": m,
                        "seed": seed,
                        "switch_at": L,
                        "gain": sum(s.price for s in cf.sales) - base_revenue,
                        "full_gain": revenue - base_revenue,
                        "same_as_mixed": outcome(cf) == outcome(mix),
                        "same_as_all_equilibrium": outcome(cf) == outcome(base),
                        **{f"p{s.lot}": s.price for s in cf.sales},
                    }
                )
    return pd.DataFrame(lots), pd.DataFrame(bidders), pd.DataFrame(rewinds)


def composition(lots: pd.DataFrame) -> pd.DataFrame:
    """M1: who wins each lot, what each type pays, and a shift-share split of the slope."""
    rows = []
    for m, g in lots.groupby("m"):
        by_lot = g.groupby("lot")
        share = by_lot.myopic.mean()
        price = by_lot.price.mean()
        p_myopic = g[g.myopic].groupby("lot").price.mean().reindex(LOTS)
        p_eq = g[~g.myopic].groupby("lot").price.mean().reindex(LOTS)
        within = share.mean() * p_myopic + (1 - share.mean()) * p_eq
        total, fixed = (
            SLOPE_WEIGHTS @ price.to_numpy(),
            SLOPE_WEIGHTS @ within.to_numpy(),
        )
        for lot in LOTS:
            rows.append(
                {
                    "myopic bidders": m,
                    "lot": lot,
                    "lots won by myopic": f"{share[lot]:.3f}",
                    "mean price": f"{price[lot]:.4f}",
                    "price when myopic wins": f"{p_myopic[lot]:.4f}",
                    "price when equilibrium wins": f"{p_eq[lot]:.4f}",
                    "slope x (n+1): total / within types / composition": (
                        f"{total * (N + 1):.3f} / {fixed * (N + 1):.3f} / "
                        f"{(total - fixed) * (N + 1):.3f}"
                        if lot == 1
                        else ""
                    ),
                }
            )
    return pd.DataFrame(rows)


def crowding(bidders: pd.DataFrame) -> pd.DataFrame:
    """M2: why equilibrium bidders earn less, and who pays the seller's extra revenue."""
    rows = []
    for m, g in bidders.groupby("m"):
        per = N - m  # equilibrium bidders in the market
        rows.append(
            {
                "myopic bidders": m,
                "loss per equilibrium bidder": fmt(
                    *(np.array(mean_ci(g.eq_loss)) / per)
                ),
                "from winning no lot": fmt(*(np.array(mean_ci(g.out)) / per)),
                "from winning a later lot": fmt(*(np.array(mean_ci(g.later)) / per)),
                "from a lot it would not have won": f"{g.gained.mean():.6f} (max {g.gained.max():.6f})",
                "equilibrium bidders that won earlier": int(g.earlier.sum()),
                "extra revenue": fmt(*mean_ci(g.paid_myopic + g.paid_eq), digits=3),
                "paid by myopic": fmt(*mean_ci(g.paid_myopic), digits=3),
                "paid by equilibrium": fmt(*mean_ci(g.paid_eq), digits=3),
            }
        )
    return pd.DataFrame(rows)


def intervention(rewinds: pd.DataFrame) -> pd.DataFrame:
    """M3: myopic bidders switch to the equilibrium rule from lot L on."""
    rows = []
    for (m, L), g in rewinds.groupby(["m", "switch_at"]):
        rows.append(
            {
                "myopic bidders": m,
                "switch from lot": L if L <= K else "never",
                "extra revenue vs all equilibrium": fmt(*mean_ci(g.gain), digits=3),
                "share of the full extra": f"{g.gain.mean() / g.full_gain.mean():.3f}",
                "mean prices of lots 1-5": " ".join(
                    f"{g[f'p{lot}'].mean():.3f}" for lot in LOTS
                ),
                "runs equal to mixed": f"{g.same_as_mixed.mean():.3f}",
                "runs equal to all equilibrium": f"{g.same_as_all_equilibrium.mean():.3f}",
            }
        )
    return pd.DataFrame(rows)


def figure(lots, bidders, rewinds) -> None:
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(14, 4.2))
    for m, color in zip(MYOPIC, ("#f4a259", "#d1495b", "#8c2f39")):
        share = lots[lots.m == m].groupby("lot").myopic.mean()
        a.plot(LOTS, share, "o-", color=color, label=f"{m} myopic")
        a.axhline(m / N, color=color, ls=":", lw=0.8)
    a.set(
        xlabel="lot",
        ylabel="share of lots won by myopic bidders",
        title="Myopic bidders win early and leave",
        xticks=LOTS,
    )
    a.legend(fontsize=8)
    g = rewinds[rewinds.m == 5]
    for L in range(1, K + 2):
        path = [g[g.switch_at == L][f"p{lot}"].mean() for lot in LOTS]
        label = "never switch" if L == K + 1 else f"switch from lot {L}"
        b.plot(LOTS, path, "o-", label=label, color=plt.cm.viridis(L / (K + 1)))
    b.set(
        xlabel="lot",
        ylabel="mean price",
        xticks=LOTS,
        title="5 myopic: rewind and switch to equilibrium",
    )
    b.legend(fontsize=7)
    parts = (
        bidders.groupby("m")[["out", "later"]].mean().div(N - np.array(MYOPIC), axis=0)
    )
    c.bar([str(m) for m in MYOPIC], parts.out, color="#1b6ca8", label="wins no lot")
    c.bar(
        [str(m) for m in MYOPIC],
        parts.later,
        bottom=parts.out,
        color="#9cc5e0",
        label="wins a later lot",
    )
    c.set(
        xlabel="myopic bidders",
        ylabel="surplus lost per equilibrium bidder",
        title="Why equilibrium bidders lose",
    )
    c.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES / "5_mechanism.png", dpi=130)


def main() -> None:
    lots, bidders, rewinds = collect()
    write_table(
        composition(lots),
        "e2_composition.md",
        "M1: who wins each lot (2,000 runs per row group)",
    )
    write_table(
        crowding(bidders),
        "e2_crowding_out.md",
        "M2: where the equilibrium bidders' surplus goes",
    )
    write_table(
        intervention(rewinds),
        "e2_intervention.md",
        "M3: rewind to lot L and switch the myopic bidders to equilibrium",
    )
    figure(lots, bidders, rewinds)


if __name__ == "__main__":
    main()
