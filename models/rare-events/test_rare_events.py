"""Check the estimates against the exact chance, and what a saved run does."""

import json
import pickle
import random
from pathlib import Path

import pytest
from rare_events import (
    Outbreak,
    by_saving,
    by_waiting,
    continue_run,
    exact,
    exact_ill_for,
)

RING = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 4), (0, 2)]
STAR = [(0, 1), (0, 2), (0, 3), (0, 4)]


def states(model):
    return [(agent.unique_id, agent.state) for agent in model.agents]


def test_one_patient_alone_recovers_at_the_known_rate():
    # Each day: a check (0.4) and then a recovery (0.3), so 0.88 stays infected.
    alive, ill = exact(Outbreak([], patient=0), 30)
    assert alive == pytest.approx([0.88**day for day in range(31)])
    assert ill == pytest.approx(alive)


def test_the_stored_exact_chances_belong_to_this_model():
    # They didn't when the network came from a seed, and Mesa was updated.
    stored = json.loads(Path(__file__).with_name("results.json").read_text())["exact"]
    assert exact(Outbreak(), 10)[0][::10] == pytest.approx(stored[:2], rel=1e-9)


@pytest.mark.parametrize("links", [RING, STAR])
def test_both_estimates_agree_with_the_exact_chance(links):
    start = Outbreak(links, patient=0)
    chances = exact(start, 30)[0][::10]
    # With this many runs, 25% is at least three standard errors at day 30.
    waiting = by_waiting(start, 30, 1000, seed=1)
    saving, _ = by_saving(start, 30, 800, seed=1)
    assert waiting == pytest.approx(chances, rel=0.25)
    assert saving == pytest.approx(chances, rel=0.25)


@pytest.mark.parametrize("links", [RING, STAR])
def test_how_long_people_have_been_ill(links):
    start = Outbreak(links, patient=0)
    share = exact_ill_for(exact(start, 12)[1])
    rng, saved = random.Random(1), pickle.dumps(start)
    runs = [continue_run(saved, 12, rng) for _ in range(1500)]
    days = [
        12 - a.ill_since for run in runs for a in run.agents if a.ill_since is not None
    ]
    seen = [sum(d >= least for d in days) / len(days) for least in range(13)]
    assert seen == pytest.approx(share, abs=0.05)


def test_nobody_is_ill_for_longer_than_the_limit():
    start = Outbreak([], patient=0, longest=5)
    chances = by_waiting(start, 6, 2000, seed=1, every=1)
    assert chances[:5] == pytest.approx([0.88**day for day in range(5)], abs=0.04)
    assert chances[5:] == [0, 0]
    with pytest.raises(ValueError, match="no limit"):
        exact(start, 6)


def test_a_loaded_run_goes_on_exactly_like_the_one_that_was_saved():
    model = Outbreak()
    model.run_for(5)
    loaded = pickle.loads(pickle.dumps(model))
    for _ in range(20):
        model.run_for(1)
        loaded.run_for(1)
        assert states(loaded) == states(model)
    assert loaded.random.getstate() == model.random.getstate()


def test_runs_from_one_saved_model_have_different_futures():
    model = Outbreak()
    model.run_for(5)
    saved, before = pickle.dumps(model), states(model)
    rng = random.Random(1)
    ends = [continue_run(saved, 15, rng) for _ in range(20)]
    assert len({tuple(states(end)) for end in ends}) > 10
    assert states(model) == before and model.time == 5


def test_the_chance_is_zero_once_no_run_is_left():
    chances, saved = by_saving(Outbreak([], patient=0), 1000, 2, seed=1)
    assert len(chances) == 101
    assert saved == []
    assert chances[-1] == 0
