"""List the lines of a Mesa 3 model that need a change for Mesa 4.0.

    python mesa4check.py my_model.py my_folder

It only reads your files. It needs Python 3.10 or newer and nothing else. It
can't see everything: a line it doesn't list can still need a change.
"""

import ast
import sys
from pathlib import Path

GUIDE = "https://mesa.readthedocs.io/latest/migration_guide.html"
# Part of a name that is gone: what to use, and the part of the guide about it
GONE = {
    "mesa.space": (
        "use mesa.discrete_space, or mesa.experimental.continuous_space",
        "",
    ),
    "mesa.batch_run": ("batch_run is gone, loop over your parameters or scenarios", ""),
    "mesa.batchrunner": (
        "batch_run is gone, loop over your parameters or scenarios",
        "",
    ),
    "mesa.experimental.devs": (
        "use model.run_for() and model.schedule_event()",
        "#simulator-classes-removed",
    ),
    "mesa.experimental.cell_space": ("use mesa.discrete_space", ""),
    "mesa.discrete_space.property_layer": ("use grid.create_property_layer()", ""),
    "mesa.discrete_space.PropertyLayer": ("use grid.create_property_layer()", ""),
    "mesa.visualization.mpl_space_drawing": ("use SpaceRenderer", ""),
    "mesa.visualization.draw_space": ("use SpaceRenderer", ""),
    "mesa.visualization.make_space_altair": ("use SpaceRenderer", ""),
    "make_space_component": ("use SpaceRenderer", ""),
    "make_mpl_space_component": ("use SpaceRenderer", ""),
    "make_altair_space": ("use SpaceRenderer", ""),
    "SpaceMatplotlib": ("use SpaceRenderer", ""),
    "SpaceAltair": ("use SpaceRenderer", ""),
    "make_plot_measure": ("use make_plot_component", "#make-plot-measure-removed"),
    "HasObservables": ("use HasEmitters", ""),
    **dict.fromkeys(
        ("MetaAgent", "create_meta_agent", "evaluate_combination", "find_combinations"),
        ("the meta-agents changed", "#experimental-meta-agents-api-reworked"),
    ),
    **dict.fromkeys(
        (
            "DataRecorder",
            "JSONDataRecorder",
            "ParquetDataRecorder",
            "SQLDataRecorder",
            "DatasetConfig",
            "DataRegistry",
            "AgentDataSet",
            "ModelDataSet",
            "NumpyAgentDataSet",
            "TableDataSet",
        ),
        ("the data recorders changed", "#model-data-registry-is-now-model-states"),
    ),
}
MODELS = {"model", "_model", "m", "sim", "abm"}


def chain(node):
    """Write `self.model.steps` as text, or an empty string for anything else."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        left = chain(node.value)
        return f"{left}.{node.attr}" if left else ""
    return ""


def names(tree):
    """Map the names in a file to what they are in Mesa."""
    out = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name.split(".")[0] == "mesa":
                    out[a.asname or "mesa"] = a.name if a.asname else "mesa"
        elif (
            isinstance(n, ast.ImportFrom)
            and not n.level
            and (n.module or "").split(".")[0] == "mesa"
        ):
            for a in n.names:
                out[a.asname or a.name] = f"{n.module}.{a.name}"
    return out


def gone(name):
    """Return the advice for a Mesa name that Mesa 4.0 doesn't have."""
    for key, advice in GONE.items():
        if (
            name == key
            or name.startswith(key + ".")
            or (
                "." not in key and name.startswith("mesa.") and name.endswith("." + key)
            )
        ):
            return advice
    return None


