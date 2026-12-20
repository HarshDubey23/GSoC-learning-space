"""Run the main experiment through Mesa's scenario runner instead of a loop.

    python sweep.py [workers]

Same configurations and seeds as ``experiments.py``: one ``Scenario`` per configuration
and seed, with ``scenario_id`` the configuration and ``replication_id`` the seed. The rows
are rebuilt in the same order and hashed; the hashes must equal ``results/checksums.txt``.
The seeds are set by hand only to match the stored results: ``Scenario.from_dataframe``
with ``replications`` also gives replication r the same values in every design point.
"""

from __future__ import annotations

import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd
from mesa.experimental.scenarios import RunConfiguration, Scenario, run_scenarios
from mesa.experimental.scenarios.store import InMemoryStore, RunId

import experiments
from model import SequentialDutchAuction


class AuctionRun(RunConfiguration):
    """Build the model from a scenario, run it until every lot is sold, return its rows."""

    def instantiate_model(self, scenario: Scenario) -> SequentialDutchAuction:
        return SequentialDutchAuction(
            n_bidders=scenario.n,
            n_lots=scenario.k,
            n_myopic=scenario.n_myopic,
            n_truthful=scenario.n_truthful,
            scenario=scenario,
        )

    def run_model(self, model: SequentialDutchAuction) -> None:
        model.run_to_end()  # the model stops itself; ``until`` is not used

    def extract_output(self, model: SequentialDutchAuction) -> dict[str, pd.DataFrame]:
        # object dtype keeps ints as ints and None as None, so the CSV text is unchanged
        return {
            "sales": pd.DataFrame(model.sale_rows(), dtype=object),
            "bidders": pd.DataFrame(model.bidder_rows(), dtype=object),
        }


def scenarios(configs: list[dict], seeds: range) -> list[Scenario]:
    return [
        Scenario(rng=seed, scenario_id=i, replication_id=seed, **config)
        for i, config in enumerate(configs)
        for seed in seeds
    ]


def sweep(configs: list[dict], seeds: range, workers: int = 0) -> dict[str, list[dict]]:
    """Run every configuration and seed; return the rows as ``experiments.main`` builds them."""
    runs = scenarios(configs, seeds)
    store = InMemoryStore()
    config = AuctionRun(SequentialDutchAuction, until=1)
    if workers:
        with ProcessPoolExecutor(workers) as executor:
            run_scenarios(runs, config, executor=executor, store=store, progress=False)
    else:
        run_scenarios(runs, config, store=store, progress=False)
    if store.failed():
        raise RuntimeError(f"{len(store.failed())} runs failed: {store.failed()}")
    rows = {"sales": [], "bidders": []}
    for run in runs:
        output = store.retrieve_output(RunId(run.scenario_id, run.replication_id))
        key = {**configs[run.scenario_id], "seed": run.replication_id}
        for name, frame in output.items():
            rows[name] += [
                {**key, **experiments.first_round(row)}
                for row in frame.to_dict("records")
            ]
    return rows


def main() -> None:
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    start = time.perf_counter()
    rows = sweep(experiments.configurations(), range(experiments.REPLICATIONS), workers)
    seconds = time.perf_counter() - start
    with tempfile.TemporaryDirectory() as tmp:
        sums = {
            f"{name}.csv.gz": experiments.write(Path(tmp) / name, rows[name])
            for name in ("sales", "bidders")
        }
    expected = dict(
        reversed(line.split("  "))
        for line in (experiments.RESULTS / "checksums.txt").read_text().splitlines()
    )
    for name, digest in sums.items():
        print(name, "matches" if digest == expected[name] else "DIFFERS", digest)
    print(f"{seconds:.0f} s with {workers or 'no'} worker processes")
    if sums != expected:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
