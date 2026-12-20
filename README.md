# Mesa GSoC learning space

My space for learning Mesa by building models with it, following the
[Mesa GSoC learning-space template](https://github.com/mesa/GSoC-learning-space).
Why I am here: [motivation.md](motivation.md).

## Models

| model | question | Mesa features |
|---|---|---|
| [Sequential Dutch auctions](models/sequential_dutch_auctions/) | When identical lots are sold one after another and some bidders are myopic, how fast do prices fall, and who pays for it? Second round: why prices fall, what reaction delays change, other value distributions, and bidders who imitate. | `ContinuousState`, `Threshold` with a moving `Observable` limit, event scheduling, deep-copy rewind, `SolaraViz` |

Each model folder has its own README with the question, the exact theory it is checked
against, an analysis plan committed before the runs, the results, and what building it
taught me about Mesa.

## Mesa issues and PRs linked to this work

- [mesa#4907](https://github.com/mesa/mesa/pull/4907): lets a `ContinuousState` with a
  callable rate be pickled. The auction model needs it to be pickled mid-run.
- [mesa#4336](https://github.com/mesa/mesa/issues/4336): settling the `ContinuousState`
  design, including the order in which a state and its threshold limit are set up. The
  auction model has to set the limit first.
