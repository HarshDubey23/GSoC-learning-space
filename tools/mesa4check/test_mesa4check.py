"""Each old way is listed once, on the right line, and new code isn't listed."""

import pytest
from mesa4check import check

MODEL = "from mesa import Agent, Model\nclass M(Model):\n    def __init__(self, seed=None):\n"
OLD = {
    "Model(seed=...)": MODEL + "        super().__init__(seed=seed)",
    "model.running = False": MODEL + "        self.running = False",
    "model.running": MODEL + "        while self.running: pass",
    "model.steps": MODEL + "        print(self.steps)",
    "model.time = ...": MODEL + "        self.time += 1",
    "model.step()": MODEL
    + "        pass\nmodel = M()\nfor _ in range(9): model.step()",
    "run_model()": MODEL + "        pass\nmodel = M()\nmodel.run_model()",
    "mesa.space.MultiGrid": "from mesa.space import MultiGrid",
    "mesa.batch_run": "import mesa\nmesa.batch_run(None, {})",
    "mesa.experimental.devs.ABMSimulator": "from mesa.experimental.devs import ABMSimulator",
    "mesa.visualization.make_space_component": "from mesa.visualization import make_space_component",
    "mesa.discrete_space.PropertyLayer": "from mesa.discrete_space import PropertyLayer",
    "portrayal dict": "import mesa\ndef draw(agent):\n    return {'color': 'red'}\nrenderer.setup_agents(draw)",
    "setup_propertylayer": "import mesa\nrenderer.setup_propertylayer(None)",
    "capacity=inf": "import math, mesa\ngrid = Grid((3, 3), capacity=math.inf)",
    "position[...] = ...": "import mesa\nagent.position[0] += 1",
    "move(direction)": "from mesa.discrete_space import Grid2DMovingAgent\nclass A(Grid2DMovingAgent): pass\na.move('north')",
    "EventGenerator.stop()": "import mesa\ne = model.schedule_recurring(f, s)\ne.stop()",
    "ContinuousSpaceAgent(space, model)": "from mesa.experimental.continuous_space import ContinuousSpaceAgent\nclass A(ContinuousSpaceAgent):\n    def __init__(self, model, space):\n        super().__init__(space, model)",
}
NEW = {
    "a model for 4.0": MODEL
    + "        super().__init__(rng=seed)\n        self.running = True\n        self.agents.shuffle_do('step')\n    def step(self):\n        super().step()\n        if self.time > 3: self.stop()\nmodel = M()\nmodel.run_for(1)",
    "steps and run_model of its own": MODEL
    + "        self.steps = 0\n    def run_model(self): print(self.steps)\nmodel = M()\nmodel.run_model()",
    "a class that isn't a model": "import mesa\nclass Timer:\n    def go(self):\n        self.running = False\n        print(self.steps)",
    "a dict that isn't a portrayal": "import mesa\ndef summary(agent):\n    return {'color': 'red'}",
}


@pytest.mark.parametrize("what", OLD)
def test_old_code_is_listed(what):
    """The change is found once, on the last line that has it."""
    found = check({"a.py": OLD[what]})["a.py"]
    assert [f[1] for f in found] == [what]
    line = OLD[what].splitlines()[found[0][0] - 1]
    assert what.split("(")[0].split(".")[-1].split("[")[0].split(" ")[0].split("=")[
        0
    ] in line or what in (
        "portrayal dict",
        "ContinuousSpaceAgent(space, model)",
        "Model(seed=...)",
    )


@pytest.mark.parametrize("name", NEW)
def test_new_code_is_not_listed(name):
    """Code that works in Mesa 4.0 gives nothing."""
    assert check({"a.py": NEW[name]}) == {"a.py": []}


def test_a_model_in_another_file():
    """A class that inherits from a model in another file is a model too."""
    base = "from mesa import Model\nclass Base(Model): pass"
    child = "from base import Base\nclass Child(Base):\n    def step(self):\n        self.running = False"
    assert [f[1] for f in check({"base.py": base, "child.py": child})["child.py"]] == [
        "model.running = False"
    ]
