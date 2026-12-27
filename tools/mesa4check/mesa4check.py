"""List what a Mesa 3 model needs for Mesa 4.0.

    python mesa4check.py my_model.py my_folder my_notebook.ipynb

It only reads your files. It needs Python 3.10 or newer and nothing else. It
can't see everything: a line that it doesn't list can still need a change.
"""

import ast
import json
import sys
from pathlib import Path

GUIDE = "https://mesa.readthedocs.io/latest/migration_guide.html#"
SPACE = "mesa-space-removed"
LAYERS = "propertylayer-and-haspropertylayers-removed"
DRAWING = "legacy-space-drawing-api-removed"
STOP = "model-running-and-model-run-model-replaced-by-stop"
RECORDERS = "model-data-registry-is-now-model-states"
META_AGENTS = "experimental-meta-agents-api-reworked"

# What it's called in the list: what to do, and the part of the guide about it
CHANGES = {
    "Model(seed=...)": ("write rng=seed", "seed-parameter-removed"),
    "model.running": ("read model.stopped instead", STOP),
    "model.running = False": ("call model.stop()", STOP),
    "model.run_model()": ("use model.run_for() or model.run_until()", STOP),
    "model.step()": ("use model.run_for(1)", "calling-model-step-raises-an-error"),
    "model.steps": ("use model.time, or count them yourself", "model-steps-removed"),
    "model.time = ...": ("use another name", "model-time-can-t-be-set"),
    "model.states = ...": ("use another name", "model-states-is-used-by-mesa"),
    "model.data_registry": ("use model.states", RECORDERS),
    "model.reset_rng()": ("make a new model instead", ""),
    "model.run_for() in step()": (
        "schedule an event instead",
        "a-running-model-can-t-be-run-again",
    ),
    "portrayal dictionary": (
        "return an AgentPortrayalStyle or a PropertyLayerStyle",
        "portrayal-dictionaries-removed",
    ),
    "setup_propertylayer()": ("use setup_property_layer()", ""),
    "draw_propertylayer()": ("use draw_property_layer()", ""),
    "layout_alg": (
        "give the layout to the Network",
        "networkspacedrawer-no-longer-takes-layout-alg-and-layout-kwargs",
    ),
    "grid.properties[...]": ("use grid.sugar for a layer called sugar", LAYERS),
    "layer methods": ("a layer is a NumPy array now: grid.sugar[...] = 1", LAYERS),
    "capacity=inf": (
        "use None for no limit, or a whole number",
        "cell-capacity-must-be-an-integer",
    ),
    "class of a cell": (
        "inherit from GridCell, NetworkCell or VoronoiCell",
        "every-discrete-space-has-its-own-cell-class",
    ),
    "cell.connections[...]": (
        "use cell.directions[...] to look in a direction",
        "cell-connections-are-keyed-by-coordinate",
    ),
    "cell.position = ...": ("it can't be changed", "cell-position-is-read-only"),
    "ContinuousSpaceAgent(space, model)": (
        "write super().__init__(model, space, position=position)",
        "continuousspaceagent-takes-model-first-and-requires-a-position",
    ),
    "create_agents(one list for all)": (
        "a list needs one value per agent, so write [my_list] * n",
        "any-sized-sequence-is-spread-across-agents",
    ),
    "agent.meta_agent": ("use model.meta_agents.groups_of(agent)", META_AGENTS),
    "EventGenerator.stop()": (
        "use pause() and resume(), or cancel() to end it",
        "eventgenerator-stop-and-start-removed-cancel-added",
    ),
}
# These give no error. The model runs, but does something else.
SILENT = {
    "model.steps = ...": (
        "Mesa doesn't add 1 to it any more, so do that in step()",
        "model-steps-removed",
    ),
    "move(direction)": (
        "up is now a higher y, and right a higher x",
        "grid-movement-directions-follow-the-physical-x-y-axes",
    ),
    "position[...] = ...": (
        "position is a copy, so assign a whole new position",
        "continuousspaceagent-position-is-a-copy",
    ),
    "cell.position": (
        "it's the center of the cell now, use cell.coordinate for the index",
        "grid-cell-positions-are-cell-centers",
    ),
    "one generator for several models": (
        "all runs are the same now, use rng.spawn()",
        "a-model-draws-from-a-copy-of-the-generator-it-is-given",
    ),
    "create_agents(range(...))": (
        "each agent gets one of the numbers now, not the whole range",
        "any-sized-sequence-is-spread-across-agents",
    ),
}
# Names that are gone, with everything in them
GONE = {
    "mesa.space.PropertyLayer": ("use grid.create_property_layer()", LAYERS),
    "mesa.space.ContinuousSpace": (
        "use mesa.experimental.continuous_space.ContinuousSpace",
        SPACE,
    ),
    "mesa.space.NetworkGrid": ("use mesa.discrete_space.Network", SPACE),
    "mesa.space": ("use mesa.discrete_space.OrthogonalMooreGrid or HexGrid", SPACE),
    "mesa.batch_run": ("use scenarios", "batch-run-removed"),
    "mesa.batchrunner": ("use scenarios", "batch-run-removed"),
    "mesa.experimental.devs": (
        "use model.run_for() and model.schedule_event()",
        "simulator-classes-removed",
    ),
    "mesa.experimental.cell_space": ("use mesa.discrete_space", ""),
    "mesa.discrete_space.property_layer": (
        "use grid.create_property_layer()",
        LAYERS,
    ),
    "mesa.discrete_space.PropertyLayer": ("use grid.create_property_layer()", LAYERS),
    "mesa.visualization.mpl_space_drawing": ("use SpaceRenderer", DRAWING),
    "mesa.visualization.draw_space": ("use SpaceRenderer", DRAWING),
    "mesa.visualization.modules": ("this is Mesa 2, use SolaraViz", "mesa-3-0"),
    "mesa.visualization.ModularVisualization": (
        "this is Mesa 2, use SolaraViz",
        "mesa-3-0",
    ),
}
# The same, for names that can be imported from more than one place
GONE_ANYWHERE = {
    **dict.fromkeys(
        (
            "make_space_component",
            "make_mpl_space_component",
            "make_altair_space",
            "make_space_altair",
            "make_space_matplotlib",
            "SpaceMatplotlib",
            "SpaceAltair",
        ),
        ("use SpaceRenderer", DRAWING),
    ),
    "make_plot_measure": ("use make_plot_component", "make-plot-measure-removed"),
    "HasObservables": ("use HasEmitters", ""),
    **dict.fromkeys(
        ("MetaAgent", "create_meta_agent"), ("use MetaAgents", META_AGENTS)
    ),
    **dict.fromkeys(
        ("evaluate_combination", "find_combinations"),
        ("they are methods of MetaAgents now", META_AGENTS),
    ),
    **dict.fromkeys(
        (
            "DataRecorder",
            "JSONDataRecorder",
            "ParquetDataRecorder",
            "SQLDataRecorder",
            "DatasetConfig",
            "DataRegistry",
        ),
        ("the recorders have new names and methods", RECORDERS),
    ),
    **dict.fromkeys(
        (
            "BaseScheduler",
            "RandomActivation",
            "RandomActivationByType",
            "SimultaneousActivation",
            "StagedActivation",
        ),
        ("this is Mesa 2, use self.agents.shuffle_do()", "time-and-schedulers"),
    ),
}
# Methods of the grids in mesa.space
OLD_GRID = {
    "place_agent": "agent.cell = grid[pos], for agents that inherit from CellAgent",
    "move_agent": "agent.cell = grid[pos]",
    "remove_agent": "agent.cell = None",
    "move_to_empty": "agent.cell = grid.select_random_empty_cell()",
    "get_neighbors": "grid[pos].get_neighborhood(radius).agents",
    "iter_neighbors": "grid[pos].get_neighborhood(radius).agents",
    "get_neighborhood": "grid[pos].get_neighborhood(radius), which has cells",
    "iter_neighborhood": "grid[pos].get_neighborhood(radius), which has cells",
    "get_cell_list_contents": "grid[pos].agents",
    "iter_cell_list_contents": "grid[pos].agents",
    "get_all_cell_contents": "grid.agents",
    "is_cell_empty": "grid[pos].is_empty",
    "exists_empty_cells": "len(grid.empties) > 0",
    "coord_iter": "for cell in grid.all_cells, with cell.agents and cell.coordinate",
    "swap_pos": "a.cell, b.cell = b.cell, a.cell",
    "pos": "agent.cell.coordinate",
}
# Methods of ContinuousSpace in mesa.space
OLD_SPACE = {
    "place_agent": "position=pos when you make the agent",
    "move_agent": "agent.position = pos",
    "remove_agent": "agent.remove()",
    "get_neighbors": "space.get_agents_in_radius(pos, radius)",
    "get_distance": "space.calculate_distances(a.position, [b])",
    "get_heading": "space.calculate_difference_vector(a.position, [b])",
    "torus_adj": "space.torus_correct(pos)",
    "out_of_bounds": "not space.in_bounds(pos)",
    "pos": "agent.position",
}
LAYER_METHODS = {
    "aggregate_property",
    "modify_cell",
    "modify_cells",
    "modify_properties",
    "select_cells",
    "set_cell",
    "set_cells",
    "set_property",
}
DRAWS = {
    "make_altair_space",
    "make_mpl_space_component",
    "make_space_component",
    "draw_agents",
    "draw_space",
    "render",
    "setup_agents",
}
# Names that are often used for a model
MODEL_NAMES = {"model", "_model", "m", "sim", "abm"}


