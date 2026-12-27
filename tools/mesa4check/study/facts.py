"""Read the files that find.py listed and write down which Mesa names they use. The files themselves are not stored or run."""

import ast
import glob
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

MESA = sys.argv[1]  # a clone of Mesa, to leave out copies of its own files
found = {}
for f in glob.glob("found_*.json"):
    found.update(json.load(open(f)))
skip = re.compile(
    r"site-packages|(^|/)\.?venv|(^|/)env/|(^|/)mesa/(agent|agentset|model|time|space|examples|discrete_space|visualization|experimental|datacollection|batchrunner)|dist-packages|(^|/)node_modules",
    re.I,
)
own = re.compile(
    r"^(mesa|projectmesa)/|/mesa(-main|_main|-fork)?$|/mesa-examples$", re.I
)
rows = [(k.split(" ", 1), v[0]) for k, v in found.items()]
rows = [(r, p, s) for (r, p), s in rows if not skip.search(p) and not own.search(r)]
known = subprocess.run(
    ["git", "-C", MESA, "cat-file", "--batch-check"],
    input="\n".join(s for *_, s in rows),
    capture_output=True,
    text=True,
).stdout.splitlines()
rows = [r for r, k in zip(rows, known) if k.endswith("missing")]
seen, uniq = set(), []
for r in rows:
    if r[2] not in seen:
        seen.add(r[2])
        uniq.append(r)


def chain(n):
    parts = []
    while True:
        if isinstance(n, ast.Attribute):
            parts.append(n.attr)
            n = n.value
        elif isinstance(n, ast.Name):
            parts.append(n.id)
            break
        elif isinstance(n, ast.Subscript):
            parts.append("[]")
            n = n.value
        elif isinstance(n, ast.Call):
            parts.append("()")
            n = n.func
        else:
            parts.append("?")
            break
    return ".".join(reversed(parts))


def reporter(v, names):
    """What kind of thing is given to a DataCollector as a reporter?"""
    if isinstance(v, ast.Constant) and isinstance(v.value, str):
        return "name"
    if isinstance(v, ast.Lambda):
        arg = v.args.args[0].arg if v.args.args else None
        b = v.body
        if (
            isinstance(b, ast.Attribute)
            and isinstance(b.value, ast.Name)
            and b.value.id == arg
        ):
            return "lambda: attribute"
        if (
            isinstance(b, ast.Call)
            and isinstance(b.func, ast.Name)
            and b.func.id in ("getattr", "len")
            and b.func.id == "getattr"
        ):
            return "lambda: attribute"
        if (
            isinstance(b, ast.Call)
            and isinstance(b.func, ast.Attribute)
            and isinstance(b.func.value, ast.Name)
            and b.func.value.id == arg
        ):
            return "lambda: method of the model or agent"
        return "lambda: calculation"
    if isinstance(v, ast.Name):
        return "function" if v.id not in names else "variable"
    if isinstance(v, ast.Attribute):
        return "method"
    if isinstance(v, (ast.List, ast.Tuple)):
        return "function with arguments"
    return "other"


def collectors(tree, full):
    """The reporters of every DataCollector call, also if the dict is assigned to a name first."""
    dicts = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Dict):
            for x in n.targets:
                dicts[chain(x)] = n.value
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and full(chain(n.func)).endswith("DataCollector"):
            call = {}
            for name, v in [
                *zip(
                    (
                        "model_reporters",
                        "agent_reporters",
                        "agenttype_reporters",
                        "tables",
                    ),
                    n.args,
                ),
                *((k.arg, k.value) for k in n.keywords),
            ]:
                if isinstance(v, (ast.Name, ast.Attribute)):
                    v = dicts.get(chain(v), v)
                if name == "agenttype_reporters" and isinstance(v, ast.Dict):
                    call[name] = [
                        reporter(y, ())
                        for x in v.values
                        if isinstance(x, ast.Dict)
                        for y in x.values
                    ]
                elif isinstance(v, ast.Dict):
                    call[name] = (
                        [reporter(x, ()) for x in v.values]
                        if name != "tables"
                        else ["table"] * len(v.values)
                    )
                elif not (isinstance(v, ast.Constant) and v.value is None):
                    call[name] = ["not a dict"]
            out.append(call)
    return out


