"""List public Python files that use Mesa 3, from GitHub code search. Only names are stored."""

import json
import subprocess
import sys
import time

queries = [
    '"from mesa" shuffle_do',
    '"from mesa" "self.agents.do("',
    '"import mesa" shuffle_do',
    '"import mesa" "agents.do("',
    '"mesa.discrete_space"',
    '"from mesa.experimental.cell_space"',
    '"mesa.visualization" SolaraViz',
    '"mesa.visualization" make_space_component',
    '"mesa.visualization" make_plot_component',
    '"from mesa" "create_agents"',
    '"from mesa" "agents_by_type"',
    '"from mesa" "super().__init__(seed=seed)"',
    '"import mesa" "super().__init__(seed=seed)"',
    '"from mesa.experimental"',
    '"mesa.batch_run"',
    '"from mesa.batchrunner" batch_run',
]
found = {}
t0 = time.time()
start = int(sys.argv[1])
stop = int(sys.argv[2])
for q in queries[start:stop]:
    for page in range(1, 11):
        for attempt in range(4):
            r = subprocess.run(
                [
                    "gh",
                    "api",
                    "-X",
                    "GET",
                    "search/code",
                    "-f",
                    f"q={q} language:python",
                    "-f",
                    "per_page=100",
                    "-f",
                    f"page={page}",
                    "--jq",
                    ".total_count, (.items[]|[.repository.full_name,.path,.sha,(.repository.fork|tostring)]|@tsv)",
                ],
                capture_output=True,
                text=True,
                encoding="utf8",
            )
            if r.returncode == 0:
                break
            time.sleep(12)
        lines = r.stdout.splitlines()
        time.sleep(6.5)
        if len(lines) < 2:
            break
        for l in lines[1:]:
            repo, path, sha, fork = l.split("\t")
            found[f"{repo} {path}"] = [sha, fork, q]
        if len(lines) < 101:
            break
    print(
        q,
        lines[0] if lines else r.stderr[:80],
        "-> files so far",
        len(found),
        f"{time.time() - t0:.0f}s",
        flush=True,
    )
    json.dump(found, open(f"found_{start}.json", "w"))