def chain(node):
    """Write `self.model.steps` as text, or an empty string for anything else."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        left = chain(node.value)
        return f"{left}.{node.attr}" if left else ""
    return ""


def last(name):
    """Return the last part of a dotted name."""
    return name.rpartition(".")[2]


def is_model_in_mesa(name):
    """Return whether this is Mesa's Model, or a model from its examples."""
    if name.startswith("mesa.examples."):
        return ".model." in name or name.count(".") == 2
    return name in ("mesa.Model", "mesa.model.Model")


def gone(name):
    """Return the name that is gone and what to do, for a name from Mesa."""
    if not name.startswith("mesa."):
        return None
    for key, advice in GONE.items():
        if name == key or name.startswith(key + "."):
            return name, advice
    for part in name.split("."):
        if part in GONE_ANYWHERE:
            return part, GONE_ANYWHERE[part]
    return None


class File:
    """The names in one file, and what they are."""

    def __init__(self, tree):
        self.tree = tree
        self.imports = {}
        self.made = {}  # model = City() gives {"model": "City"}
        self.lengths = {}  # size = (3, 4) gives {"size": 2}
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    if a.name.split(".")[0] == "mesa":
                        self.imports[a.asname or "mesa"] = (
                            a.name if a.asname else "mesa"
                        )
            elif isinstance(n, ast.ImportFrom) and not n.level:
                if (n.module or "").split(".")[0] == "mesa":
                    for a in n.names:
                        self.imports[a.asname or a.name] = f"{n.module}.{a.name}"
        if self.imports:  # import mesa as _mesa, and later mesa = _mesa
            self.imports.setdefault("mesa", "mesa")
        for n in ast.walk(tree):
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call):
                for t in n.targets:
                    self.made[chain(t)] = self.full(chain(n.value.func))
            elif isinstance(n, ast.Assign):
                for name in map(chain, n.targets):
                    size = self.length(n.value)
                    # A name with two lengths can be any of them
                    same = self.lengths.get(name, size) == size
                    self.lengths[name] = size if same else None
            elif isinstance(n, ast.arg) and n.annotation is not None:
                self.made[n.arg] = self.full(chain(n.annotation))
        self.made.pop("", None)
        self.classes = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
        self.words = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}

    def full(self, name):
        """Write a name as it's called in Mesa."""
        head, _, rest = name.partition(".")
        return ".".join(filter(None, [self.imports.get(head, head), rest]))

    def length(self, node):
        """Return the length of a list if it can be read from the code."""
        if isinstance(node, (ast.List, ast.Tuple)):
            starred = any(isinstance(e, ast.Starred) for e in node.elts)
            # An empty list is filled later
            return None if starred else len(node.elts) or None
        if isinstance(node, ast.ListComp) and len(node.generators) == 1:
            over = node.generators[0].iter
            if isinstance(over, ast.Call) and chain(over.func) == "range":
                last_arg = over.args[-1]
                if len(over.args) == 1 and isinstance(last_arg, ast.Constant):
                    return last_arg.value
        return self.lengths.get(chain(node) or None)

    def bases(self, node):
        """Return the classes that a class inherits from."""
        return [
            self.full(chain(b.value if isinstance(b, ast.Subscript) else b))
            for b in node.bases
        ]


