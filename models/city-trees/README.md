# Which tree should the water truck visit first?

A heat wave dries out the trees in a city. A truck gives them water, one tree at a time. Should
it drive to the nearest tree, or to the tree that will die first?

![Share of the trees that is saved, for 10 to 200 trees and three rules](rules.png)

It depends on how much there is to do. With 40 trees, going to the tree that dies first saves
94% of them, against 85% for the nearest tree. With 120 trees the same rule saves only 24%,
against 65%.

## Why the good rule breaks

With 120 trees the truck can't save them all. The tree that dies first is then often a tree that
dies while the truck is still on the road, so more than half of the visits are too late. The next
tree has been drying in the meantime, and the same thing happens again.

One extra line fixes most of this: skip a tree that would be dead on arrival. Then going to the
tree that dies first is the best of these rules up to about 110 trees.

With more trees the nearest tree is better. That truck drives 6 minutes for each visit with 200
trees. The other one crosses the city all the time and needs 33 minutes, even if it skips the
lost trees.

Skipping lost trees hardly matters for the nearest-tree rule, which is rarely too late.

This is known from scheduling, where the rule is called "earliest deadline first": it is very good
as long as everything can be done in time, and it breaks down quickly when there is too much work.

## The model

- The city has 20 x 20 blocks. A `heat` property layer goes from 1 at the edge to 2 in the centre.
- The water of a tree is a `ContinuousState` that falls at the speed of the heat in its cell. A
  `Threshold` at zero lets the tree die at the exact moment, between two hours.
- Each tree starts with 0 to 100 units of water, chosen at random.
- A visit is an `Action`: the drive, at 20 blocks per hour, and half an hour for watering. When it
  ends, `on_idle` chooses the next tree.
- A saved tree gets a water bag, which is enough for the rest of the heat wave.

There is no `step` method. A run of 100 hours only does something when a tree dies or a visit
ends, and a `DataRecorder` stores the number of saved and dead trees every hour.

The figure shows one truck, and the mean of 50 cities. All rules are tried in the same cities.
The standard error of each difference between two rules is at most 1.5 percentage points.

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
- On the map the truck jumps to a tree when the visit is over.

## Run it

```
pip install -r ../dutch-auction/requirements.txt
solara run app.py     # watch one city
python -m pytest      # half a minute
python study.py       # results.csv and rules.png, two minutes
```
