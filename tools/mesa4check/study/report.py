"""For every project that uses Mesa 3: which of its Mesa names are gone or mean something else on main?"""

import collections
import json
import re

old, new = json.load(open("api355.json")), json.load(open("api4.json"))
data = json.load(open("facts.json"))
repos = collections.defaultdict(list)
for d in data:
    repos[d["repo"]].append(d)


def lookup(api, name):
    """Does this dotted Mesa name exist? Follows modules, then classes."""
    parts = name.split(".")
    for i in range(len(parts), 0, -1):
        mod = ".".join(parts[:i])
        if mod in api:
            rest = parts[i:]
            if not rest:
                return True
            entry = api[mod].get(rest[0])
            if entry is None:
                return False
            if entry["kind"] == "module":
                return bool(
                    entry["is"] in api
                    and (
                        not rest[1:]
                        or lookup({**api, mod: {}}, ".".join([entry["is"], *rest[1:]]))
                    )
                )
            if len(rest) > 1 and entry["kind"] == "class":
                return (
                    rest[1] in entry["members"]
                    or rest[1].startswith("_")
                    or rest[1] in "()[]"
                )
            return True
    return False


OLD2 = re.compile(
    r"^mesa\.time\.(RandomActivation|SimultaneousActivation|StagedActivation|BaseScheduler|RandomActivationByType)|^mesa\.visualization\.(modules|ModularVisualization|UserParam|ModularServer|CanvasGrid|ChartModule)|^mesa\.visualization\.(ModularServer|CanvasGrid|ChartModule)"
)


def version(files):
    imports = {i for f in files for i in f["imports"]}
    chains = {u[0] for f in files for u in f["uses"]}
    tails = {c.rsplit(".", 1)[-1] for c in chains}
    if any(OLD2.search(i) for i in imports):
        return 2
    if tails & {"run_for", "run_until", "schedule_event", "schedule_recurring"} or any(
        i.startswith(
            (
                "mesa.experimental.scenarios",
                "mesa.time.Schedule",
                "mesa.experimental.actions",
            )
        )
        for i in imports
    ):
        return 4
    three = (
        tails
        & {"shuffle_do", "agents_by_type", "create_agents", "select_random_empty_cell"}
        or {
            c
            for c in chains
            if re.search(r"\bagents\.(do|shuffle|select|agg|groupby|get|set|map)$", c)
        }
        or any(
            re.search(
                r"discrete_space|cell_space|SolaraViz|make_space|make_plot|continuous_space|devs|SpaceRenderer|make_mpl|make_altair|solara",
                i,
            )
            for i in imports
        )
    )
    return 3 if three else 0


def models(files):
    """Names of the classes that are models, also through a class in between."""
    out = {"mesa.Model", "mesa.model.Model"}
    for _ in range(3):
        for f in files:
            for name, bases, _m in f["classes"]:
                if any(b in out or b.rsplit(".", 1)[-1] in out for b in bases):
                    out.add(name)
    return out


MODELISH = r"(^|\.)(model|self\.model|_model|m|sim|world|abm)"


def rules(files):
    hit = collections.defaultdict(list)
    mods = models(files)
    own_steps = any(
        u[0] == "self.steps" and u[1] == "store" and u[2] in mods
        for f in files
        for u in f["uses"]
    )  # a counter of its own still works
    for f in files:

        def add(rule, line=0):
            hit[rule].append(f"{f['path']}:{line}")

        imp = f["imports"]
        for i in imp:
            if i.endswith(".*"):
                continue
            if i.startswith("mesa.space"):
                add("mesa.space")
            elif "DataCollector" in i or i == "mesa.datacollection":
                add("DataCollector (still there)")
            elif "batch" in i.lower():
                add("batch_run")
            elif "experimental.devs" in i:
                add("Simulator classes")
            elif not lookup(new, i) and lookup(old, i):
                add("gone: " + i)
            elif not lookup(new, i):
                add("not in 3.5.5 either: " + ".".join(i.split(".")[:3]))
        contspace = any("continuous_space" in i for i in imp)
        for u in f["uses"]:
            c, ctx, cls, fn, line = u[:5]
            inmodel = cls in mods
            tail = c.rsplit(".", 1)[-1]
            if c.startswith("mesa."):
                if c.startswith("mesa.space."):
                    add("mesa.space", line)
                elif "DataCollector" in c:
                    add("DataCollector (still there)", line)
                elif "batch_run" in c:
                    add("batch_run", line)
                elif ctx == "call" and lookup(old, c) and not lookup(new, c):
                    add("gone: " + c, line)
            if (
                ctx == "call"
                and tail == "__init__"
                and c.startswith("super")
                and inmodel
                and "seed" in u[6]
            ):
                add("Model(seed=...)", line)
            if (
                ctx == "load"
                and not own_steps
                and (
                    re.search(MODELISH + r"\.steps$", c)
                    or (inmodel and c == "self.steps")
                )
            ):
                add("model.steps", line)
            if ctx.startswith("set ") and (
                re.search(MODELISH + r"\.running$", c)
                or (inmodel and c == "self.running")
            ):
                add(
                    "model.running = True (ignored)"
                    if ctx == "set True"
                    else "model.running = False",
                    line,
                )
            if ctx == "load" and re.search(MODELISH + r"\.running$", c):
                add("reads model.running", line)
            if (
                ctx == "call"
                and re.search(MODELISH + r"\.step$", c)
                and not (inmodel and fn == "step")
            ):
                add("model.step()", line)
            if ctx == "call" and inmodel and c == "self.step":
                add("model.step()", line)
            if ctx == "call" and tail == "run_model":
                add("run_model()", line)
            if ctx == "return" and c == "return Dict":
                add("portrayal dict", line)
            if tail in ("setup_propertylayer", "draw_propertylayer") and ctx == "call":
                add("setup_propertylayer", line)
            if (
                ctx == "store"
                and re.search(MODELISH + r"\.time$", c)
                or (ctx == "store" and inmodel and c == "self.time")
            ):
                add("sets model.time", line)
            if contspace and ctx == "store" and re.search(r"\.position\.\[\]$", c):
                add("position[0] = ...", line)
            if contspace and ctx in ("load", "store") and c == "self.pos":
                add("ContinuousSpaceAgent.pos", line)
            if re.search(r"\.connections\.\[\]", c):
                add("cell.connections[...]", line)
            if (
                ctx == "call"
                and tail == "move"
                and u[5] == 1
                and any("Grid2DMovingAgent" in b for x in f["classes"] for b in x[1])
            ):
                add("Grid2DMovingAgent.move", line)
            if ctx == "call" and re.search(
                r"\.G\.(add|remove)_(edge|node)s?(_from)?$|\.G\.clear", c
            ):
                add("changes grid.G", line)
            if re.search(r"\bagents\.\[\]$", c) and ctx == "load":
                add("agents[0]", line)
        for name, bases, methods in f["classes"]:
            if name in mods and "run_model" in methods:
                add("run_model()")
            if "mesa.Model" in bases and "step" not in methods:
                pass
    return hit


