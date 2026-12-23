# Can bidders undo a reaction delay?

If every bidder knows exactly how long a press will take, the most useful
comparison is with the same bidders facing no delay at all. This extension
uses two experiments. One changes every bidder's timing across five lots.
The other lets one bidder optimize against a fixed population in a single
auction. Both are exploratory follow-ups to [E1](RESEARCH.md).

## When pressing earlier works

Take a target price of 0.60, a speed of 0.5 and a delay of 0.2. A press
at 0.70 lands at 0.60. A target of 0.95 would require pressing at 1.05.
The clock opens at 1, so even the earliest possible press lands at 0.90.

For each seed from 0 through 1,999, [study_timing.py](study_timing.py)
draws ten independent uniform values and runs five sales with the Weber
rule. Delays are independent uniform draws on [0, 0.4], fixed across lots.
The same values appear in all three runs. The two delayed runs also share
the same delays. Only the timing policy changes.

| Speed | Mean revenue loss ignoring delay | Mean loss pressing early | Markets with a changed winner sequence after compensation |
| --- | ---: | ---: | ---: |
| 0.2 | 0.19421 | 0 | 0% |
| 0.5 | 0.46649 | 0 | 0% |
| 1.0 | 0.87482 | 0.00057 | 0.50% |
| 2.0 | 1.50174 | 0.23172 | 70.85% |

The losses use the zero-delay market as the reference. The paired
[95% intervals](results/timing.md) describe simulation uncertainty.
At speed 1, 2.65% of markets hit the opening limit, although only
0.50% changed winner order. A losing bidder can hit the limit too.

The recovery at speed 0.2 follows from a bound. The largest bid factor
is 5/6 and the maximum advance is 0.08, so every decision fits. At
speed 0.5 the simple bound exceeds 1. The zero observed loss there is a
sample result. It does not guarantee recovery on a new set of draws.

## Correcting only part of the delay

A bidder may know roughly how slow it is without knowing exactly. In
[study_partial.py](study_partial.py) every bidder presses early by half
its delay instead of all of it, in the same markets as above.

Half the correction removes about half the revenue loss. At speed 0.5
the loss falls from 0.46649 to 0.24101. Efficiency improves faster: the
surplus lost falls to 0.26 of the uncorrected loss at speed 0.2, close
to the quarter the square law from E1 predicts for half the delay.

The fastest clock breaks the pattern. At speed 2, full correction loses
4.78% of the possible surplus and half correction only 3.35%. Under full
correction, every top-five bidder left without a lot had wanted to press
before the clock opened. Those are slow bidders with high values. They
press at the opening and land below their target, while everyone else
lands exactly on theirs. Under half correction the bidders left out are
mostly ordinary near-ties, and each such market loses 0.189 of value
instead of 0.326. The [full table](results/partial_compensation.md) has
all four speeds.

## When the other bidders still react late

