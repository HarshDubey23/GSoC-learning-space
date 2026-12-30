"""Try the idea of mesa/mesa#5392: a page gets a `RunConfiguration`, a scenario, and controls.

`scenario_page` is that idea as a small function around the current `SolaraViz`. The rest
compares it with the page that an app has now. It moves each control on both pages,
presses Reset, runs the two new models, and compares every agent and both random
number generators.

    python scenario_controls.py                       # the example apps with a scenario
    python scenario_controls.py my_app --steps 100    # another app, by the name of its module

Tested with main of Mesa on 30 December 2026 (800b1a9d).
"""

import argparse
import functools
import importlib
import inspect
from unittest import mock

import ipyvuetify as vw
import mesa
import mesa.visualization
import solara
from mesa.experimental.scenarios import RunConfiguration
from mesa.experimental.scenarios.runner import _copy_with_own_rng
from mesa.visualization import Slider, SolaraViz, solara_viz

APPS = [
    f"mesa.examples.{name}.app"
    for name in (
        "advanced.alliance_formation",
        "advanced.epstein_civil_violence",
        "advanced.pd_grid",
        "advanced.sugarscape_g1mt",
        "advanced.wolf_sheep",
        "basic.boid_flockers",
        "basic.boltzmann_wealth_model",
        "basic.schelling",
    )
]


def with_changes(scenario, changes):
    """Return a scenario with other values, and the same random numbers unless `rng` changes."""
    if not changes:
        return scenario  # also keeps the id of a replication
    changes = dict(changes)
    rng = changes.pop("rng", scenario.rng)
    # What Reset uses now. It calculates fields with init=False again.
    return type(scenario)._create_from({**dict(scenario), **changes}, rng=rng)


def scenario_page(config, scenario, controls, **kwargs):
    """Return a page that starts from a scenario.

    Args:
        config: a `RunConfiguration`, which knows how to make the model from a scenario.
        scenario: the values at the start.
        controls: for a field, a function that makes its control from the start value.
        kwargs: for `SolaraViz`.
    """
    start = {**dict(scenario), "rng": scenario.seed_sequence.entropy}

    def create(**values):
        changes = {name: v for name, v in values.items() if v != start[name]}
        # A copy, as in an experiment, because a model can draw from `scenario.rng`
        return config.instantiate_model(
            _copy_with_own_rng(with_changes(scenario, changes))
        )

    params = {name: control(start[name]) for name, control in controls.items()}
    return SolaraViz(create, model_params=params, **kwargs)


@functools.cache  # an app only makes its page when it is imported
def read_app(name):
    """Return the model and the parameters that an app gives to its page."""
    pages = []

    def page(model, renderer=None, components=None, **kwargs):
        pages.append((model, kwargs["model_params"]))

    with (
        mock.patch.object(mesa.visualization, "SolaraViz", page),
        mock.patch.object(solara_viz, "SolaraViz", page),
    ):
        importlib.import_module(name)
    return pages[0]


def option(control, name):
    """Return an option of a control, which is a Slider or a dictionary."""
    if isinstance(control, Slider):
        return getattr(control, name, None)
    return control.get(name)


def other_value(control):
    """Return a value that a control can have, but doesn't start with."""
    value = option(control, "value")
    if option(control, "max") is not None:
        top = option(control, "max")
        return top if value != top else option(control, "min")
    if option(control, "values"):
        return next(v for v in option(control, "values") if v != value)
    return not value if isinstance(value, bool) else 7


def with_start(control):
    """Return a function that makes the same control with another start value."""
    if isinstance(control, Slider):
        return lambda v: Slider(
            control.label, v, control.min, control.max, control.step
        )
    return lambda v: {**control, "value": v}


def state(model):
    """Return everything that has to be the same in two runs."""
    agents = [
        (
            agent.unique_id,
            getattr(getattr(agent, "cell", None), "coordinate", None),
            {k: v for k, v in vars(agent).items() if isinstance(v, int | float | str)},
        )
        for agent in model.agents
    ]
    generators = model.random.getstate(), model.rng.bit_generator.state
    return repr((model.time, dict(model.scenario), agents, generators))


def run_after_reset(page, model_class, label, value, steps):
    """Move a control on a page, press Reset, and return the new model after some steps."""
    models = []
    init = model_class.__init__

    def record(self, *args, **kwargs):
        init(self, *args, **kwargs)
        models.append(self)

    record.__signature__ = inspect.signature(init)
    # Without a browser there is no sidebar
    column = mock.patch.object(solara, "Sidebar", solara.Column)
    with mock.patch.object(model_class, "__init__", record), column:
        _, rc = solara.render(page, handle_error=False)
        if label is not None:
            kinds = (vw.Slider, vw.Select, vw.Checkbox, vw.TextField)
            [widget] = [
                w for kind in kinds for w in rc.find(kind).widgets if w.label == label
            ]
            widget.v_model = str(value) if isinstance(widget, vw.TextField) else value
            if isinstance(widget, vw.TextField):
                widget.fire_event("focusout", None)
        rc.find(vw.Btn, children=["Reset"]).widget.click()
        rc.close()
    models[-1].run_for(steps)
    return models[-1]


def compare(name, steps):
    """Compare both pages of an app. Return the number of controls and what differs."""
    model, params = read_app(name)
    fixed = {k: v for k, v in params.items() if solara_viz.check_param_is_fixed(v)}
    controls = {k: v for k, v in params.items() if k not in fixed}
    if not isinstance(model, mesa.Model):
        first = model(**solara_viz._start_values(params))
    else:
        first = model
    model_class, scenario = type(first), first.scenario
    # Arguments of the model that aren't in the scenario, such as a width
    extra = {k: v for k, v in fixed.items() if k not in dict(scenario)}

    config = RunConfiguration(model_class, until=steps, model_kwargs=extra)

    def new_page():
        return scenario_page(
            config, scenario, {k: with_start(v) for k, v in controls.items()}
        )

    different = []
    for field, control in [(None, None), *controls.items()]:
        label = value = None
        if field is not None:
            label, value = option(control, "label") or field, other_value(control)
        now, new = (
            run_after_reset(page, model_class, label, value, steps)
            for page in (SolaraViz(model, model_params=params), new_page())
        )
        used = dict(new.scenario) | {"rng": new.scenario.seed_sequence.entropy}
        if state(now) != state(new) or (field and used[field] != value):
            different.append(field or "only Reset")
    return len(controls), different


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("apps", nargs="*", default=APPS)
    parser.add_argument("--steps", type=int, default=3)
    args = parser.parse_args()
    for app in args.apps:
        count, different = compare(app, args.steps)
        print(f"{app}: {count} controls, different: {different or 'none'}", flush=True)
