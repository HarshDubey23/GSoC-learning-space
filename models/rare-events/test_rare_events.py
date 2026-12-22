"""Check the estimates against the exact chance, and what a saved run does."""

import pickle
import random

import pytest

from rare_events import by_saving, by_waiting, continue_run, exact, outbreak


def states(model):
    return [(agent.unique_id, agent.state) for agent in model.agents]


def test_one_patient_alone_recovers_at_the_known_rate():
    # Each day: a check (0.4) and then a recovery (0.3), so 0.88 stays infected.
    alive = exact(outbreak(num_nodes=1), 30)
    assert alive == pytest.approx([0.88**day for day in range(31)])


@pytest.mark.parametrize("seed", [1, 2])
def test_both_estimates_agree_with_the_exact_chance(seed):
    start = outbreak(num_nodes=5, seed=seed)
    chances = exact(start, 30)[::10]
    # With this many runs, 25% is at least three standard errors at day 30.
    waiting = by_waiting(start, 30, 1000, seed=1)
    saving = by_saving(start, 30, 800, seed=1)
    assert waiting == pytest.approx(chances, rel=0.25)
    assert saving == pytest.approx(chances, rel=0.25)


def test_a_loaded_run_goes_on_exactly_like_the_one_that_was_saved():
    model = outbreak()
    model.run_for(5)
    loaded = pickle.loads(pickle.dumps(model))
    for _ in range(20):
        model.run_for(1)
        loaded.run_for(1)
        assert states(loaded) == states(model)
    assert loaded.random.getstate() == model.random.getstate()


def test_runs_from_one_saved_model_have_different_futures():
    model = outbreak()
    model.run_for(5)
    saved, before = pickle.dumps(model), states(model)
    rng = random.Random(1)
    ends = [continue_run(saved, 15, rng) for _ in range(20)]
    assert len({tuple(states(end)) for end in ends}) > 10
    assert states(model) == before and model.time == 5


def test_the_chance_is_zero_once_no_run_is_left():
    start = outbreak(num_nodes=1)
    chances = by_saving(start, 1000, 2, seed=1)
    assert len(chances) == 101
    assert chances[-1] == 0