def facts(text):
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError):
        return None
    imports, stars = {}, []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name.split(".")[0] == "mesa":
                    imports[a.asname or a.name.split(".")[0]] = (
                        a.name if a.asname else "mesa"
                    )
                if a.name.startswith("mesa."):
                    stars.append(a.name)
        elif (
            isinstance(n, ast.ImportFrom)
            and n.module
            and n.module.split(".")[0] == "mesa"
            and not n.level
        ):
            for a in n.names:
                imports[a.asname or a.name] = f"{n.module}.{a.name}"
    if not imports:
        return None

    def full(c):
        head, _, rest = c.partition(".")
        return imports[head] + ("." + rest if rest else "") if head in imports else c

    uses, classes = [], []

    def visit(n, cls, fn):
        if isinstance(n, ast.ClassDef):
            classes.append(
                [
                    n.name,
                    [full(chain(b)) for b in n.bases],
                    [
                        m.name
                        for m in n.body
                        if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
                    ],
                ]
            )
            cls = n.name
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fn = n.name
        if isinstance(n, ast.Assign):
            for x in n.targets:
                if isinstance(x, ast.Attribute) and x.attr == "running":
                    uses.append(
                        [
                            full(chain(x)),
                            "set "
                            + (
                                str(n.value.value)
                                if isinstance(n.value, ast.Constant)
                                else "?"
                            ),
                            cls,
                            fn,
                            n.lineno,
                        ]
                    )
        if isinstance(n, ast.Call):
            uses.append(
                [
                    full(chain(n.func)),
                    "call",
                    cls,
                    fn,
                    n.lineno,
                    len(n.args),
                    [k.arg for k in n.keywords],
                ]
            )
        elif isinstance(n, ast.Attribute):
            uses.append(
                [full(chain(n)), type(n.ctx).__name__.lower(), cls, fn, n.lineno]
            )
        elif (
            isinstance(n, ast.Return)
            and isinstance(n.value, (ast.Dict, ast.Name))
            and fn
            and "portray" in fn.lower()
        ):
            uses.append(
                ["return " + type(n.value).__name__, "return", cls, fn, n.lineno]
            )
        for c in ast.iter_child_nodes(n):
            visit(c, cls, fn)

    try:
        visit(tree, None, None)
    except RecursionError:
        return None
    return {
        "collectors": collectors(tree, full),
        "imports": sorted(set(imports.values()) | set(stars)),
        "uses": uses,
        "classes": classes,
        "lines": text.count("\n"),
    }


TEXT = {}  # only in memory, to run the checker on whole projects


def fetch(chunk):
    q = (
        "query{"
        + "".join(
            f'a{i}:repository(owner:{json.dumps(r.split("/")[0])},name:{json.dumps(r.split("/")[1])}){{stargazerCount pushedAt object(oid:"{s}"){{... on Blob{{text isTruncated}}}}}}'
            for i, (r, p, s) in enumerate(chunk)
        )
        + "}"
    )
    for _ in range(3):
        o = subprocess.run(
            ["gh", "api", "graphql", "-f", "query=" + q],
            capture_output=True,
            text=True,
            encoding="utf8",
        )
        try:
            data = json.loads(o.stdout)["data"]
            break
        except Exception:
            data = {}
    out = []
    for i, (r, p, s) in enumerate(chunk):
        d = (data or {}).get(f"a{i}")
        t = d and d["object"] and d["object"].get("text")
        f = facts(t) if t else None
        if f:
            TEXT.setdefault(r, {})[p] = t
            out.append(
                {
                    "repo": r,
                    "path": p,
                    "stars": d["stargazerCount"],
                    "pushed": d["pushedAt"][:10],
                    **f,
                }
            )
    return out


if __name__ == "__main__":
    done = json.load(open("facts.json")) if os.path.exists("facts.json") else []
    have = {(d["repo"], d["path"]) for d in done}
    todo = [u for u in uniq if (u[0], u[1]) not in have]
    print(
        len(found),
        "files found,",
        len(uniq),
        "after leaving out copies,",
        len(todo),
        "to read",
    )
    with ThreadPoolExecutor(3) as ex:
        for part in ex.map(fetch, [todo[i : i + 25] for i in range(0, len(todo), 25)]):
            done += part
    import mesa4check

    json.dump(
        {r: mesa4check.check(t) for r, t in TEXT.items()}, open("checked.json", "w")
    )
    json.dump(done, open("facts.json", "w"))
    print(
        len(done), "files use Mesa, in", len({d["repo"] for d in done}), "repositories"
    )
