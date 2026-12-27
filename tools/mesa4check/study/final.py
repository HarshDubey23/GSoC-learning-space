"""The numbers for the text. Only the first four searches count (shuffle_do and agents.do), because the others look for a change itself."""

import collections
import json

import report

v3 = {
    r: h
    for r, h in report.v3.items()
    if r in report.neutral and not r.startswith("HarshDubey23/")
}
tool = json.load(open("checked.json"))
N = len(v3)


def label(k):
    n = report.name(k)
    return (
        n
        if n
        in (
            "make_space_component",
            "PropertyLayer in discrete_space",
            "Simulator classes",
            "batch_run",
            "mesa.space",
        )
        else n
    )


sets = {r: {label(k) for k in h} for r, h in v3.items()}
for r in sets:  # a run_model() of its own keeps working, so take the tool's answer
    sets[r].discard("run_model()")
    if any(w[1] == "model.run_model()" for f in tool.get(r, {}).values() for w in f):
        sets[r].add("run_model()")
GRIDS = {"SingleGrid", "MultiGrid", "HexSingleGrid", "HexMultiGrid", "NetworkGrid"}
for (
    r
) in sets:  # the 3.6 draft warns for the grids in mesa.space, not for the rest of it
    if "mesa.space" in sets[r]:
        seen = {
            u[0].split(".")[2]
            for f in report.repos[r]
            for u in f["uses"]
            if u[0].startswith("mesa.space.")
        } | {
            i.split(".")[2]
            for f in report.repos[r]
            for i in f["imports"]
            if i.startswith("mesa.space.")
        }
        sets[r].discard("mesa.space")
        sets[r] |= ({"mesa.space grids"} if seen & GRIDS else set()) | (
            {"mesa.space, the rest"} if seen - GRIDS or not seen else set()
        )
BREAK = [
    "Model(seed=...)",
    "mesa.space grids",
    "mesa.space, the rest",
    "model.step()",
    "model.running = False",
    "reads model.running",
    "make_space_component",
    "model.steps",
    "portrayal dict",
    "batch_run",
    "run_model()",
    "Simulator classes",
    "sets model.time",
    "PropertyLayer in discrete_space",
    "setup_propertylayer",
    "ContinuousSpaceAgent.pos",
]
W355 = {
    "Model(seed=...)",
    "make_space_component",
    "portrayal dict",
    "Simulator classes",
}
W36 = W355 | {"model.steps", "run_model()", "mesa.space grids"}
broken = {r: s & set(BREAK) for r, s in sets.items()}
need = {r: s for r, s in broken.items() if s}
print(
    N,
    "projects,",
    sum(len(report.repos[r]) for r in v3),
    "files,",
    len({r.split("/")[0] for r in v3}),
    "people; need a change",
    len(need),
    f"{len(need) / N:.0%}",
)
for b in BREAK:
    n = sum(b in s for s in broken.values())
    print(
        f"{n:4} {n / N:4.0%} {b:34} warns in 3.5.5: {'yes' if b in W355 else 'no ':3} 3.6 draft: {'yes' if b in W36 else 'no'}"
    )
for t, W in (
    ("3.5.5", W355),
    ("3.6 draft", W36),
    ("3.6 draft + step()", W36 | {"model.step()"}),
    ("3.6 draft + running", W36 | {"model.running = False", "reads model.running"}),
    (
        "3.6 draft + step() and running",
        W36 | {"model.running = False", "reads model.running", "model.step()"},
    ),
):
    print(
        f"every change has a warning in {t}: {sum(s <= W for s in need.values())} of {len(need)} = {sum(s <= W for s in need.values()) / len(need):.0%}"
    )
spaces = collections.Counter()
for r in v3:
    seen = {
        u[0].split(".")[2]
        for f in report.repos[r]
        for u in f["uses"]
        if u[0].startswith("mesa.space.") and len(u[0].split(".")) > 2
    } | {
        i.split(".")[2]
        for f in report.repos[r]
        for i in f["imports"]
        if i.startswith("mesa.space.")
    }
    spaces.update(seen)
print("mesa.space classes:", spaces.most_common(8))
print(
    "DataCollector:",
    sum("DataCollector (still there)" in s for s in sets.values()),
    f"{sum('DataCollector (still there)' in s for s in sets.values()) / N:.0%}",
)