class Project:
    """What has to be known about all files together."""

    def __init__(self, files):
        self.files = files
        self.classes = {c.name for f in files for c in f.classes}
        self.models = self.subclasses(is_model_in_mesa)
        self.in_space = self.subclasses(
            lambda b: b.startswith("mesa.") and last(b) == "ContinuousSpaceAgent",
            own_init=False,
        )
        self.moving = self.subclasses(
            lambda b: last(b) in ("Grid2DMovingAgent", "HexGridMovingAgent")
        )
        used = {
            full
            for f in files
            for n in ast.walk(f.tree)
            if isinstance(n, (ast.Name, ast.Attribute))
            and (full := f.full(chain(n))).startswith("mesa.")
        } | {name for f in files for name in f.imports.values()}
        old = {u.split(".")[2] for u in used if u.startswith("mesa.space.")}
        self.old_names = {}
        if old - {"ContinuousSpace", "PropertyLayer"}:
            self.old_names = OLD_GRID
        elif "ContinuousSpace" in old:
            self.old_names = OLD_SPACE
        self.layers = any("space" in u for u in used)
        self.meta_agents = any("meta_agent" in u for u in used)
        inside = [
            n
            for f in files
            for c in f.classes
            if c.name in self.models
            for n in ast.walk(c)
        ]
        # Counting steps or a run_model() of its own keeps working
        starts, counts = set(), set()
        for n in inside:
            if isinstance(n, ast.Assign) and "self.steps" in map(chain, n.targets):
                again = "self.steps" in map(chain, ast.walk(n.value))
                (counts if again else starts).add(n)
            elif isinstance(n, ast.AugAssign) and chain(n.target) == "self.steps":
                counts.add(n)
        self.own_steps = bool(starts and counts)
        self.own_run_model = any(
            isinstance(n, ast.FunctionDef) and n.name == "run_model" for n in inside
        )
        # The functions that are given to something that draws
        self.portrayals = {
            last(chain(a))
            for f in files
            for n in ast.walk(f.tree)
            if isinstance(n, ast.Call) and self.draws(n)
            for a in [*n.args, *(k.value for k in n.keywords)]
        } - {""}

    @staticmethod
    def draws(node):
        """Return whether a call takes a portrayal."""
        func = node.func
        return (func.attr if isinstance(func, ast.Attribute) else chain(func)) in DRAWS

    def subclasses(self, from_mesa, *, own_init=True):
        """Return the names of the classes that inherit from a class in Mesa.

        With own_init=False, a class with an __init__ of its own ends the search,
        because its subclasses call that one.
        """
        out, ends = set(), set()
        for _ in range(5):  # a class can inherit through other classes
            for f in self.files:
                for c in f.classes:
                    if any(from_mesa(b) or last(b) in out - ends for b in f.bases(c)):
                        out.add(c.name)
                        if not own_init and any(
                            isinstance(m, ast.FunctionDef) and m.name == "__init__"
                            for m in c.body
                        ):
                            ends.add(c.name)
        return out


