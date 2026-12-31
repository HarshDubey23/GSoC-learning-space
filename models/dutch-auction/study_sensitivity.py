"""Which assumption decides the result? Sobol indices of the auction, over five inputs.

    python study_sensitivity.py [workers]

SciPy picks the design points, Mesa's ``run_scenarios`` runs them. Every design point is
played in the same markets (the same seeds), so an index is about the mean result in those
markets, and a second set of seeds shows how much that choice matters.

Clock speed and delay are one input here. A press lands ``speed x delay`` below the
decision, and nothing else in the model depends on either of them except the sale times
(``tests/test_sensitivity.py``).
"""

from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pyarrow as pa
from mesa.experimental.scenarios import RunConfiguration, run_scenarios
from mesa.experimental.scenarios.scenario import Scenario
from mesa.experimental.scenarios.store import InMemoryStore, RunId
from scipy.stats import randint, sobol_indices, uniform

from model import SequentialDutchAuction
from valuations import VALUATIONS

LOTS = 5
POINTS = 512  # base sample, so 7 x 512 design points
SEEDS = (range(20), range(1000, 1020))
SHAPES = tuple(VALUATIONS)
INPUTS = {
    "bidders": randint(8, 21),
    "share myopic": uniform(0, 1),
    "price drop": uniform(0, 0.4),  # while an average bidder reacts
    "correction": uniform(0, 1),
    "shape of values": randint(0, len(SHAPES)),
}
OUTPUTS = ("mean price", "price trend", "surplus lost")


class MarketRun(RunConfiguration):
    """One market: the three outputs as a table with one row."""

    def instantiate_model(self, scenario: Scenario) -> SequentialDutchAuction:
        n = int(scenario.bidders)
        return SequentialDutchAuction(
            n_bidders=n,
            n_lots=LOTS,
            n_myopic=round(scenario.share_myopic * n),
            clock_speed=1.0,
            mean_delay=scenario.price_drop,
            timing="compensate",
            compensation=scenario.correction,
            valuation=SHAPES[int(scenario.shape_of_values)],
            scenario=scenario,
        )

    def run_model(self, model: SequentialDutchAuction) -> None:
        model.run_to_end()

    def extract_output(self, model: SequentialDutchAuction) -> dict[str, pa.Table]:
        prices = [sale.price for sale in model.sales]
        best = sorted((b.value for b in model.bidders), reverse=True)[:LOTS]
        row = (
            np.mean(prices),
            np.polyfit(range(LOTS), prices, 1)[0],
            1 - sum(sale.value for sale in model.sales) / sum(best),
        )
        return {"market": pa.table([[value] for value in row], names=OUTPUTS)}


def evaluate(points: np.ndarray, seeds: range, executor=None) -> np.ndarray:
    """Mean outputs over ``seeds``, for one design point per column of ``points``."""
    columns = [name.replace(" ", "_") for name in INPUTS]
    scenarios = [
        Scenario(rng=seed, scenario_id=i, replication_id=seed, **dict(zip(columns, x)))
        for i, x in enumerate(points.T.tolist())
        for seed in seeds
    ]
    store = InMemoryStore()
    config = MarketRun(SequentialDutchAuction, until=1)
    run_scenarios(scenarios, config, executor=executor, store=store, progress=False)
    if len(store.succeeded()) != len(scenarios):
        raise RuntimeError(f"{len(store.failed())} runs failed: {store.failed()}")
    rows = [
        store.retrieve_output(RunId(s.scenario_id, s.replication_id))["market"].iloc[0]
        for s in scenarios
    ]
    return np.array(rows, float).reshape(points.shape[1], len(seeds), -1).mean(1).T


def study(seeds: range, executor) -> tuple[dict, np.ndarray]:
    """Sobol indices as ``{output: rows}``, and the outputs at the first sample."""
    outputs = []

    def func(points):
        outputs.append(evaluate(points, seeds, executor))
        return outputs[-1].copy()  # SciPy centres it in place

    result = sobol_indices(
        func=func, n=POINTS, dists=list(INPUTS.values()), rng=np.random.default_rng(1)
    )
    np.random.seed(1)  # bootstrap() takes no rng, it uses NumPy's global one
    spread = result.bootstrap(confidence_level=0.95, n_resamples=999)
    first, total = spread.first_order, spread.total_order
    table = {
        output: [
            (
                name,
                (
                    result.first_order[i, j],
                    *(ci[i, j] for ci in first.confidence_interval),
                ),
                (
                    result.total_order[i, j],
                    *(ci[i, j] for ci in total.confidence_interval),
                ),
            )
            for j, name in enumerate(INPUTS)
        ]
        for i, output in enumerate(OUTPUTS)
    }
    return table, outputs[0]


def draw(table: dict, path: Path) -> None:
    """The total indices with their intervals, one panel per output."""
    fig, axes = plt.subplots(1, len(table), figsize=(11, 3), sharex=True, sharey=True)
    for ax, (output, rows) in zip(axes, table.items()):
        total = np.array([total for _, _, total in rows])
        y = np.arange(len(rows))[::-1]
        ax.hlines(y, total[:, 1], total[:, 2], color="#257de0", lw=2, alpha=0.4)
        ax.plot(total[:, 0], y, "o", color="#257de0", ms=8, clip_on=False)
        ax.set_yticks(y, [name for name, _, _ in rows])
        ax.set_title(output, loc="left", fontsize=11, color="#191919")
        ax.tick_params(length=0, colors="#191919")
        ax.grid(axis="x", color="#e4e4e4", lw=0.8)
        ax.set_axisbelow(True)
        ax.spines[:].set_visible(False)
        ax.set_xlim(0, 1)
    fig.supxlabel("share of the variance this input is involved in", fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=150)


def main() -> None:
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    with ProcessPoolExecutor(workers) as executor:
        (table, sample), (again, _) = (study(seeds, executor) for seeds in SEEDS)

    def cell(index):
        return "{:.2f} [{:.2f}, {:.2f}]".format(*index)

    lines = [
        "# Which assumption decides the result?",
        "",
        f"Sobol indices from {POINTS * (len(INPUTS) + 2):,} design points, each the mean of",
        f"the same {len(SEEDS[0])} markets, with five lots. *Alone* is the share of the variance",
        "that goes away if only this input is known. *In total* also counts what it does",
        "together with the others. 95% bootstrap intervals. The last column repeats the",
        f"study in {len(SEEDS[1])} other markets.",
    ]
    for output, values in zip(OUTPUTS, sample):
        low, high = np.quantile(values, (0.05, 0.95))
        lines += [
            "",
            f"## {output.capitalize()}",
            "",
            f"90% of the design points lie between {low:.3f} and {high:.3f}.",
            "",
            "| Input | Alone | In total | In total, other markets |",
            "|---|---|---|---|",
        ]
        rows = zip(table[output], again[output])
        for (name, alone, total), (_, _, other) in sorted(
            rows, key=lambda row: -row[0][2][0]
        ):
            lines.append(f"| {name} | {cell(alone)} | {cell(total)} | {other[0]:.2f} |")
    text = "\n".join([*lines, ""])
    Path(__file__).with_name("results").joinpath("sensitivity.md").write_text(
        text, encoding="utf-8", newline="\n"
    )
    draw(table, Path(__file__).with_name("figures") / "9_sensitivity.png")
    print(text)


if __name__ == "__main__":
    main()
