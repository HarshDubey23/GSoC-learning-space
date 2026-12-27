# What does my Mesa 3 model need for Mesa 4?

`mesa4check.py` reads your model and lists the lines that need a change for
Mesa 4.0, what to write instead, and the part of the migration guide about it.
It is one file and only needs Python. It doesn't run or change your code.

```
python mesa4check.py my_model/ my_notebook.ipynb
```

For [this small model](example.py) it prints, among other things:

```
These give no error, but the model does something else
======================================================

model.steps = ...: Mesa doesn't add 1 to it any more, so do that in step()
  https://mesa.readthedocs.io/latest/migration_guide.html#model-steps-removed
  example.py: 16

These give an error
===================

move_agent(): use agent.cell = grid[pos]
  https://mesa.readthedocs.io/latest/migration_guide.html#mesa-space-removed
  example.py: 10

model.running = False: call model.stop()
  https://mesa.readthedocs.io/latest/migration_guide.html#model-running-and-model-run-model-replaced-by-stop
  example.py: 23
```

The first group is the one to look at first. That model stops after 100 steps
in Mesa 3. In Mesa 4 its counter would stay at 0.

It can miss things. It knows a model by its class, or by a name such as `model`
if it can't find the class, so give it all files of a project together.

## Which changes do people run into?

I read 492 public projects that use Mesa 3, on 27 December 2026. 451 of them
(92%) need at least one change to run on Mesa's `main` (9cf0c258).

| Change | Projects | Warning before 4.0 |
|---|---|---|
| `Model(seed=...)` | 263 (53%) | in 3.5.5 |
| Grids in `mesa.space` | 170 (35%) | planned for 3.6, [#5011](https://github.com/mesa/mesa/pull/5011) |
| Calling `model.step()` | 165 (34%) | planned for 3.6, [#5062](https://github.com/mesa/mesa/pull/5062) |
| `model.running = False` | 164 (33%) | none |
| `make_space_component` | 141 (29%) | in 3.5.5 |
| `model.steps` | 132 (27%) | planned for 3.6, [#5011](https://github.com/mesa/mesa/pull/5011) |
| A dictionary as portrayal | 67 (14%) | in 3.5.5 |
| `batch_run` | 46 (9%) | none |
| `ContinuousSpace` or `PropertyLayer` in `mesa.space` | 42 (9%) | none |

Both pull requests are still open. Everything else is below 5%.

The grids in `mesa.space` are the most work, because every call on them changes.
These are the calls that most projects have to replace:

| Old | Projects | New |
|---|---|---|
| `grid.place_agent(agent, pos)` | 180 (37%) | `agent.cell = grid[pos]` |
| `agent.pos` | 103 (21%) | `agent.cell.coordinate` |
| `grid.get_cell_list_contents([pos])` | 76 (15%) | `grid[pos].agents` |
| `grid.move_agent(agent, pos)` | 58 (12%) | `agent.cell = grid[pos]` |
| `grid.get_neighborhood(pos, ...)` | 52 (11%) | `grid[pos].get_neighborhood(radius)` |

The agents have to inherit from `CellAgent` for this. With a plain `Agent`,
`agent.cell = grid[pos]` gives no error, but the grid doesn't know the agent.

How many of the 451 get a warning for everything they have to change?

| | Projects |
|---|---|
| Mesa 3.5.5 | 46 (10%) |
| With #5011 | 119 (26%) |
| With #5062 as well | 229 (51%) |
| If `running = False` also gave a warning | 354 (78%) |

`DataCollector` still works on `main`, so it isn't in the first table. 359
projects (73%) use it.

## How I counted

I searched GitHub for files that use Mesa together with `shuffle_do` or
`agents.do(`, which models for Mesa 3 often use. I left out copies of Mesa itself,
 projects that still use the schedulers of Mesa 2, projects that already
use the new way to run a model, and my own. GitHub shows at most 1,000 results
for a search, so this is a sample. The files were only read, never run. Many of
them are course projects, and private models can be different.

Two readers that I wrote separately, the one in `study/` and `mesa4check.py`,
find almost the same projects: 302 and 303 for `seed`, and 194 and 194 for
`running` (in a larger set of 599 projects). For `step()` it is 186 and 198,
because `mesa4check.py` also finds models with an unusual name. The first table
uses the lower number.

## Does the check work?

I took mesa-examples from 8 January 2026 and ran the 19 models that work on 3.5.5
for five steps on `main`.

| | Something listed | Nothing listed |
|---|---|---|
| Breaks | 13 | 0 |
| Runs | 3 | 3 |

The three models that run do need a change, but in a line that those five steps
don't reach. In Mesa's own examples for 4.0 it lists nothing.

Then I changed only what it told me to in a copy of the 19 models, and ran them
again for 25 steps. 18 of them run on `main` (e1e67dd7). The first time it was
16. The advice didn't say that agents on a grid have to be a `CellAgent`, and a
list that all agents share wasn't found. Both are fixed. The last model uses the
old meta-agents. Its lines are listed, but it needs a rewrite. I only checked
that the models run, not that they give the same results.

I also ran most kinds of old code on 3.5.5 and on `main`, to see if they give an
error or silently do something else.

```
python -m pytest test_mesa4check.py
```

To count again, run `api.py` once with each version of Mesa, then `find.py`,
`facts.py` and `final.py`, all in `study/`. The search takes about 12 minutes.
