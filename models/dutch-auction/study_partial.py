"""Correcting only part of the delay: revenue and efficiency. Run with python study_partial.py.

Same markets as study_timing.py (seeds 0 to 1999, ten bidders, five lots, Weber rule,
delays uniform on [0, 0.4]), so the share 0 and share 1 revenue columns repeat its table.
"""

from pathlib import Path

import numpy as np

from analysis import mean_ci
from model import SequentialDutchAuction
from study_delays import ratio_ci

RUNS = 2000
SPEEDS = (0.2, 0.5, 1.0, 2.0)
SHARES = (0.0, 0.5, 1.0)
K = 5


def simulate(seed, speed, share=None):
    timing = {} if share is None else {"timing": "compensate", "compensation": share}
    delay = 0.0 if share is None else 0.2
    model = SequentialDutchAuction(
        n_lots=K, rng=seed, clock_speed=speed, mean_delay=delay, **timing
    )
    model.run_to_end()
    return model


def efficiency(model):
    top = sorted((b.value for b in model.bidders), reverse=True)[:K]
    return sum(s.value for s in model.sales) / sum(top)


def interval(x, digits=5, scale=1.0):
    m, lo, hi = (scale * v for v in mean_ci(x))
    return f"{m:.{digits}f} [{lo:.{digits}f}, {hi:.{digits}f}]"


def main():
    rows, eff = [], {}
    left_out = {
        share: [0, 0, []] for share in (0.5, 1.0)
    }  # bidders, capped, value lost
    for speed in SPEEDS:
        rev, effl = {c: [] for c in SHARES}, {c: [] for c in SHARES}
        for seed in range(RUNS):
            base = simulate(seed, speed)
            base_rev, base_eff = sum(s.price for s in base.sales), efficiency(base)
            for c in SHARES:
                m = simulate(seed, speed, c)
                rev[c].append(base_rev - sum(s.price for s in m.sales))
                effl[c].append(base_eff - efficiency(m))
                if speed == 2.0 and c in left_out:
                    top = sorted(m.bidders, key=lambda b: -b.value)[:K]
                    won = {s.winner for s in m.sales}
                    out = [b for b in top if b.unique_id not in won]
                    if out:
                        lost = sum(b.value for b in top) - sum(s.value for s in m.sales)
                        left_out[c][0] += len(out)
                        left_out[c][1] += sum(
                            any(b.stop_price(lot) >= 1 for lot in range(1, K + 1))
                            for b in out
                        )
                        left_out[c][2].append(lost)
        for c in SHARES:
            rows.append(
                f"| {speed} | {c} | {interval(rev[c])} | {interval(effl[c], 2, 100)} |"
            )
        eff[speed] = {c: np.array(effl[c]) for c in SHARES}

    ratio = ratio_ci(eff[0.2][0.5], eff[0.2][0.0])
    cap = [
        f"| {c} | {len(v[2])} | {np.mean(v[2]):.3f} | {v[1] / v[0]:.3f} |"
        for c, v in left_out.items()
    ]
    text = "\n".join(
        [
            "# Correcting part of the delay",
            "",
            "Every bidder decides `share x speed x delay` above its target. Ten bidders,",
            "uniform values, Weber rule, delays uniform on [0, 0.4], seeds 0 through 1999.",
            "Losses are against the same market without delay; 95% t intervals.",
            "Efficiency loss is the share of the best possible surplus lost, in percent.",
            "",
            "| Speed | Share | Revenue loss | Efficiency loss (%) |",
            "|---|---|---|---|",
            *rows,
            "",
            f"At speed 0.2, efficiency loss with share 0.5 / share 0: {ratio}"
            " (square law: 0.25).",
            "",
            "## Speed 2: top-five bidders who get no lot",
            "",
            "| Share | Markets | Mean value lost there | Share of them who hit the opening price |",
            "|---|---|---|---|",
            *cap,
            "",
        ]
    )
    Path(__file__).with_name("results").joinpath("partial_compensation.md").write_text(
        text, encoding="utf-8", newline="\n"
    )
    print(text)


if __name__ == "__main__":
    main()
