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

## More trucks only help if they talk

Four trucks that can't tell each other where they are going, and start at the same depot, save
exactly as many trees as one truck. They all see the same city from the same corner, so they pick
the same tree every time and drive through the city as a convoy.

How far does their radio have to reach? With 200 trees and 4 trucks that skip lost trees:

![Trees saved by 4 trucks, for radio ranges from nothing to the whole city](radio.png)

**The best rule depends on the radio.** If it reaches 1 block or less, the nearest tree is the
better rule. At 2 blocks the two are nearly the same. From 4 blocks on it's the tree that dies
first, and with a radio for the whole city that rule saves 98%, against 83%.

- **Trucks that go to the nearest tree hardly need a radio.** Two of them can only pick the same
  tree if they are close to each other already. If they start at different corners, they save 78%
  without any radio, and 83% with one. The distance between them divides the work.
- **The tree that dies first is the same tree from everywhere.** So these trucks keep meeting at
  the same trees, wherever they start. Without a radio 4 trucks save 55%, against 44% for one.

This also changes the answer from above. One truck with 200 trees should take the nearest one. But
4 trucks with a good radio have enough time, and then the tree that dies first is better again.

## What if the truck has to refill?

At first my truck never ran out of water. Now it can have a tank. When that is empty, the truck
drives back to the depot in the corner and fills it, which takes half an hour. In these runs both
rules skip trees that would be dead on arrival.

![Trees saved for tanks of 1 to 20 trees, with one and two trucks](tank.png)

**The best rule stays the same.** With 40 trees it's the first to die, for every tank. With 120
trees and one truck, the two rules stay within 2 percentage points of each other.

**A second truck helps more than a bigger tank.** With 120 trees, two trucks that can only water
2 trees before they have to go back save 71%. One truck that never has to go back saves 66%.

## One number that says which rule to use

The best rule changes with the trees, the trucks, their speed and the radio. Can a city know it in
advance? `pressure` is the number of hours of work that come in for each hour that a truck has. In
every hour, a share of `heat / 100` of the trees reaches its last hour, and each of them needs the
watering time and a drive between two random places.

![Trees gained by going to the first to die, against pressure](pressure.png)

Each point is another mix of trees, trucks, speed, watering time, radio and error, all drawn at
random. The dashed line is the best limit in cities of 20 x 20 blocks.

**It works, also in cities of another size.** Below 1, the tree that dies first is the better rule
in 95% of the mixes. Above 2, it is in 5%. This is what each choice loses in the cities on the
right, compared with the better rule for every mix:

| Choice | Trees lost |
|---|---|
| `pressure`, with the limit from 20 x 20 blocks | 0.6% |
| Trees per truck, with its best limit from 20 x 20 blocks | 1.1% |
| Always the first to die | 1.3% |
| Always the nearest | 6.3% |

**It doesn't know that trucks can do the same work twice.** With a radio of 4 blocks or less and
an error above 50%, it loses 4.2% of the trees in the cities on the left, against 0.5% with a
better radio.

**It isn't the best number.** The hours of driving alone lose 0.4%. That makes sense, because
going to the nearest tree only saves driving. Without any driving, the tree that dies first is the
better rule for every pressure.

I wrote down in [pressure.py](pressure.py) what I expected before I ran it. All five predictions
were right, but none of them was about driving alone.

**Counting the refills makes it worse.** I drew 512 more mixes, with tanks of 1 to 10 trees, and
added the hours of refilling to `pressure`. With the same limit, it then loses 0.6% of the trees,
and 0.3% if I leave the refills out. In [tank.py](tank.py) I had expected the opposite. I think
it's for the same reason as above: going to the nearest tree doesn't save any refills.

### After another spring it doesn't work

All of these cities start with trees that have anything from 0 to 100 units of water. After a wet
spring no tree is nearly dry, and after a dry one no tree is full. So I also drew the driest and the
wettest tree of each city at random, in two groups of 256 mixes:

| Choice | Trees lost, first group | Second group |
|---|---|---|
| `pressure`, with the limit from above | 3.6% | 3.3% |
| `busiest`, which also counts when the work comes in | 3.2% | 2.8% |
| `pressure`, but only if a tree has less than 20 units | 1.0% | 1.1% |
| Always the first to die | 5.9% | 6.2% |
| Always the nearest | 1.1% | 0.9% |

![Trees gained by going to the first to die, against the water of the driest tree](springs.png)

**Going to the tree that dies first mostly helps if some trees are nearly dry at the start.** If the
driest tree has less than 20 units, it's the better rule in about 40% of the mixes, and otherwise in
about 10%. I think that's because nothing is urgent yet in the other cities. The truck can use that
time to save many trees that are close together.

