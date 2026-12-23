"""The scenario runner gives the same rows as the plain loop in experiments.py."""

import csv
from pathlib import Path

import pytest

import experiments
from sweep import sweep

CONFIGS = [
    dict(n=10, k=5, n_myopic=0, n_truthful=0),
    dict(n=6, k=3, n_myopic=3, n_truthful=0),
]
SEEDS = range(3)


def loop_rows():
    rows = {"sales": [], "bidders": []}
    for config in CONFIGS:
        for seed in SEEDS:
            model = experiments.run(config, seed)
            key = {**config, "seed": seed}
            rows["sales"] += [
                {**key, **experiments.first_round(r)} for r in model.sale_rows()
            ]
            rows["bidders"] += [
                {**key, **experiments.first_round(r)} for r in model.bidder_rows()
            ]
    return rows


def test_runner_rows_equal_the_loop_rows_in_order_and_type():
    expected = loop_rows()
    got = sweep(CONFIGS, SEEDS)
    assert got == expected
    # == treats 1 and 1.0 alike; the CSV text does not
    for name in expected:
        for a, b in zip(got[name], expected[name]):
            assert {k: type(v) for k, v in a.items()} == {
                k: type(v) for k, v in b.items()
            }


def test_worker_processes_give_the_same_rows():
    assert sweep(CONFIGS, SEEDS, workers=2) == sweep(CONFIGS, SEEDS)


def test_the_model_keeps_the_scenario_it_was_built_from():
    from mesa.experimental.scenarios import Scenario

    from model import SequentialDutchAuction

    scenario = Scenario(rng=4, scenario_id=7, replication_id=4)
    model = SequentialDutchAuction(scenario=scenario)
    assert model.scenario is scenario
    plain = SequentialDutchAuction(rng=4)
    model.run_to_end(), plain.run_to_end()
    assert model.sale_rows() == plain.sale_rows()


def test_from_dataframe_replications_keep_common_random_numbers():
    """Replication r faces the same values in every design point, as the loop's seeds do."""
    import pandas as pd
    from mesa.experimental.scenarios import Scenario

    from model import SequentialDutchAuction

    design = pd.DataFrame({"n_myopic": [0, 5, 10]})
    values = {}
    for scenario in Scenario.from_dataframe(design, rng=42, replications=3):
        model = SequentialDutchAuction(n_myopic=scenario.n_myopic, scenario=scenario)
        values.setdefault(scenario.replication_id, set()).add(
            tuple(b.value for b in model.bidders)
        )
    assert len(values) == 3
    assert all(len(draws) == 1 for draws in values.values())
    assert len(set().union(*values.values())) == 3  # and replications differ


@pytest.mark.parametrize("name", ["sales", "bidders"])
def test_the_first_stored_rows_come_back(name):
    """Same columns and values. sweep.py checks every row, to the last digit.

    ``tests/first_rows`` holds the first rows of the results, which are too large for git.
    """
    config = next(iter(experiments.configurations()))
    rows = [
        {**config, "seed": seed, **experiments.first_round(row)}
        for seed in range(20)
        for row in getattr(experiments.run(config, seed), f"{name[:-1]}_rows")()
    ]
    path = Path(__file__).parent / "first_rows" / f"{name}.csv"
    with path.open(newline="") as file:
        for row, stored in zip(rows, csv.DictReader(file), strict=True):
            assert list(row) == list(stored)
            for key, value in row.items():
                if isinstance(value, float):
                    assert value == pytest.approx(float(stored[key]), abs=1e-12)
                else:  # csv writes None as an empty cell
                    assert ("" if value is None else str(value)) == stored[key]
