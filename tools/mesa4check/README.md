# What does my Mesa 3 model need for Mesa 4?

`mesa4check.py` reads your model and lists the lines that need a change for
Mesa 4.0, with a link to the right part of the migration guide. It is one file
and only needs Python. It doesn't run or change your code.

```
python mesa4check.py my_model/
```

```
my_model/model.py:14: Model(seed=...): write rng=seed. https://mesa.readthedocs.io/latest/migration_guide.html#seed-parameter-removed
my_model/model.py:52: model.running = False: call model.stop(). https://mesa.readthedocs.io/latest/migration_guide.html#model-running-and-model-run-model-replaced-by-stop
```

It can miss things. It recognizes a model by its class or by a name such as
`model`, so a model with another name is easy to miss.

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
find almost the same projects: 302 and 303 for `seed`, 194 and 194 for
`running`, 186 and 185 for `step()` (in a larger set of 599 projects).

## Does the check work?

I took mesa-examples from 8 January 2026 and ran the 19 models that work on 3.5.5
for five steps on `main`.

| | Something listed | Nothing listed |
|---|---|---|
| Breaks | 13 | 0 |
| Runs | 3 | 3 |

The three models that run do need a change, but in a line that those five steps
don't reach. In Mesa's own examples for 4.0 it lists nothing. An earlier test
on newer versions of these examples did show two changes that it missed. It
finds them now, but there will be more.

```
python -m pytest test_mesa4check.py
```

To count again, run `api.py` once with each version of Mesa, then `find.py`,
`facts.py` and `final.py`, all in `study/`. The search takes about 12 minutes.