neutral = {
    k.split(" ", 1)[0] for k in list(json.load(open("found_0.json")))[:1192]
}  # the first four searches, for shuffle_do and agents.do
groups = collections.Counter(version(f) for f in repos.values())
print("projects by version (0 = can't tell):", dict(groups))
v3 = {r: rules(f) for r, f in repos.items() if version(f) == 3}
json.dump(v3, open("hits.json", "w"))
MERGE = [
    ("mesa.visualization.make_space_component", "make_space_component"),
    ("make_mpl_space_component", "make_space_component"),
    ("make_altair_space", "make_space_component"),
    ("make_space_altair", "make_space_component"),
    ("components.make_space_component", "make_space_component"),
    ("SpaceMatplotlib", "make_space_component"),
    ("draw_space", "make_space_component"),
    ("mpl_space_drawing", "make_space_component"),
    ("PropertyLayer", "PropertyLayer in discrete_space"),
    ("devs", "Simulator classes"),
]


def name(k):
    for a, b in MERGE:
        if k.startswith("gone") and a in k:
            return b
    return k


if __name__ == "__main__":
    for title, some in (
        ("ALL", v3),
        ("NEUTRAL", {r: h for r, h in v3.items() if r in neutral}),
    ):
        N = len(some)
        fs = [f for r in some for f in repos[r]]
        owners = len({r.split("/")[0] for r in some})
        print(
            f"\n{title}: {N} projects of {owners} people, {len(fs)} files, {sum(f['lines'] for f in fs)} lines; pushed",
            dict(
                collections.Counter(
                    f["pushed"][:4] for f in {f["repo"]: f for f in fs}.values()
                )
            ),
        )
        count = collections.Counter(
            k for h in some.values() for k in {name(k) for k in h}
        )
        for k, v in count.most_common(24):
            print(f"{v:5} {v / N:6.1%}  {k}")
        errors = {
            "Model(seed=...)",
            "model.running = False",
            "reads model.running",
            "mesa.space",
            "model.step()",
            "model.steps",
            "make_space_component",
            "portrayal dict",
            "run_model()",
            "Simulator classes",
            "sets model.time",
            "setup_propertylayer",
            "PropertyLayer in discrete_space",
            "batch_run",
            "ContinuousSpaceAgent.pos",
        }
        per = [len({name(k) for k in h} & errors) for h in some.values()]
        print(
            "  need a change:",
            f"{sum(x > 0 for x in per) / N:.0%}",
            "| number of different changes: median",
            sorted(per)[N // 2],
            "| 3 or more:",
            f"{sum(x > 2 for x in per) / N:.0%}",
        )
        kinds, where, projects = (
            collections.Counter(),
            collections.Counter(),
            collections.defaultdict(set),
        )
        for r in some:
            for f in repos[r]:
                for call in f["collectors"]:
                    for k, vs in call.items():
                        where[k] += 1
                        projects[k].add(r)
                        for v in vs:
                            kinds[k, v] += 1
                            projects[k, v].add(r)
        dc = {r for r in some if any(f["collectors"] for f in repos[r])}
        print(
            "  DataCollector is created in",
            len(dc),
            "projects:",
            {k: f"{len(projects[k]) / len(dc):.0%}" for k in where},
        )
        for part in ("model_reporters", "agent_reporters"):
            tot = sum(v for (a, b), v in kinds.items() if a == part)
            print(
                "   ",
                part,
                tot,
                "reporters:",
                "; ".join(
                    f"{b} {v / tot:.0%} (in {len(projects[a, b]) / len(dc):.0%} of projects)"
                    for (a, b), v in kinds.most_common()
                    if a == part
                ),
            )
