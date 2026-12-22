# Rare events: why save a model while it is running?

Mesa's virus example ends quickly: in half of the runs the virus is gone after five weeks.
How likely is it that it's still around after 200 days?

![Chance that the virus is still around, for every day up to 200](chance.png)

For the network and the first patient used here, the answer is 1 in 234 million. I ran the
model 120,000 times and no run got to day 150. Saving the running model gives an estimate in
12 seconds.

## How it works

1. Start 200 runs, and stop them at day 10.
2. Save the ones where somebody is still infected, with `pickle.dumps`.
3. Start 200 new runs from those, each with new random numbers, and go on to day 20.
4. Repeat until day 200, and multiply the shares that were still going.

After the first weeks each share is around a third. That is easy to estimate, but all twenty
together make a very small number. This is an old idea, known as splitting or "go with the winners". It is about 15 lines,
`by_saving` in [rare_events.py](rare_events.py).

## Is it right?

For one network of 10 people the exact chance can be calculated, by following all 3^10 = 59,049
states of the network. I repeated the estimate 60 times:

| Day | Exact chance | Mean of the estimates | Spread of one estimate |
| --- | --- | --- | --- |
| 50 | 1.32e-1 | 1.28e-1 | 14% |
| 100 | 6.44e-4 | 6.69e-4 | 35% |
| 150 | 1.81e-6 | 1.92e-6 | 58% |
| 200 | 4.27e-9 | 4.49e-9 | 77% |

These means are within 1.3 standard errors of the exact chance. One estimate for day 200 can
easily be off by a factor of two, so repeat it a few times.

## What does it cost?

The processor time that is needed for the same spread:

| Day | From saved runs | From separate runs |
| --- | --- | --- |
| 50 | 12 s | 3 s |
| 100 | 12 s | 2 minutes |
| 150 | 12 s | 5 hours |
| 200 | 12 s | 47 days |

The times for separate runs are calculated from the exact chance and the measured time of a run.
The 12 seconds are for the whole estimate up to day 200, which includes the other days.

- **For something common, just run the model many times.** Up to day 50 there is nothing to
  gain from saving.
- **It also works without saving**, if you remember all seeds and replay every run from day 0.
  Then this estimate needs about ten times as many steps, and more for a longer period.
- **Pickle suits this better than `copy.deepcopy`.** A run is saved once and loaded many times,
  and loading takes 0.5 ms, against 1.4 ms for a deep copy.
- The runs have to get to the rare event step by step. This doesn't help with something that
  happens out of nowhere on a single day.
- The exact calculation only works for a small network. The estimate doesn't need it.

## What it needs from Mesa

- A model that can be pickled between two steps, and goes on exactly like the original.
- One place to give the copy new random numbers. Here that is `model.random.seed(...)`, because
  the agents and the network share that object with the model, also after loading.

## Run it

```bash
pip install -r ../dutch-auction/requirements.txt
python -m pytest          # about 20 seconds
python study.py           # about 10 minutes, writes results.json
python figure.py          # draws chance.png
```
