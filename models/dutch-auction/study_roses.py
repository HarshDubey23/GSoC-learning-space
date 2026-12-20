"""Compare adjacent price directions with Table 2 of the Aalsmeer roses paper.

See FINDINGS.md for the source, conditioning, and differences in market rules.
No individual bids or reaction times are inferred from these percentages.
"""

from pathlib import Path

import numpy as np

# Each row is a transition, starting with 1 -> 2. Percentages are rounded.
COUNTS = np.array([3777, 1953, 867, 334, 100, 27])
PERCENT = np.array(
    [[34, 20, 46], [42, 29, 29], [49, 30, 22], [47, 31, 22], [42, 38, 20], [19, 52, 30]]
)
FIELD = PERCENT / PERCENT.sum(axis=1, keepdims=True)
REPEATS = 24
SEED = 20261220


def ledger(values, delays, k, myopic=0, speed=0.5, compensate=False):
    """Batch equivalent of the continuous clock under uniform value rules."""
    n = values.shape[1]
    rows = np.arange(len(values))
    available = np.ones_like(values, dtype=bool)
    prices = []
    for j in range(k):
        targets = values * ((n - k) / (n - j))
        targets[:, :myopic] = values[:, :myopic] * ((n - j - 1) / (n - j))
        cost = speed * delays
        bids = np.minimum(1, targets + cost) if compensate else targets
        effective = np.where(available, bids - cost, -np.inf)
        winner = effective.argmax(axis=1)
        prices.append(np.maximum(0, effective[rows, winner]))
        available[rows, winner] = False
    return np.column_stack(prices)


def simulate(n=10, myopic=0, mean_delay=0.0, compensate=False):
    rng = np.random.default_rng(SEED)
    # The number still trading at j minus the number at j+1 gives exits.
    sizes = COUNTS - np.r_[COUNTS[1:], 0]
    paths = []
    for k, size in enumerate(sizes, 2):
        shape = (REPEATS * size, n)
        values = rng.random(shape)
        delays = rng.random(shape) * (2 * mean_delay)
        paths.append(ledger(values, delays, k, myopic, compensate=compensate))
    return [np.vstack([p[:, j : j + 2] for p in paths[j:]]) for j in range(len(COUNTS))]


def shares(pair, tick):
    """Round only the recorded prices. Bidders still see continuous prices."""
    observed = np.rint(pair / tick) if tick else pair
    diff = observed[:, 1] - observed[:, 0]
    return np.array([(diff < 0).mean(), (diff == 0).mean(), (diff > 0).mean()])


def fit(pairs):
    # Fit one reporting increment on the FIRST transition alone.
    ticks = np.arange(101) / 1000
    tick = min(ticks, key=lambda t: abs(shares(pairs[0], t)[1] - FIELD[0, 1]))
    return tick, np.array([shares(pair, tick) for pair in pairs])


def distance(pred):
    # Total variation, averaged over later transitions only.
    tv = np.abs(pred[1:] - FIELD[1:]).sum(axis=1) / 2
    return 100 * np.average(tv, weights=COUNTS[1:])


def triplet(row):
    return " / ".join(f"{100 * x:.1f}" for x in row)


def main():
    lines = [
        "# Aalsmeer price directions",
        "",
        "Down / unchanged / up in percent. Published percentages are normalized to sum to 100.",
        "The fitted tick uses only the first unchanged share. TV is weighted total variation",
        "in percentage points over transitions 2→3 through 6→7. Lower is closer.",
        "",
        "| Scenario | Tick | Continuous TV | Rounded TV | Common tick TV |",
        "|---|---|---|---|---|",
    ]
    details = []
    common_tick = None
    scenarios = {
        "Weber, 10": {},
        "Weber, 8": dict(n=8),
        "Weber, 20": dict(n=20),
        "5 myopic of 10": dict(myopic=5),
        "10 myopic of 10": dict(myopic=10),
        "Weber, 10, delayed": dict(mean_delay=0.2),
        "Weber, 10, compensated": dict(mean_delay=0.2, compensate=True),
    }
    for name, kwargs in scenarios.items():
        pairs = simulate(**kwargs)
        raw = np.array([shares(p, 0) for p in pairs])
        tick, pred = fit(pairs)
        if common_tick is None:
            common_tick = tick
        same = np.array([shares(pair, common_tick) for pair in pairs])
        lines.append(
            f"| {name} | {tick:.3f} | {distance(raw):.2f} | {distance(pred):.2f} | {distance(same):.2f} |"
        )
        details.extend(
            [
                "",
                f"## {name}",
                "",
                "| Transition | Field count | Field | Continuous | Rounded |",
                "|---|---|---|---|---|",
            ]
        )
        for j, count in enumerate(COUNTS):
            details.append(
                f"| {j + 1}→{j + 2} | {count} | {triplet(FIELD[j])} | "
                f"{triplet(raw[j])} | {triplet(pred[j])} |"
            )
    Path(__file__).with_name("results").joinpath("roses.md").write_text(
        "\n".join(lines + details) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    main()
