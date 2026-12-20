"""The imitation rule of adaptation.py."""

import numpy as np
import pytest

from adaptation import expected_change, revise, trajectory

SURPLUS = np.array([0.0, 0.31, 0.05, 0.0, 0.12, 0.0, 0.44, 0.0, 0.0, 0.02])


@pytest.mark.parametrize("seed", range(20))
def test_a_bidder_only_copies_someone_who_earned_more(seed):
    myopic = np.arange(10) < 4
    rng = np.random.default_rng(seed)
    after = revise(myopic, SURPLUS, rng)
    for i in np.flatnonzero(after != myopic):
        # whoever changed must have copied a bidder of the other rule with more surplus
        others = np.flatnonzero((myopic != myopic[i]) & (SURPLUS > SURPLUS[i]))
        assert len(others) > 0


@pytest.mark.parametrize("m", [1, 4, 9])
def test_the_mean_change_matches_the_exact_formula(m):
    myopic = np.arange(10) < m
    rng = np.random.default_rng(m)
    changes = np.array([revise(myopic, SURPLUS, rng).sum() - m for _ in range(100_000)])
    se = changes.std(ddof=1) / np.sqrt(len(changes))
    assert abs(changes.mean() - expected_change(myopic, SURPLUS)) < 4 * se


def test_nothing_changes_when_everybody_has_the_same_rule():
    for myopic in (np.zeros(10, bool), np.ones(10, bool)):
        assert expected_change(myopic, SURPLUS) == 0.0
        assert (revise(myopic, SURPLUS, np.random.default_rng(0)) == myopic).all()


def test_a_population_run_is_reproducible():
    assert trajectory(5, run=3, days=6) == trajectory(5, run=3, days=6)
