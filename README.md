# Learning Mesa through auctions

[![tests](https://github.com/HarshDubey23/GSoC-learning-space/actions/workflows/tests.yml/badge.svg)](https://github.com/HarshDubey23/GSoC-learning-space/actions/workflows/tests.yml)

I'm [Harsh Dubey](motivation.md). I use this repository to work through
agent-based modelling questions where I can check the simulation against
a calculation or a real observation.

## [Sequential Dutch auctions](models/dutch-auction/)

A bidder decides to buy first and still loses. How much does the time
between a decision and a button press change the price? Can the bidder
recover by pressing earlier?

![Mean prices over five sales for different mixes of bidding rules](models/dutch-auction/figures/2_price_paths.png)

The lines show what happens as more bidders treat every sale as their
last chance. In the interactive model you can rewind to the third sale,
keep the first two winners, and change how the remaining bidders react.

| Start here | What you can check |
| --- | --- |
| [Run the auction](models/dutch-auction/README.md) | Follow the clock and compare two paths through the same market. |
| [Timing and field evidence](models/dutch-auction/FINDINGS.md) | See where early presses work and where the model misses the pattern in Dutch rose auctions. |
| [Work through the maths](models/dutch-auction/DERIVATIONS.md) | Derive the price path and check whether a delay changes the winner. |
| [Original research notes](models/dutch-auction/RESEARCH.md) | Read the predictions, experiments and limitations for the first two rounds. |

## [Rare events](models/rare-events/)

How likely is something that happens once in 234 million runs? Saving Mesa's virus example
while it is running gives an estimate in 11 seconds, which I checked against the exact chance.
The saved runs also show how the virus lasts so long: one person doesn't get better.

![Chance that the virus is still around: exact, from saved runs, and from separate runs](models/rare-events/chance.png)

## [Waiting](models/waiting/)

Which building blocks do models need in which agents wait for a bed, a charger or a doctor? A queue
and a counter of places were enough for eight kinds of waiting, which I checked against exact
results, and for three existing models. If patients queue for a doctor and a room separately, the
whole clinic can stop.

![Patients treated over time: with two queues and a mixed order, all runs stop](models/waiting/stuck.png)

## [Trees in a heat wave](models/city-trees/)

Should a water truck drive to the nearest tree, or to the one that will die first? With 40 trees
the second rule is better. With 120 trees it saves 36% of them, against 65% for the nearest tree.
With several trucks it depends on how far they can talk to each other: without a radio, four trucks
from one depot save no more than one.

A truck that first tries both rules on a copy of the city does better than either of them, but only
if it knows how dry the trees are.

![Share of the trees that is saved, for 20 to 200 trees and three rules](models/city-trees/rules.png)

## [Bad smog in Delhi](models/delhi-smog/)

I live next to Delhi. When the smog gets really bad, building work has to stop, and many of the
workers are paid by the day. When should such a ban start, and when can it end? The model goes to
one real evening of last winter and tries five rules from there. I also tried to measure how much
the bans help. In four winters of data I can't see an effect, but a small one could hide in it.

![The AQI and the bans of last winter, and the days with a ban for three rules](models/delhi-smog/paths.png)

## [Moving a model to Mesa 4](tools/mesa4check/)

A small script that lists the lines of a Mesa 3 model that need a change for
Mesa 4, and a count of how often 492 public projects run into each change.

## What the auction exposed in Mesa

- [Saving a running clock](https://github.com/mesa/mesa/pull/4907) exposed a
  serialization failure with a callable rate. The `ContinuousValue` that replaced it can be saved,
  and a [test](models/dutch-auction/tests/test_model.py) checks that the auction then ends the same way.
- [Threshold initialization](https://github.com/mesa/mesa/issues/4336)
  matters when the next bid sets a moving limit. The [clock](models/dutch-auction/model.py)
  sets that limit before arming the price and handles bids at the opening price explicitly.

Built from the [Mesa learning-space template](https://github.com/mesa/GSoC-learning-space).