With a single lot, one bidder knows its own delay and the distribution
of the other nine delays. Rivals keep the ordinary uniform first-price
bid. The bidder chooses a landing price to maximize its expected surplus.
It cannot look at the rivals' realized values or delays. See the
[optimization](DERIVATIONS.md#one-strategic-bidder) and [code](strategies.py).

At speed 0.5, the mean gain per auction was **0.00411** over ignoring delay
and **0.00254** over just pressing early. The second comparison matters.
Knowing how late rivals tend to be changes what price is worth targeting.
Individual draws can still produce a loss. The intervals and all four speeds
are in the [one-lot table](results/timing.md).

```python
from model import SequentialDutchAuction

game = SequentialDutchAuction(
    n_lots=1, timing="best_response", clock_speed=0.5, mean_delay=0.2, rng=42
)
game.run_to_end()
print(game.sales[0], game.bidders[0].surplus)
```

This is a unilateral best response. If rivals optimize too, the assumed
distribution changes. With several lots, the value of waiting also changes.
Neither experiment solves that dynamic game.

## A clock that slows down

A press loses the price that passes during the delay, so only the speed near
the sale matters. The two-speed clock falls at 2 and drops to 0.1 at a given
price. I compared it with one steady speed that takes the same mean time per
lot, over 1,000 paired markets with mean delay 0.2.

Slowing down at 0.6 cut the revenue loss from 0.316 to 0.107 and the efficiency
loss from 0.0112 to 0.0029. The two-speed clock lost less at all four prices I
tried (0.4 to 0.7). [Full table](results/two_speeds.md).

The seller has to know roughly where the bids are: slowing down at 0.4 is too
late for many first sales and loses 0.422. Bidders here ignore both the delay
and the change of speed, so this says nothing about how they would respond to it.

```bash
python study_two_speeds.py
```

## What the rose auctions rule out

The external benchmark is Table 2 of van den Berg, van Ours and Pradhan,
[Declining prices in the sequential Dutch flower auction of roses](https://research.vu.nl/ws/files/1096150/19990040.pdf)
(1999, research memorandum 1999-40, printed p. 27). The table reports
7,058 **adjacent price comparisons** at Aalsmeer. One auction can contribute
several comparisons. It gives aggregate directions, without the individual
bids or timestamps needed to estimate a latency distribution.

[study_roses.py](study_roses.py) keeps the six reported counts and rounded
percentages with the analysis. A row summing to 101 is divided by 101.
The paper's transaction corresponds to one model sale. I condition on the
observed number of transactions, taking successive count differences to
obtain sequence lengths and treating the final group as seven sales.
That gives 3,777 sequences per repeat. I simulate 24 repeats per scenario
with seed 20261220. The [tests](tests/test_timing.py) compare the batched
calculation to Mesa for each length from two to seven.

**First check.** Between sales 1 and 2, 20% of observed prices stayed
the same. A continuous zero-delay model with independent values produces
ties with probability zero. To measure how much rounding alone could
explain, I round recorded prices to the nearest multiple of a tick.
That leaves every decision and winner unchanged. I choose the tick from
0 to 0.100 in steps of 0.001 to match only the first unchanged share.
Zero means no rounding. This is a measurement assumption. The fitted
increment is in model units and has no established conversion to Dutch cents.

**Later sales.** For each later transition I take half the sum of absolute
differences between the observed and simulated down, same and up shares.
I average those distances with the observed counts as weights. The five
later transitions contribute 3,281 observations. The first transition
contributes none to the score.

| Ten-bidder scenario | Continuous | Fitted rounding | Same tick of 0.035 for all |
| --- | ---: | ---: | ---: |
| All Weber | 34.98 | 22.95 | 22.95 |
| Half myopic | 29.85 | 10.59 | 16.28 |
| All myopic | 55.96 | 35.27 | 47.80 |
| Weber with delays | 33.44 | 21.58 | 21.15 |

Distances are percentage points, lower is closer. The common tick comes
from the ten-bidder Weber baseline. The [full comparison](results/roses.md)
includes eight and twenty bidders and a compensation check. Delayed cases
use speed 0.5 and mean delay 0.2.

**The strongest miss is at the start.** Even after fitting ties, the
half-myopic market predicts a decline in 67.3% of first transitions.
The published share is 34%. For the second transition, the rounded
Weber model predicts increases in 49.2% of cases against 29% observed.
No single scenario here explains the whole sequence. A price decline's
frequency and its average size also answer different questions.

These comparisons reuse sequences across ranks, and the last transition
has only 27 observations. This is a descriptive check across ranks,
with no independent market holdout. The field auction allowed buyers
to take multiple units at one price. The scenarios above make each
winner leave after one. The next section drops that limit.

## Letting the winner take more

Tables 4 and 5 of the same paper (p. 28) say how many units winners took
and how the price moved. I add one number to the model, the chance that a
winner takes one more unit at the same price. Two-unit lots set it: 940 of
1,345 went in one sale, which gives 0.699. The mean change of -3.57% in the
other 405 sets the number of bidders at 25. That is a fitted number, since the
paper does not say how many people were bidding. [The bidding rule](DERIVATIONS.md#when-the-winner-can-take-more-than-one)
follows from those two. Lots of three or more units are not used in the fit.

| Units left | Change from sale 1 to 2, field | Predicted |
| ---: | ---: | ---: |
| 3 | -2.94% | -3.24% |
| 4 | -2.35% | -2.88% |
| 5 | -2.16% | -2.53% |
| 6 | -2.06% | -2.21% |
| 7 | -1.63% | -1.91% |
| 8 | -0.64% | -1.64% |
| 9 | -1.94% | -1.40% |
| 10 | -1.12% | -1.18% |

The mean miss is 0.40 points. Repeating the two-unit change for every
length would miss by 1.71. The model gives a reason for the pattern: with
few units left, the winner is more likely to take them all, so waiting is
riskier and the first price is higher. Weber's rule alone predicts no mean change.

[The full comparison](results/units.md) also shows where this fails.

- **Prices rise too rarely.** Between sales 1 and 2 the price goes up in 30.5%
  of cases in the model and in 46% in Table 2. The next part looks at why.
- **The split of three-unit lots is off.** The model has 48.8% going in one
  sale, against 42.1%. Three-unit lots on their own give a chance of 0.652.
- **Lots sold one unit at a time barely drop.** The first change is -0.73% in
  those 128 lots and the model says -3.55%. In my model the number of units
  taken says nothing about the price. In the field it seems to.
- **The change from sale 2 to 3 fits less well**, with a mean miss of 0.69
  points against 1.01 for repeating the two-unit change.

Buyers here do not know in advance how many units they want, and every unit
is worth the same to them. A buyer who knows they need three would bid
differently.

## Why the price does not rise often enough

I first compared the 46% with the model's 13% to 16%. That was unfair. Those
are the lots where the winner took exactly one unit, and the paper counts all
of them. Table 8 has the number of sales by units left. With the chance of
0.699 it gives 7,019 lots of one to ten units, and the paper has 7,034. Over
that mix the model's share of rises is 30.5%.

Part of the rest is spread. The two-unit change of -3.57% has a t-value of
7.45 over 405 lots. If that is a plain test of the mean, single changes have a
standard deviation of 9.6%. The model has 4.2%, and more bidders would make it
smaller. So I give every sale its own random shift in price, with the standard
deviation of 6.15% that fills the gap in two-unit lots. Bids ignore it and the
average changes stay the same.

![Left: the mean change from sale 1 to 2 against units left. Right: the share of price rises by sale, for the field, the model, and the model with noise](figures/8_units.png)

Prices are rounded to match the ties between sales 1 and 2, as in the
comparison above. Nothing else comes from Table 2.

| | Rises 1→2 | Rises 2→3 | Rises 3→4 | Distance after sale 2 |
| --- | ---: | ---: | ---: | ---: |
| Rose auctions | 46% | 29% | 22% | |
| Model | 20% | 17% | 15% | 18.82 |
| Model with noise | 31% | 30% | 28% | 8.79 |
| Noise around a price that never moves | 40% | 40% | 40% | 14.00 |

The distance halves, and noise alone does not get there. The closest market
[above](#what-the-rose-auctions-rule-out) had 10.59 and needed half the
bidders to be myopic. Here everyone follows the same equilibrium rule.

**The first pair is still wrong**, 31% against 46%. The paper has more
rises than falls there and still a mean change of -2.23%. That only adds up if
the falls average at least 6.6% and are larger than the rises. Noise that is
as likely to go up as down cannot make that shape. The table also cannot say
what the noise is. Small differences between units, reaction times and buyers
coming and going would all look like this.

## Which assumption matters most

The rose tables don't say how many bidders there were, how they value a lot,
how many of them look ahead or how fast they react. I had to assume all of it.
So which of these would be worth measuring first?

[study_sensitivity.py](study_sensitivity.py) varies them together, over 3,584
combinations: 8 to 20 bidders, any share of myopic bidders, five shapes of
values, and a price that falls by up to 0.4 while an average bidder reacts,
with any share of that corrected. SciPy picks the combinations and Mesa's
`run_scenarios` runs each one in the same 20 markets.

![Three panels with the share of the variance each input is involved in, for the mean price, the price trend and the surplus lost](figures/9_sensitivity.png)

**It depends on the question.** The [full table](results/sensitivity.md) has
the intervals.

- **The price level** depends mostly on what the values look like (0.60).
  Whether bidders look ahead hardly matters (0.03).
- **Who gets the lots** depends on how far the price falls during a reaction
  (0.81). The share of myopic bidders does nothing here (0.00).
- **The price trend** depends most on the share of myopic bidders, but knowing
  that share exactly would remove only about a third of the variance (0.36).
  The shape of the values (0.30) and the number of bidders (0.27) matter too.

The last one limits what I can say about the roses. A falling price fits
bidders who don't look ahead, but it can't show that they don't, as long as
the number of bidders and their values are unknown.

I started with six inputs. Clock speed and delay turned out to be one: only
their product matters, the distance the price falls during a reaction. With
the same product, the winners and prices are the same at every speed.
[The test](tests/test_sensitivity.py) checks that, and compares the mean price
and trend with [their exact values](theory.py).

The answers hold for these ranges. A narrower range for the values would make
them matter less. The intervals cover the choice of combinations and leave out
the choice of markets. In 20 other markets the share of myopic bidders has
0.56 for the trend instead of 0.43. The order stays the same there, except for
one close pair in the surplus lost.

## How far the timing evidence goes

[Katok and Kwasnica (2008), section 3.4](https://personal.utdallas.edu/~ekatok/dutch_post2.pdf)
explicitly considered slow reactions. They found little support for
reaction errors alone explaining their laboratory results, including
a revenue gap with a ten-second clock. The
[Aalsmeer houseplant study](https://cs.brown.edu/courses/csci2955/reading/laatdruk.pdf)
uses a short observation window for losing presses. That window does
not establish a population mean delay for rose buyers. The simulation
shows what a known delay can do under stated rules. The rose table
cannot identify which bidders anticipated a delay.
