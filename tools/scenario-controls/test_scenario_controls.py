"""Tests of the page that starts from a scenario."""

import dataclasses

import numpy as np
import pytest
import scenario_controls as sc
from mesa import Model
from mesa.experimental.scenarios import Scenario
from mesa.visualization import Slider


class Town(Scenario):
    """A town with a value that follows from two others."""

    width: int = 20
    density: float = 0.5
    people: int = dataclasses.field(init=False)

    def __post_init__(self):
        """Calculate the number of people."""
        object.__setattr__(self, "people", round(self.width * self.density))


class TownModel(Model):
    """A model that only has a scenario."""

    def __init__(self, scenario=Town):
        """Create the model."""
        super().__init__(scenario=scenario)


def draws(scenario):
    """Return the first numbers of both generators of a model."""
    model = TownModel(scenario)
    return model.rng.random(3).tolist(), model.random.random()


def test_a_calculated_field_follows_the_control():
    """It can't be passed to the scenario, and has to be calculated again."""
    town = sc.with_changes(Town(rng=5), {"width": 40})
    assert (town.width, town.people) == (40, 20)


@pytest.mark.parametrize(
    "rng", [5, np.random.Generator(np.random.MT19937(5)), np.random.SeedSequence(5)]
)
def test_the_random_numbers_stay_the_same(rng):
    """They don't depend on the kind of seed that the scenario got."""
    town = Town(rng=rng)
    assert draws(sc.with_changes(town, {"width": 40})) == draws(town)
    assert draws(sc.with_changes(town, {"rng": 6})) == draws(Town(rng=6))


@pytest.mark.parametrize("with_seed_box", [False, True])
def test_reset_keeps_a_replication(with_seed_box):
    """Reset runs the same replication again, also if the page has a box for the seed."""
    town = Town(rng=5).spawn_replications(8)[6]
    controls = {"width": lambda v: Slider("Width", v, 1, 50)}
    if with_seed_box:
        controls["rng"] = lambda v: {"type": "InputText", "value": v, "label": "Seed"}

    def reset(label=None, value=None):
        page = sc.scenario_page(TownModel, town, controls)
        return sc.run_after_reset(page, TownModel, label, value, 0).scenario

    assert reset() is town
    changed = reset("Width", 30)
    assert (changed.width, changed.replication_id) == (30, -1)
    assert draws(changed) == draws(town)


def test_a_difference_is_found(monkeypatch):
    """The comparison notices a page that loses the seed or ignores a control."""
    app = "mesa.examples.basic.boltzmann_wealth_model.app"
    assert sc.compare(app, 3) == (2, [])

    def lose_the_seed(scenario, changes):
        return type(scenario)(**{**dict(scenario), **changes})

    monkeypatch.setattr(sc, "with_changes", lose_the_seed)
    assert "only Reset" in sc.compare(app, 3)[1]

    monkeypatch.setattr(sc, "with_changes", lambda scenario, changes: scenario)
    assert len(sc.compare(app, 3)[1]) == 2
