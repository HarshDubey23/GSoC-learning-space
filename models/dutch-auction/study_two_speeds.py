"""Does a clock that slows down lose less to reaction delays than one speed that takes
the same time? Run with python study_two_speeds.py."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from model import SequentialDutchAuction
from study_timing import interval, market

RUNS = 1000
FAST, SLOW = 2.0, 0.1
CHANGES = (0.4, 0.5, 0.6, 0.7)


def run(seed, delay=0.2, **clock):
    model = SequentialDutchAuction(rng=seed, mean_delay=delay, **clock)
    model.run_to_end()
    time = np.mean([s.sold_at - s.opened_at for s in model.sales])
    return market(model)[0], sum(s.value for s in model.sales), time


def batch(clock):
    return np.array([run(seed, **clock) for seed in range(RUNS)])


def main():
    split = [{"clock_speed": FAST, "slow_from": c, "slow_speed": SLOW} for c in CHANGES]
    with ProcessPoolExecutor(4) as pool:
        ideal, *slowing = pool.map(batch, [{"clock_speed": 1.0, "delay": 0}, *split])
        # At speed 1 and no delay a lot takes 1 - price, so at speed s about
        # (1 - price) / s plus the winner's delay. Two passes match the mean time.
        fall = ideal[:, 2].mean()
        speeds = [fall / x[:, 2].mean() for x in slowing]
        steady = list(pool.map(batch, [{"clock_speed": s} for s in speeds]))
        speeds = [
            1 / (1 / s + (x[:, 2].mean() - y[:, 2].mean()) / fall)
            for s, x, y in zip(speeds, slowing, steady)
        ]
        steady = list(pool.map(batch, [{"clock_speed": s} for s in speeds]))
    lines = [
        "# One speed or two, in the same time",
        "",
        "10 equilibrium bidders, 5 lots, uniform values, delays uniform on [0, 0.4],",
        f"seeds 0 through {RUNS - 1}. The two-speed clock falls at {FAST}, then at {SLOW}",
        "from the given price on. The one-speed clock is set to take the same mean time per",
        "lot. Losses are per market, relative to the same market without delays, with",
        "paired 95% t intervals.",
        "",
        "| Slows at | Time per lot, two / one | One speed | Revenue loss, two speeds | "
        "Revenue loss, one speed | Efficiency loss, two speeds | Efficiency loss, one speed |",
        "|---|---|---|---|---|---|---|",
    ]
    for change, speed, two, one in zip(CHANGES, speeds, slowing, steady):
        cells = [interval(ideal[:, i] - x[:, i]) for i in (0, 1) for x in (two, one)]
        lines.append(
            f"| {change} | {two[:, 2].mean():.3f} / {one[:, 2].mean():.3f} | "
            f"{speed:.3f} | {' | '.join(cells)} |"
        )
    Path(__file__).with_name("results").joinpath("two_speeds.md").write_text(
        "\n".join(lines) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    main()
