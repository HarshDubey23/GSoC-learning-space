"""Every change is found where it is, and code that works in Mesa 4.0 isn't listed."""

import json

import pytest

import mesa4check

MODEL = "from mesa import Agent, Model\nclass City(Model):\n"
GRID = "from mesa.discrete_space import CellAgent, OrthogonalMooreGrid\n"
OLD_GRID = "import mesa\ngrid = mesa.space.MultiGrid(3, 3, True)\n"
OLD_SPACE = "import mesa\nspace = mesa.space.ContinuousSpace(3, 3, True)\n"
DRAW = "from mesa.visualization import SpaceRenderer\n"

# What is listed for the last line
OLD = {
    "Model(seed=...)": MODEL
    + "    def __init__(self, seed=None):\n        super().__init__(seed=seed)",
    "model.running = False": MODEL
    + "    def step(self):\n        self.running = self.time < 3",
    "model.running": MODEL + "    pass\ncity = City()\nwhile city.running: pass",
    "model.run_model()": MODEL + "    pass\ncity = City()\ncity.run_model()",
    "model.step()": MODEL + "    pass\ncity = City()\nfor _ in range(9): city.step()",
    "model.steps": MODEL
    + "    pass\ndef report(anything: City):\n    return anything.steps",
    "model.steps = ...": MODEL + "    def __init__(self):\n        self.steps = 0",
    "model.time = ...": MODEL + "    def step(self):\n        self.time += 1",
    "model.states = ...": MODEL
    + "    def step(self):\n        self.states = ['well', 'ill']",
    "model.data_registry": MODEL + "    def step(self):\n        self.data_registry",
    "model.reset_rng()": MODEL + "    pass\nCity().reset_rng(3)",
    "model.run_for() in step()": MODEL + "    def step(self):\n        self.run_for(2)",
    "portrayal dictionary": DRAW
    + "def draw(agent):\n    look = {}\n    return look\nr.setup_agents(draw)",
    "setup_propertylayer()": DRAW + "r.setup_propertylayer(None)",
    "layout_alg": DRAW + "NetworkSpaceDrawer(space, layout_alg=None)",
    "grid.properties[...]": GRID + "grid.properties['sugar'].data",
    "layer methods": GRID + "layer.set_cells(3)",
    "capacity=inf": GRID + "OrthogonalMooreGrid((3, 3), capacity=math.inf)",
    "class of a cell": "from mesa.discrete_space import Cell\nclass Station(Cell): pass",
    "cell.position = ...": GRID + "cell.position = (1, 1)",
    "ContinuousSpaceAgent(space, model)": "from mesa.experimental.continuous_space import ContinuousSpaceAgent\n"
    "class Animal(ContinuousSpaceAgent): pass\nclass Bird(Animal):\n    def __init__(self, model, space):\n"
    "        super().__init__(space, model)",
    "EventGenerator.stop()": MODEL
    + "    pass\nrain = city.schedule_recurring(f, 3)\nrain.stop()",
    "move(direction)": "from mesa.discrete_space.cell_agent import Grid2DMovingAgent\n"
    "class Player(Grid2DMovingAgent): pass\nplayer.move('north')",
    "position[...] = ...": MODEL + "    pass\nagent.position[0] += 1",
    "cell.position": GRID + "x, y = agent.cell.position",
    "cell.connections[...]": GRID + "agent.cell.connections[(0, 1)]",
    "one generator for several models": MODEL
    + "    pass\nrng = np.random.default_rng(3)\n[City(rng=rng) for _ in range(9)]",
    "create_agents(range(...))": MODEL
    + "    pass\nAgent.create_agents(model, 3, wealth=range(3))",
    "create_agents(one list for all)": MODEL
    + "    pass\ngenes = [draw() for _ in range(3)]\nAgent.create_agents(model, n, genes=genes)",
    "agent.meta_agent": "from mesa.experimental import meta_agents\nprint(agent.meta_agent)",
    "mesa.space.NetworkGrid": "from mesa.space import NetworkGrid",
    "mesa.batch_run": "import mesa\nmesa.batch_run(City, {})",
    "mesa.experimental.devs.ABMSimulator": "from mesa.experimental.devs import ABMSimulator",
    "mesa.discrete_space.PropertyLayer": "from mesa.discrete_space import PropertyLayer",
    "make_space_component": "from mesa.visualization import make_space_component",
    "RandomActivation": "import mesa\nmesa.time.RandomActivation(model)",
    "place_agent()": OLD_GRID + "grid.place_agent(agent, (1, 1))",
    "agent.pos": OLD_GRID + "x, y = agent.pos",
    "get_heading()": OLD_SPACE + "space.get_heading(a, b)",
}
NEW = {
    "a model for 4.0": MODEL
    + "    def __init__(self, rng=None):\n        super().__init__(rng=rng)\n        self.running = True\n"
    "    def step(self):\n        super().step()\n        self.agents.shuffle_do('step')\n"
    "        if self.time > 3: self.stop()\ncity = City()\ncity.run_for(1)",
    "steps and run_model() of its own": MODEL
    + "    def __init__(self):\n        self.steps = 0\n    def step(self):\n        self.steps += 1\n    def run_model(self):\n        print(self.steps)\n"
    "City().run_model()",
    "something else called model": MODEL
    + "    pass\nclass Brain: pass\nmodel = Brain()\nmodel.step()\nprint(model.steps, model.running)",
    "a class that isn't a model": MODEL
    + "    pass\nclass Timer:\n    def go(self):\n        self.running = False\n        self.time = 3",
    "a dictionary that isn't a portrayal": DRAW
    + "def summary(agent):\n    return {'color': 'red'}",
    "a file without Mesa": "for _ in range(9): model.step()\nprint(model.steps)",
    "pos without the old spaces": GRID + "print(agent.pos)\nleague.place_agent(agent)",
    "a list with one value per agent": MODEL
    + "    pass\nAgent.create_agents(model, 2, [(1, 2)] * 2, a=(3, 4), b=[f() for _ in range(n)], c='red')\n"
    "names = []\nnames.append(1)\nAgent.create_agents(model, 2, names)",
    "a generator for each model": MODEL
    + "    pass\nrng = np.random.default_rng(3)\n[City(rng=r) for r in rng.spawn(9)]",
}