class Checker(ast.NodeVisitor):
    """Collect what one file needs, as (line, what, what to do, part of the guide)."""

    def __init__(self, file, project):
        self.file, self.project = file, project
        self.cls = self.fn = None
        self.loops = 0
        self.found = set()
        self.dicts = set()  # the names of the dictionaries in this function
        if file.imports or file.words & project.models:
            self.visit(file.tree)

    def add(self, node, what, advice=None):
        """Note a line that needs a change."""
        advice = advice or CHANGES.get(what) or SILENT[what]
        self.found.add((node.lineno, what, *advice))

    def is_model(self, node):
        """Return whether this is a model, by its class or else by its name."""
        if isinstance(node, ast.Call):
            return last(chain(node.func)) in self.project.models
        name = chain(node)
        if name == "self":
            return self.cls in self.project.models
        made = self.file.made.get(name, "")
        if is_model_in_mesa(made) or last(made) in self.project.models:
            return True
        # model = Network() is something else, if that is a class of the project
        return last(name) in MODEL_NAMES and last(made) not in self.project.classes

    def visit_ClassDef(self, node):
        for base in self.file.bases(node):
            if base.startswith("mesa.") and last(base) == "Cell":
                self.add(node, "class of a cell")
        before, self.cls = self.cls, node.name
        self.generic_visit(node)
        self.cls = before

    def visit_FunctionDef(self, node):
        before = self.fn, self.dicts
        self.fn, self.dicts = node.name, set()
        self.generic_visit(node)
        self.fn, self.dicts = before

    def visit_loop(self, node):
        """Remember that the code inside runs more than once."""
        self.loops += 1
        self.generic_visit(node)
        self.loops -= 1

    visit_For = visit_While = visit_ListComp = visit_DictComp = visit_loop
    visit_GeneratorExp = visit_loop

    def visit_Import(self, node):
        for a in node.names:
            if found := gone(a.name):
                self.add(node, *found)

    def visit_ImportFrom(self, node):
        if not node.level:
            for a in node.names:
                if found := gone(f"{node.module}.{a.name}"):
                    self.add(node, *found)

    def visit_Return(self, node):
        value = node.value
        if self.fn in self.project.portrayals and (
            isinstance(value, ast.Dict)
            or (isinstance(value, ast.Call) and chain(value.func) == "dict")
            or chain(value) in self.dicts
        ):
            self.add(node, "portrayal dictionary")
        self.generic_visit(node)

    def visit_Assign(self, node):
        for t in node.targets:
            self.assign(t, node.value)
        self.generic_visit(node)

    def visit_AugAssign(self, node):
        self.assign(node.target, node.value)
        self.generic_visit(node)

    def visit_AnnAssign(self, node):
        self.assign(node.target, node.value)
        self.generic_visit(node)

    def assign(self, target, value):
        """Check a name that gets a value."""
        if isinstance(value, ast.Dict) and isinstance(target, ast.Name):
            self.dicts.add(target.id)
        if isinstance(target, ast.Attribute):
            if self.is_model(target.value):
                always = isinstance(value, ast.Constant) and value.value is True
                if target.attr == "running" and not always:
                    self.add(target, "model.running = False")
                if target.attr == "steps" and not self.project.own_steps:
                    self.add(target, "model.steps = ...")
                if target.attr in ("time", "states"):
                    self.add(target, f"model.{target.attr} = ...")
            if last(chain(target.value)) == "cell" and target.attr == "position":
                self.add(target, "cell.position = ...")
        if isinstance(target, ast.Subscript) and isinstance(
            target.value, ast.Attribute
        ):
            if target.value.attr == "position":
                self.add(target, "position[...] = ...")

    def visit_Subscript(self, node):
        if isinstance(node.value, ast.Attribute):
            owner = last(chain(node.value.value))
            if node.value.attr == "properties" and owner in ("grid", "space", "cell"):
                self.add(node, "grid.properties[...]")
            if node.value.attr == "connections" and self.project.layers:
                self.add(node, "cell.connections[...]")
        self.generic_visit(node)

    def visit_Attribute(self, node):
        if isinstance(node.ctx, ast.Load):
            if self.is_model(node.value):
                if node.attr == "steps" and not self.project.own_steps:
                    self.add(node, "model.steps")
                if node.attr in ("running", "data_registry"):
                    self.add(node, f"model.{node.attr}")
            if node.attr == "position" and last(chain(node.value)) == "cell":
                self.add(node, "cell.position")
            name = chain(node)
            known = "." in name and name.partition(".")[0] in self.file.imports
            if known and (found := gone(self.file.full(name))):
                self.add(node, *found)
                return
        old = "pos" in self.project.old_names and not self.is_model(node.value)
        if node.attr == "pos" and old:
            self.add(node, "agent.pos", (f"use {self.project.old_names['pos']}", SPACE))
        if self.project.meta_agents and (
            node.attr == "meta_agent" or "constituting_agent" in node.attr
        ):
            self.add(node, "agent.meta_agent")
        self.generic_visit(node)

    def visit_Call(self, node):
        func = node.func
        method = isinstance(func, ast.Attribute)
        tail = func.attr if method else chain(func)
        names = {k.arg for k in node.keywords}
        if method:
            self.call_method(node, func.value, tail, names)
        if self.project.draws(node):
            for a in [*node.args, *(k.value for k in node.keywords)]:
                if isinstance(a, ast.Lambda) and isinstance(a.body, ast.Dict):
                    self.add(a, "portrayal dictionary")
        for k in node.keywords:
            if k.arg == "capacity" and (
                chain(k.value).endswith(".inf")
                or (isinstance(k.value, ast.Constant) and type(k.value.value) is float)
            ):
                self.add(node, "capacity=inf")
            if (
                k.arg == "rng"
                and self.loops
                and tail in self.project.models
                and last(self.file.made.get(chain(k.value), "")) == "default_rng"
            ):
                self.add(node, "one generator for several models")
            if tail == "create_agents" and isinstance(k.value, ast.Call):
                if chain(k.value.func) == "range":
                    self.add(node, "create_agents(range(...))")
        if tail == "create_agents" and len(node.args) > 1:
            n = node.args[1].value if isinstance(node.args[1], ast.Constant) else None
            for a in [*node.args[2:], *(k.value for k in node.keywords)]:
                if self.file.length(a) not in (None, n):
                    self.add(a, "create_agents(one list for all)")
        if tail == "NetworkSpaceDrawer" and names & {"layout_alg", "layout_kwargs"}:
            self.add(node, "layout_alg")
        self.generic_visit(node)

    def call_method(self, node, owner, tail, names):
        """Check a call such as model.step()."""
        project = self.project
        if tail == "__init__":
            if self.cls in project.models and "seed" in names:
                self.add(node, "Model(seed=...)")
            if (
                self.cls in project.in_space
                and not names & {"position", None}
                and len(node.args) < 3
                and not any(isinstance(a, ast.Starred) for a in node.args)
            ):
                self.add(node, "ContinuousSpaceAgent(space, model)")
        elif self.is_model(owner):
            inside = chain(owner) == "self" and self.fn == "step"
            if tail == "step" and not inside:
                self.add(node, "model.step()")
            if tail in ("run_for", "run_until") and self.fn == "step":
                self.add(node, "model.run_for() in step()")
            if tail == "run_model" and not project.own_run_model:
                self.add(node, "model.run_model()")
            if tail in ("reset_rng", "reset_randomizer"):
                self.add(node, "model.reset_rng()")
        cell = isinstance(owner, ast.Subscript) or last(chain(owner)) == "cell"
        new = cell or self.is_model(owner)
        if tail in project.old_names and tail != "pos" and not new:
            advice = f"use {project.old_names[tail]}"
            self.add(node, f"{tail}()", (advice, SPACE))
        elif tail in LAYER_METHODS and project.layers:
            self.add(node, "layer methods")
        if tail in ("setup_propertylayer", "draw_propertylayer"):
            self.add(node, f"{tail}()")
        if tail in ("stop", "start") and (
            last(self.file.made.get(chain(owner), "")) == "schedule_recurring"
            or last(chain(owner)) == "_default_schedule"
        ):
            self.add(node, "EventGenerator.stop()")
        if tail == "move" and project.moving and len(node.args) in (1, 2):
            self.add(node, "move(direction)")