class Checker(ast.NodeVisitor):
    """Collect (line, what, advice) for one file."""

    def __init__(self, tree, models, in_space, own_run_model):
        self.names, self.models, self.in_space, self.cls, self.fn, self.found = (
            names(tree),
            models,
            in_space,
            None,
            None,
            set(),
        )
        self.portrayals = {
            chain(a)
            for n in ast.walk(tree)
            if isinstance(n, ast.Call)
            for a in [*n.args[:1], *(k.value for k in n.keywords)]
            if chain(n.func).rsplit(".", 1)[-1]
            in (
                "make_space_component",
                "setup_agents",
                "draw_agents",
                "render",
                "make_mpl_space_component",
                "make_altair_space",
            )
        }
        # A counter of its own keeps working
        self.own_steps = any(
            isinstance(n, ast.Attribute)
            and isinstance(n.ctx, ast.Store)
            and n.attr == "steps"
            for n in ast.walk(tree)
        )
        self.own_run_model = own_run_model
        self.recurring = {
            chain(t)
            for n in ast.walk(tree)
            if isinstance(n, ast.Assign)
            and isinstance(n.value, ast.Call)
            and chain(n.value.func).endswith("schedule_recurring")
            for t in n.targets
        }
        self.moving = any(
            self.full(chain(b)).endswith("Grid2DMovingAgent")
            for n in ast.walk(tree)
            if isinstance(n, ast.ClassDef)
            for b in n.bases
        )
        self.visit(tree)

    def full(self, name):
        head, _, rest = name.partition(".")
        return ".".join(filter(None, [self.names.get(head, head), rest]))

    def add(self, node, what, advice, link=""):
        self.found.add((node.lineno, what, advice, link))

    def is_model(self, node):
        name = chain(node)
        return name.rsplit(".", 1)[-1] in MODELS or (
            name == "self" and self.cls in self.models
        )

    def visit_ClassDef(self, node):
        before, self.cls = self.cls, node.name
        self.generic_visit(node)
        self.cls = before

    def visit_FunctionDef(self, node):
        before, self.fn = self.fn, node.name
        self.generic_visit(node)
        self.fn = before

    def visit_Import(self, node):
        for a in node.names:
            if a.name.startswith("mesa.") and gone(a.name):
                self.add(node, a.name, *gone(a.name))

    def visit_ImportFrom(self, node):
        if not node.level and (node.module or "").split(".")[0] == "mesa":
            for a in node.names:
                if advice := gone(f"{node.module}.{a.name}"):
                    self.add(node, f"{node.module}.{a.name}", *advice)

    def visit_Return(self, node):
        if isinstance(node.value, ast.Dict) and self.fn in self.portrayals:
            self.add(
                node,
                "portrayal dict",
                "return an AgentPortrayalStyle or a PropertyLayerStyle",
                "#portrayal-dictionaries-removed",
            )
        self.generic_visit(node)

    def visit_Assign(self, node):
        for t in node.targets:
            if isinstance(t, ast.Attribute) and self.is_model(t.value):
                if t.attr == "running" and not (
                    isinstance(node.value, ast.Constant) and node.value.value is True
                ):
                    self.add(
                        node,
                        "model.running = False",
                        "call model.stop()",
                        "#model-running-and-model-run-model-replaced-by-stop",
                    )
                if t.attr == "time":
                    self.add(
                        node,
                        "model.time = ...",
                        "use another name for a time of your own",
                        "#model-time-can-t-be-set",
                    )
            if (
                isinstance(t, ast.Subscript)
                and isinstance(t.value, ast.Attribute)
                and t.value.attr == "position"
            ):
                self.add(
                    node,
                    "position[...] = ...",
                    "position is a copy, assign the whole position",
                    "#continuousspaceagent-position-is-a-copy",
                )
        self.generic_visit(node)

    def visit_AugAssign(self, node):
        self.visit_Assign(
            ast.copy_location(ast.Assign([node.target], node.value), node)
        )

    def visit_Attribute(self, node):
        if isinstance(node.ctx, ast.Load):
            if (
                node.attr == "steps"
                and self.is_model(node.value)
                and not self.own_steps
            ):
                self.add(
                    node,
                    "model.steps",
                    "use model.time, or count the steps yourself",
                    "#model-steps-removed",
                )
            if node.attr == "running" and self.is_model(node.value):
                self.add(
                    node,
                    "model.running",
                    "use model.stopped",
                    "#model-running-and-model-run-model-replaced-by-stop",
                )
            name = self.full(chain(node))
            if (
                name.startswith("mesa.")
                and chain(node).partition(".")[0] == "mesa"
                and gone(name)
            ):
                self.add(node, ".".join(name.split(".")[:3]), *gone(name))
        self.generic_visit(node)

    def visit_Call(self, node):
        name, args = chain(node.func), {k.arg for k in node.keywords}
        tail = node.func.attr if isinstance(node.func, ast.Attribute) else name
        owner = node.func.value if isinstance(node.func, ast.Attribute) else None
        if tail == "__init__" and self.cls in self.models and "seed" in args:
            self.add(
                node, "Model(seed=...)", "write rng=seed", "#seed-parameter-removed"
            )
        if (
            tail == "__init__"
            and self.cls in self.in_space
            and "position" not in args
            and len(node.args) < 3
            and not any(isinstance(a, ast.Starred) for a in node.args)
            and None not in args
        ):
            self.add(
                node,
                "ContinuousSpaceAgent(space, model)",
                "the model comes first now, and it needs a position",
                "#continuousspaceagent-takes-model-first-and-requires-a-position",
            )
        for k in node.keywords:
            if k.arg == "capacity" and (
                chain(k.value).endswith(".inf")
                or isinstance(k.value, ast.Constant)
                and isinstance(k.value.value, float)
            ):
                self.add(
                    node,
                    "capacity=inf",
                    "use a whole number, or None for no limit",
                    "#cell-capacity-must-be-an-integer",
                )
        if (
            tail == "step"
            and owner is not None
            and self.is_model(owner)
            and not (chain(owner) == "self" and self.fn == "step")
        ):
            self.add(
                node,
                "model.step()",
                "use model.run_for(1)",
                "#calling-model-step-raises-an-error",
            )
        if tail == "run_model" and owner is not None and not self.own_run_model:
            self.add(
                node,
                "run_model()",
                "use model.run_for() or model.run_until()",
                "#model-running-and-model-run-model-replaced-by-stop",
            )
        if tail in ("stop", "start") and (
            chain(owner) in self.recurring
            or chain(owner).endswith("._default_schedule")
        ):
            self.add(
                node,
                f"EventGenerator.{tail}()",
                "use cancel(), or schedule it again",
                "#eventgenerator-stop-and-start-removed-cancel-added",
            )
        if tail in ("setup_propertylayer", "draw_propertylayer"):
            self.add(
                node,
                tail,
                f"it is now {tail.replace('propertylayer', 'property_layer')}",
            )
        if (
            tail == "move"
            and self.moving
            and node.args
            and (
                isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            )
        ):
            self.add(
                node,
                "move(direction)",
                "directions follow x and y now, no error if you forget",
                "#grid-movement-directions-follow-the-physical-x-y-axes",
            )
        self.generic_visit(node)