def found(text):
    """Return what is listed for one file."""
    return mesa4check.check({"a.py": text})["a.py"]


@pytest.mark.parametrize("what", OLD)
def test_old_code_is_listed(what):
    """The change is found on its own line."""
    lines = OLD[what].splitlines()
    line = len(lines) - 1 if what == "portrayal dictionary" else len(lines)
    assert [f[:2] for f in found(OLD[what]) if f[0] == line] == [(line, what)]


@pytest.mark.parametrize("name", NEW)
def test_new_code_is_not_listed(name):
    """Code that works in Mesa 4.0 gives nothing."""
    assert found(NEW[name]) == []


def test_models_from_the_examples():
    """A model from Mesa's examples is a model, whatever its name is."""
    text = "from mesa.examples import Schelling\ntown = Schelling()\ntown.step()"
    assert [f[:2] for f in found(text)] == [(3, "model.step()")]


def test_cells_next_to_an_old_grid():
    """Some methods have the same name in the old grids and in the new cells."""
    text = OLD_GRID + "agent.cell.get_neighborhood(2)\ncells[1, 1].remove_agent(agent)"
    text += "\nmodel.remove_agent(agent)\nprint(model.pos)"
    assert [f[0] for f in found(text)] == [2]


def test_every_change_has_a_test():
    """No entry of the tables can stop working without a failing test."""
    tables = mesa4check.CHANGES.keys() | mesa4check.SILENT.keys()
    assert tables - OLD.keys() <= {"draw_propertylayer()"}


def test_files_are_checked_together():
    """A class or portrayal from another file is known."""
    files = {
        "base.py": "from mesa import Model\nclass Base(Model): pass",
        "city.py": "from base import Base\nclass City(Base):\n    def step(self):\n        self.running = False",
        "draw.py": "from mesa import Agent\ndef draw(agent):\n    return {'color': 'red'}",
        "app.py": DRAW + "from draw import draw\nr.setup_agents(draw)",
        "run.py": "from city import City\ntown = City()\ntown.step()",
    }
    listed = {k: [f[:2] for f in v] for k, v in mesa4check.check(files).items()}
    assert listed == {
        "base.py": [],
        "city.py": [(4, "model.running = False")],
        "draw.py": [(3, "portrayal dictionary")],
        "app.py": [],
        "run.py": [(3, "model.step()")],
    }


def test_notebook(tmp_path, capsys):
    """A line in a notebook is found by its cell, and commands are skipped."""
    cells = [
        {"cell_type": "markdown", "source": ["# My model"]},
        {
            "cell_type": "code",
            "source": ["%pip install mesa\n", "from mesa import Model"],
        },
        {"cell_type": "code", "source": ["not python"]},
        {"cell_type": "code", "source": ["class City(Model): pass\n", "City().step()"]},
    ]
    path = tmp_path / "model.ipynb"
    path.write_text(json.dumps({"cells": cells}))
    assert mesa4check.main([tmp_path])
    assert f"{path}: cell 4, line 2" in capsys.readouterr().out


def test_a_file_that_cannot_be_read(tmp_path, capsys):
    """It isn't counted as a file that needs nothing."""
    path = tmp_path / "model.py"
    path.write_text("print 'Python 2'")
    assert mesa4check.main([path])
    assert "0 files checked, 1 skipped." in capsys.readouterr().out


def test_what_is_printed(tmp_path, capsys):
    """Changes without an error come first, and every change is printed once."""
    path = tmp_path / "model.py"
    path.write_text(OLD["position[...] = ..."] + "\nmodel.step()\nmodel.step()")
    assert mesa4check.main([path])
    out = capsys.readouterr().out
    assert out.index("position[...] = ...") < out.index("model.step()")
    assert f"  {path}: 5, 6\n" in out
    assert out.endswith("2 changes, in 3 places. 1 files checked, 0 skipped.\n")
    path.write_text(NEW["a model for 4.0"])
    assert not mesa4check.main([path])
