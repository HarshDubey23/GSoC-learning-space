# Rare events: why save a model while it is running?

Mesa's virus example ends quickly: in half of the runs the virus is gone after five weeks.
How likely is it that it's still around after 200 days?

![Chance that the virus is still around, for every day up to 200](chance.png)

For the network and the first patient used here, the answer is 1 in 234 million. I ran the
model 120,000 times and no run got to day 150. Saving the running model gives an estimate in
11 seconds. It also shows how the virus lasts that long, and which assumption that depends on.

## How it works

1. Start 200 runs, and stop them at day 10.
2. Save the ones where somebody is still infected, with `pickle.dumps`.
3. Start 200 new runs from those, each with new random numbers, and go on to day 20.
4. Repeat until day 200, and multiply the shares that were still going.

After the first weeks each share is around a third. That is easy to estimate, but all twenty
together make a very small number. This is an old idea, known as splitting or "go with the
winners". It is about 15 lines, `by_saving` in [rare_events.py](rare_events.py).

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

## How does the virus last that long?

It could go round and round in the network. But the saved runs that got to day 200 show something
else: almost always only one person is ill, and has been for a very long time.

![How long people have been ill on day 200, and the chance if nobody is ill for over 30 days](how.png)

| Ill for at least | Exact share | From the saved runs |
| --- | --- | --- |
| 50 days | 72% | 74% |
| 100 days | 45% | 47% |
| 150 days | 18% | 21% |

The exact share needs only one line. In this model everybody who is ill has a chance of 0.88 to
be ill tomorrow too, no matter how long it has taken already. So the mean number of people who are
ill from day 100 to day 200 without a break is the mean number on day 100, times 0.88^100.

In the end the virus survives each day with a chance of 0.885. That is hardly more than the 0.88
of a single person who doesn't get better. Infecting others adds almost nothing.

## What does that depend on?

On an assumption that is easy to miss: getting better has no memory. Somebody who has been ill for
100 days is as likely to be ill tomorrow as somebody who caught it yesterday. For most illnesses
that isn't realistic.

So I ran it again with a limit of 30 days. Only 2% of the illnesses last longer than that, so it
looks like a small change:

| Day | Mesa's example | Nobody ill for over 30 days | |
| --- | --- | --- | --- |
| 30 | 0.602 | 0.597 | the same |
| 50 | 1.32e-1 | 8.2e-2 | 1.6 times less likely |
| 100 | 6.4e-4 | 1.0e-4 | 6 times |
| 200 | 4.3e-9 | 6.7e-11 | 64 times |

In the first month you can't see the difference between the two models. For the rare event it
decides the answer. So an estimate like "1 in 234 million" says as much about the assumptions as
about the virus, and it's worth looking at the runs behind it before believing it.

## What does it cost?

The processor time that is needed for the same spread:

| Day | From saved runs | From separate runs |
| --- | --- | --- |
| 50 | 11 s | 2 s |
| 100 | 11 s | 1.5 minutes |
| 150 | 11 s | 3 hours |
| 200 | 11 s | 31 days |

The times for separate runs are calculated from the exact chance and the measured time of a run.
The 11 seconds are for the whole estimate up to day 200, which includes the other days.

- **For something common, just run the model many times.** Up to day 50 there is nothing to
  gain from saving.
- **It also works without saving**, if you remember all seeds and replay every run from day 0.
  Then this estimate needs about ten times as many steps, and more for a longer period.
- **`copy.deepcopy` works too**, and gives exactly the same estimates. Pickle is only faster,
  because a run is saved once and loaded many times: 10 s for an estimate, against 15 s.
- The runs have to get to the rare event step by step. This doesn't help with something that
  happens out of nowhere on a single day.
- The exact calculation only works for a small network. The estimate doesn't need it.

## A mistake in the first version

The network came from a seed. When I updated Mesa, the same seed gave another network, and the code
no longer gave the numbers in this README. No test noticed. Now the links are written out in the
code, and a test compares the exact chance with the stored one.

## What it needs from Mesa

- A model that can be pickled between two steps, and goes on exactly like the original.
- One place to give the copy new random numbers. Here that is `model.random.seed(...)`, because
  the agents and the network share that object with the model, also after loading.

## Run it

```bash
pip install -r ../dutch-auction/requirements.txt
python -m pytest          # about 40 seconds
python study.py           # about 10 minutes, writes results.json
python figure.py          # draws chance.png and how.png
```