def subclasses(trees, mesa_names, own_init=True):
    """Return the names of all classes that inherit from a Mesa class, also through another class.

    With own_init=False, a class with an __init__ of its own ends the search,
    because its subclasses call that one.
    """
    out, ends = set(), set()
    for _ in range(4):
        for tree in trees:
            known = names(tree)
            for n in ast.walk(tree):
                if isinstance(n, ast.ClassDef):
                    for b in n.bases:
                        base = chain(b.value if isinstance(b, ast.Subscript) else b)
                        head, _, rest = base.partition(".")
                        if (
                            ".".join(filter(None, [known.get(head, head), rest]))
                            in mesa_names
                            or base.rsplit(".", 1)[-1] in out - ends
                        ):
                            out.add(n.name)
                            if not own_init and any(
                                isinstance(m, ast.FunctionDef) and m.name == "__init__"
                                for m in n.body
                            ):
                                ends.add(n.name)
    return out


def check(texts):
    """Check a dict of name to source, and return a dict of name to findings."""
    trees = {}
    for name, text in texts.items():
        try:
            trees[name] = ast.parse(text)
        except (SyntaxError, ValueError):
            print(f"{name}: can't be read as Python, skipped", file=sys.stderr)
    models = subclasses(trees.values(), {"mesa.Model", "mesa.model.Model"})
    space = "mesa.experimental.continuous_space."
    in_space = subclasses(
        trees.values(),
        {
            space + "ContinuousSpaceAgent",
            space + "continuous_space_agents.ContinuousSpaceAgent",
        },
        own_init=False,
    )
    own_run_model = any(
        isinstance(n, ast.FunctionDef) and n.name == "run_model"
        for tree in trees.values()
        for n in ast.walk(tree)
    )
    return {
        name: sorted(Checker(tree, models, in_space, own_run_model).found)
        for name, tree in trees.items()
    }


def main(paths):
    files = [
        f
        for p in map(Path, paths)
        for f in (sorted(p.rglob("*.py")) if p.is_dir() else [p])
    ]
    result = check(
        {str(f): f.read_text(encoding="utf-8", errors="replace") for f in files}
    )
    for name, found in result.items():
        for line, what, advice, link in found:
            print(f"{name}:{line}: {what}: {advice}. {GUIDE}{link}")
    total = sum(map(len, result.values()))
    print(f"{total} lines to look at in {len(result)} files")
    return total > 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