So `pressure` is only for cities like the ones above. If you don't know how dry the trees are, always
going to the nearest one is the safest of these choices. I expected something else: that `busiest`
would work, and after the first group that the third choice would beat always the nearest. Both were
wrong. [springs.py](springs.py) has what I wrote down before each run.

## Does it help to look ahead?

The truck can also try both rules before it picks a tree. It copies the whole city with
`copy.deepcopy`, lets one copy go on with each rule until the end of the heat wave, and then does
what the better copy did first. At the next tree it does the same again.

![Trees saved by the two rules and by looking ahead](ahead.png)

**It helps when there is too much to do.** With 40 trees it changes nothing, and with 80 hardly
anything. With 120 trees or more it saves 5 more trees on average than the better of the two rules,
and it saves more in every single city.

**It comes close to the best route.** In 30 cities with only 12 trees, and a slow truck, all routes
can be tried. The best ones save 324 trees together, looking ahead 319, and the two rules 311 and
276.

**But only if the truck knows its city.** In the figure on the right it is wrong about the water in
each tree. Up to 25% wrong, looking ahead still saves 3.5 trees more than going to the nearest one.
At 50% there is no clear difference. And at 100% it saves only 67 trees, against 78 for the nearest
tree, and it is worse in every city. A plan with wrong numbers is worse than a simple rule that
hardly needs them.

As long as the truck is right, looking ahead can't be worse than both rules. The better copy shows
how many trees the truck can still save, and going on with that rule saves exactly that many.

## The model

- The city has 20 x 20 blocks. A `heat` property layer goes from 1 at the edge to 2 in the centre.
- The water of a tree is a `ContinuousValue` that falls at the speed of the heat in its cell.
  `when_below(0, ...)` lets the tree die at the exact moment, between two hours.
- Each tree starts with 0 to 100 units of water, chosen at random.
- The truck drives 20 blocks per hour, with one `Action` for each block, and watering a tree is
  another `Action` of half an hour. After each one, `on_idle` checks if the tree is still alive.
- A saved tree gets a water bag, which is enough for the rest of the heat wave.
- When a truck picks a tree, it leaves out the trees that other trucks within `radio` blocks are
  going to. It doesn't hear about it if another truck picks the same tree later.

There is no `step` method. A run of 100 hours only does something when a tree dies or an
action ends, and a `DataRecorder` stores the number of saved and dead trees every hour.

All figures except the one about pressure show the mean of 30 cities, the first and the last one
for one truck. All rules are tried in the same cities. The standard error of each difference
between two rules is at most 1.5 percentage points.

## Where Mesa helped, and where it didn't

- **A tree dies at the right moment by itself.** In the first version I needed a second attribute
  next to the water, to stop it when a tree is saved. With `ContinuousValue` I set the rate to 0.
- **A truck can change its mind.** Each block is an `Action`, and `on_idle` runs after every one of
  them. The tank only needed one new `Action`, to refill it.
- **The same time isn't always the same time.** After 20 blocks a truck is at
  1.0000000000000002 hours, and after watering a tree and 10 blocks at 1.0000000000000004. In 4 of
  240 cities, other trees were saved than when I counted in whole units of 3 minutes. I
  [reported it](https://github.com/mesa/mesa/issues/4145#issuecomment-8012744010).
- **Not every city can be copied.** Looking ahead needs `copy.deepcopy`. With a `SQLRecorder` that
  stops with `cannot pickle 'sqlite3.Connection' object`. The city records in memory, and that
  works.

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
- A copy that goes on with the rule that the truck picked saves as many trees as the truck expected,
  at every choice. That only works if a copy goes on exactly like the city.
- With a tank, five trees are saved at exactly the times that I get by hand, and a tank for all
  trees gives the same city as no limit.
- Four trucks without a radio are at the same corner as one truck would be, after every hour. With
  a radio for the whole city, two trucks never go to the same tree.

## What it leaves out

- The truck sees at the next corner when another truck has saved the tree it is going to.
- A guess about a tree never gets better, not even when the truck drives past it.
- Looking ahead only compares two rules. The best route could save more trees.
- One bag of water saves a tree for good.
- A truck only goes back when its tank is empty, also if it passes the depot with one bag left.
- The map is drawn once per hour, so the truck still seems to jump.

## Run it

```
pip install -r ../dutch-auction/requirements.txt
solara run app.py     # watch one city, press Reset after you change a setting
python -m pytest      # two minutes
python study.py       # results.csv and rules.png, a minute
python radio.py       # radio.csv and radio.png, five minutes
python ahead.py       # ahead.csv and ahead.png, an hour
python pressure.py    # pressure.csv and pressure.png, 20 minutes
python tank.py        # tank.csv, tank_designs.csv and tank.png, 5 minutes
python springs.py     # springs.csv and springs.png, 5 minutes
```