def read(path):
    """Return the source of a file, and where each line of it comes from."""
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix != ".ipynb":
        return text, None
    lines, where = [], []
    cells = json.loads(text).get("cells", [])
    for number, cell in enumerate(cells, 1):
        if cell.get("cell_type") == "code":
            source = "".join(cell["source"]).splitlines()
            # Commands such as %pip install aren't Python
            source = ["pass" if s.lstrip()[:1] in ("%", "!") else s for s in source]
            try:
                ast.parse("\n".join(source))
            except SyntaxError:
                print(f"{path}, cell {number}: can't be read", file=sys.stderr)
                continue
            lines += source
            where += [f"cell {number}, line {i}" for i in range(1, len(source) + 1)]
    return "\n".join(lines), where


def check(texts):
    """Check the files of one project.

    Args:
        texts: The name of each file, and its source.

    Returns:
        For each name a sorted list of (line, what, what to do, part of the guide).
    """
    files = {}
    for name, text in texts.items():
        try:
            files[name] = File(ast.parse(text))
        except (SyntaxError, ValueError, RecursionError):
            print(f"{name}: can't be read as Python, skipped", file=sys.stderr)
    project = Project(list(files.values()))
    return {name: sorted(Checker(f, project).found) for name, f in files.items()}


def main(paths):
    """Print what the files in these paths need."""
    found_files = [
        f
        for p in map(Path, paths)
        for f in (
            sorted([*p.rglob("*.py"), *p.rglob("*.ipynb")]) if p.is_dir() else [p]
        )
        if ".ipynb_checkpoints" not in f.parts
    ]
    texts, where = {}, {}
    for f in found_files:
        try:
            texts[str(f)], where[str(f)] = read(f)
        except (OSError, ValueError, KeyError) as error:
            print(f"{f}: can't be read, skipped ({error})", file=sys.stderr)
    grouped, checked = {}, check(texts)
    for name, found in checked.items():
        for line, what, advice, link in found:
            place = where[name][line - 1] if where[name] else line
            lines = grouped.setdefault((what, advice, link), {}).setdefault(name, [])
            if place not in lines:
                lines.append(place)
    silent = {k: v for k, v in grouped.items() if k[0] in SILENT}
    errors = {k: v for k, v in grouped.items() if k[0] not in SILENT}
    for title, part in (
        ("These give no error, but the model does something else", silent),
        ("These give an error", errors),
    ):
        if part:
            print(f"{title}\n{'=' * len(title)}\n")
        for (what, advice, link), places in part.items():
            print(
                f"{what}: {advice}\n  {GUIDE.rstrip('#') if not link else GUIDE + link}"
            )
            for name, lines in places.items():
                print(f"  {name}: {', '.join(map(str, lines))}")
            print()
    total = sum(len(lines) for places in grouped.values() for lines in places.values())
    skipped = len(found_files) - len(checked)
    print(f"{len(grouped)} changes, in {total} places. ", end="")
    print(f"{len(checked)} files checked, {skipped} skipped.")
    return total + skipped > 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
