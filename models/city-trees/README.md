# Which tree should the water truck visit first?

A heat wave dries out the trees in a city. A truck gives them water, one tree at a time. Should
it drive to the nearest tree, or to the tree that will die first?

![Share of the trees that is saved, for 20 to 200 trees and three rules](rules.png)

It depends on how much there is to do. With 40 trees, going to the tree that dies first saves
96% of them, against 85% for the nearest tree. With 120 trees the same rule saves only 36%,
against 65%.

## Why the good rule breaks

With 120 trees the truck can't save them all. The tree that dies first then often dies while the
truck is still on the road. The truck turns around and picks the next tree, but that one has been
drying in the meantime. On average this happens 67 times, and only 43 trees are saved.

One extra line fixes most of this: skip a tree that would be dead on arrival. Then going to the
tree that dies first is the best of these rules up to 100 trees. At 120 there is no clear winner.

With more trees the nearest tree is better. That truck drives 6 minutes for each visit with 200
trees. The other one crosses the city all the time and needs 33 minutes, even if it skips the
lost trees.

This is known from scheduling, where the rule is called "earliest deadline first": it is very good
as long as everything can be done in time, and it breaks down quickly when there is too much work.

## The model

- The city has 20 x 20 blocks. A `heat` property layer goes from 1 at the edge to 2 in the centre.
- The water of a tree is a `ContinuousState` that falls at the speed of the heat in its cell. A
  `Threshold` at zero lets the tree die at the exact moment, between two hours.
- Each tree starts with 0 to 100 units of water, chosen at random.
- The truck drives 20 blocks per hour, with one `Action` for each block, and watering a tree is
  another `Action` of half an hour. After each one, `on_idle` checks if the tree is still alive.
- A saved tree gets a water bag, which is enough for the rest of the heat wave.

There is no `step` method. A run of 100 hours only does something when a tree dies or an
action ends, and a `DataRecorder` stores the number of saved and dead trees every hour.

The figure shows one truck, and the mean of 30 cities. All rules are tried in the same cities.
The standard error of each difference between two rules is at most 1.5 percentage points.

## A mistake in the first version

At first a whole visit was one `Action`. The truck then only noticed on arrival that a tree had
died. With 120 trees, going to the tree that dies first saved 24% that way, and 36% now that the
truck can turn around. So a part of what I blamed on the rule came from my model. The other two
rules hardly changed.

## Is it right?

- One tree: it is saved exactly when the drive and the watering take less time than its water lasts.
- No driving: then the problem has a known best solution
  ([Moore, 1968](https://doi.org/10.1287/mnsc.15.1.102)). Going to the tree that dies first and
  skipping lost trees saves exactly that number, in 30 cities.
- Every tree ends up saved or dead, for all rules, and the last recorded row agrees with the trees.

## What it leaves out

- The truck knows the water of every tree. A real one would have to measure or guess it.
- It never plans further than one tree. A rule that looks at the whole route should do better.
- One bag of water saves a tree for good, and the truck never has to refill.
- The map is drawn once per hour, so the truck still seems to jump.

## Run it

```
pip install -r ../dutch-auction/requirements.txt
solara run app.py     # watch one city
python -m pytest      # a minute
python study.py       # results.csv and rules.png, a minute
```
