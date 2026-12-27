"""Write every public name of the Mesa on the path: modules, classes with their members, and the parameters of functions."""

import importlib
import inspect
import json
import pkgutil
import sys
import warnings

warnings.simplefilter("ignore")
import mesa


def params(f):
    try:
        return [
            [p.name, p.kind.name, p.default is not p.empty]
            for p in inspect.signature(f).parameters.values()
        ]
    except (TypeError, ValueError):
        return None


out = {}
mods = ["mesa"] + [
    m.name
    for m in pkgutil.walk_packages(mesa.__path__, "mesa.")
    if ".examples" not in m.name
]
for name in mods:
    try:
        mod = importlib.import_module(name)
    except Exception as e:
        print("skipped", name, type(e).__name__, file=sys.stderr)
        continue
    names = {}
    for n, o in vars(mod).items():
        if n.startswith("_"):
            continue
        if inspect.ismodule(o):
            if o.__name__.startswith("mesa"):
                names[n] = {"kind": "module", "is": o.__name__}
        elif inspect.isclass(o) and (o.__module__ or "").startswith("mesa"):
            members = {
                m: params(getattr(o, m, None)) for m in dir(o) if not m.startswith("_")
            }
            names[n] = {
                "kind": "class",
                "is": f"{o.__module__}.{o.__qualname__}",
                "init": params(o.__init__),
                "members": members,
            }
        elif inspect.isfunction(o) and (o.__module__ or "").startswith("mesa"):
            names[n] = {
                "kind": "function",
                "is": f"{o.__module__}.{o.__qualname__}",
                "params": params(o),
            }
        else:
            names[n] = {
                "kind": "other"
            }  # Solara components, constants and names from other packages
    out[name] = names
json.dump(out, open(sys.argv[1], "w"), indent=0)
print(mesa.__version__, len(out), "modules", sum(len(v) for v in out.values()), "names")
