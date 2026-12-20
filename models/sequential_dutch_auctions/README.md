# Sequential Dutch auctions: who pays when prices fall?

## The question

When identical lots are sold one after another, later lots often sell for less. This is
the *declining price anomaly*, seen in wine auctions (Ashenfelter 1989) and in the Dutch
flower auctions (van den Berg, van Ours and Pradhan 2001). It is called an anomaly because
standard theory says it should not happen: if every bidder plays the equilibrium of the
sequential game, the expected price is the same for every lot (Weber 1983). Several
explanations have been proposed, for example risk aversion (McAfee and Vincent 1993).

One simple way theory can fail is that some bidders do not think ahead. A **myopic**
bidder treats each lot as if it were the only one, and forgets that losing now still
leaves a chance at a later lot. So it bids more on the early lots than an equilibrium
bidder would.

**Question.** As the share of myopic bidders in a market grows, how fast do prices fall
from the first lot to the last, and who pays for it: the myopic bidders, the equilibrium
bidders, or the seller?

**What is not new here.** The anomaly is old, and agent-based models of it exist:
Guerci, Kirman and Moulet (2014) study buyers who *learn* how to bid in sequential Dutch
auctions. I did not find the question above answered for a mix of equilibrium and myopic
bidders. This model answers it by simulation, and it checks itself against exact
results at both ends of the mix (all equilibrium, all myopic), where theory gives closed
forms.

## The model

- `n` bidders, `k < n` identical lots. Each bidder wants one lot and has a private value
  drawn from U[0, 1].
- Lots are sold one at a time by a **Dutch clock**: the price starts at 1.0 and falls at a
  constant speed. The first bidder to stop the clock buys the lot at that price and
  leaves. The next lot opens after a short gap.
- When a lot opens, each bidder still in the market picks the price at which it will stop
  the clock (`strategies.py`). With `m` bidders left and value `v`:

| rule | stop price | idea |
|---|---|---|
| equilibrium | (n - k) / m · v | Weber's equilibrium for uniform values: shade more while lots remain |
| myopic | (m - 1) / m · v | the one-shot first-price bid, as if this lot were the last |
| truthful | v | no shading; a reference point |

On the last lot `m = n - k + 1`, so equilibrium and myopic bid the same.

**Mesa features used.** The clock price is a `ContinuousState` with a falling rate, and
the sale is a `Threshold` on it whose limit is the highest bid (an `Observable`). Mesa
works out when the price will reach the highest bid and schedules the sale as one event
at that exact time, so nothing ticks while the clock runs. The next lot is a scheduled
event too (`schedule_event(after=gap)`). The interactive app uses `SolaraViz`.

Because bidders fix their stop price when a lot opens, this Dutch auction is a sealed
first-price auction in disguise, a textbook equivalence. The tests use that: the clock
must give exactly the ledger that a plain "highest bid wins" calculation gives, at
exactly the time `(1 - price) / speed` after the lot opened.

## Exact results at the two ends

If every bidder uses the same rule, the rule bids a fixed fraction `c(l)` of the value on
lot `l`, so lot `l` goes to the bidder with the `l`-th highest value `V(l)`, and the price
is `c(l) · V(l)`. For uniform values `V(l) ~ Beta(n - l + 1, l)`, which gives the whole
price distribution of every lot (`theory.py`). The expected prices are:

| rule | expected price of lot l | change per lot |
|---|---|---|
| equilibrium | (n - k) / (n + 1) | 0 (flat, Weber's result) |
| myopic | (n - l) / (n + 1) | -1 / (n + 1) |
| truthful | (n - l + 1) / (n + 1) | -1 / (n + 1) |

So a market of only myopic bidders shows the anomaly, with prices falling by `1 / (n + 1)`
per lot. Between the two ends there is no closed form, because a myopic bidder with a
lower value can win a lot ahead of an equilibrium bidder with a higher one.

## Analysis plan

This plan was committed before any experiment was run.

**Configurations.** Main grid: `n = 10`, `k = 5`, with 0, 1, ..., 10 myopic bidders and
the rest equilibrium. Baseline: all truthful. Robustness: `n = 6, k = 3` and
`n = 20, k = 10`, each with none, half and all myopic.

**Replications.** 2,000 per configuration, seeds 0..1999. Values are drawn before rules
are assigned, so every configuration with the same seed faces the same values (common
random numbers).

**Measures, one value per replication.**
- *slope*: least-squares slope of price on lot number. Reported as `slope · (n + 1)`, so
  that all-equilibrium is 0 and all-myopic is -1.
- *revenue*: total paid for the `k` lots.
- *efficiency*: value of the winners divided by the value of the `k` highest bidders.
- *surplus per bidder*: value minus price for winners, 0 for losers, averaged over the
  bidders following a rule.

Intervals are 95% t-intervals over replications.

**Hypotheses.**
- **H1 (validation).** In homogeneous markets the simulated mean price of every lot
  matches the exact mean (|z| < 4), its distribution passes a Kolmogorov-Smirnov test
  against the exact one (p above 0.05 / 15, Bonferroni over 15 tests), and the slope
  matches the exact slope.
- **H2.** The decline grows steadily with the number of myopic bidders: `slope · (n + 1)`
  goes from 0 to -1 monotonically.
- **H3.** In every mixed market a myopic bidder earns less on average than an equilibrium
  bidder (the interval for the difference excludes 0).
- **H4.** Seller revenue rises with the number of myopic bidders. Efficiency is 1 in
  homogeneous markets and below 1 in mixed ones.

## Results

All numbers below are copied from the tables in `results/`, which `analysis.py` writes.
Brackets are 95% confidence intervals over 2,000 runs.

### H1: the model matches the exact theory (holds)

![Price of each lot in homogeneous markets](figures/1_validation.png)

- In all 15 lot-by-rule cells the simulated mean is within |z| <= 0.60 of the exact
  mean, the variance is within 5% of the exact variance, and the KS p-values are at least
  0.021 (the Bonferroni threshold is 0.0033). See `results/validation.md`.
- The slopes match: all-equilibrium 0.0000 [-0.0012, 0.0012] (exact 0), all-myopic
  -0.0908 [-0.0921, -0.0895] (exact -0.0909). The same holds for n = 6 and n = 20
  (`results/slopes.md`).
- Note: with common random numbers the three rules see the same values, so their prices
  are scaled copies of one another and their z and KS numbers are identical. The table
  holds 5 independent distribution checks, not 15.

The tests also check the economics of the equilibrium rule itself, without the model
(`tests/test_equilibrium.py`): when everyone else follows it, a bidder who scales its own
bids up or down, on all lots or on any single lot, never gains. Every deviation loses,
for example -0.0085 per bidder for bidding 20% less (z = -51). The same check run with
myopic rivals finds a profitable deviation (z = +72), so the test can tell a wrong rule
apart.

### H2: a few myopic bidders make most of the decline (holds, and not linearly)

![Decline, surplus and revenue against the number of myopic bidders](figures/3_mixtures.png)

The decline grows monotonically with the number of myopic bidders, as predicted, but it
is strongly concave (`results/mixtures_n10_k5.md`, slope scaled so that all-myopic is -1):

| myopic bidders (of 10) | 0 | 1 | 3 | 5 | 10 |
|---|---|---|---|---|---|
| decline, share of the all-myopic decline | 0.000 | 0.226 | 0.531 | 0.727 | 0.999 |

One myopic bidder in ten gives almost a quarter of the full decline; three give more
than half. The shape of the price path changes too (`results/price_paths_n10_k5.md`):
with one myopic bidder, lot 1 sells at 0.563 and lots 2-5 at 0.473 to 0.462, so the
decline is a jump on the first lot, not a steady slide.

![Mean price path for different mixes](figures/2_price_paths.png)

In larger markets the curve bends more. With half the bidders myopic, the decline is
0.628 of the full one for n = 6, 0.727 for n = 10 and 0.801 for n = 20.

### H3: myopic bidders earn less in every mix (holds)

Per bidder, a myopic bidder keeps 0.0419 to 0.0455 on average, an equilibrium bidder
0.0964 to 0.1364. The difference is positive in every mix, from 0.0861
[0.0835, 0.0886] with one myopic bidder to 0.0517 [0.0463, 0.0571] with nine. It also
holds for n = 6 and n = 20.

### H4: the seller gains, efficiency barely moves (holds)

Revenue rises from 2.273 (no myopic bidders) to 3.182 (all myopic), +40%. Efficiency is
1 at both ends, and its mean is never below 0.9976 in between: a loss of at most 0.24%.

### So who pays?

Take the market with 5 myopic bidders out of 10 and compare it with all-equilibrium,
with the same values:

- the seller earns 0.619 more (2.892 instead of 2.273);
- bidders together keep 0.625 less (0.739 instead of 1.364);
- the gap, 0.006, is the efficiency loss.

So the falling prices are a transfer from bidders to the seller, not a loss of value.
The myopic bidders pay most of it: each keeps 0.043 instead of 0.136. But equilibrium
bidders pay too, even though their own rule never changes: each keeps 0.105 instead of
0.136 (-23%). I have not yet separated why (fewer lots won, or lots won later, when the
equilibrium rule bids a larger share of value).

## Second round

The first round left three questions open: does real time matter at all, what exactly
moves the price, and is any of it special to uniform values? It also left one design
question: would the myopic bidders stay myopic if they could see what others earn?

### Plan (committed before any second-round run)

Same base design as before: `n = 10`, `k = 5`, uniform values, common random numbers,
95% t-intervals over replications. With no delays and uniform values the extended model
reproduces the first-round files byte for byte (same checksums).

**E1. Reaction delays.** Each bidder has a fixed reaction delay drawn uniform on
[0, 0.4] time units, mean `d = 0.2` (van den Berg and van der Klaauw (2007) use 0.2 s for
bidders at Aalsmeer). Bidders do not adjust their stop prices for it: a bidder who
decides at stop price `b` pays `b - s * delay`, where `s` is the clock speed. Speeds
`s` in {0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2}. Every run is compared with the same seed
without delays. All equilibrium: 10,000 replications per speed (efficiency losses are
rare events). Half myopic: 2,000.

- **D1.** Revenue loss is first order in `s`: `loss / (k s d)` is within 0.05 of 1 at
  `s = 0.01`, and below 1 at fast clocks, where the first press tends to come from a
  bidder with a short delay.
- **D2.** Efficiency loss is second order. From `s = 0.01` to `0.02` the efficiency loss
  grows by a factor between 3 and 5 (about `s^2`), while revenue loss grows by a factor
  between 1.8 and 2.2 (about `s`). Reason: a lot goes to a lower value only when a gap
  between two bids is smaller than `s` times a delay difference (probability about
  proportional to `s`), and the value then lost is that gap (also about `s`). Swapping the
  order among the top `k` bidders loses nothing.
- **D3 (open, no direction predicted).** Do delays alone tilt prices across lots? Per lot,
  price = winner's bid - `s` * winner's delay, so the slope splits exactly into a bid part
  and a delay part. Both are reported.

**E2. What moves the price in mixed markets.** 1, 5 or 9 myopic bidders, 2,000
replications, each compared with all equilibrium on the same values.

- **M1 (composition).** The chance that a lot goes to a myopic bidder falls from lot to
  lot. A shift-share split separates the decline into *who wins* each lot and *how much*
  each type pays.
- **M2 (crowding out).** An equilibrium bidder's bid on a lot does not depend on anyone
  else, so it can lose surplus only by winning a later lot (higher bid factor) or no lot.
  Prediction: these two terms are the whole loss; "wins a lot it would not have won" is
  exactly 0. The seller's extra revenue is split the same way: extra paid by myopic
  bidders, extra paid by equilibrium bidders.
- **M3 (intervention, by rewind).** Rewind each run to lot `L` and let the myopic bidders
  use the equilibrium rule from `L` on, `L = 1..5`. Checks: `L = 5` gives the same run
  (both rules bid the same on the last lot), `L = 1` gives all equilibrium. Prediction:
  with one myopic bidder at least 70% of the extra revenue is made on lot 1 (extra at
  `L = 2` divided by extra without any switch), and with five myopic bidders the share is
  lower.

**E3. Other value distributions.** `F(v) = v^a` for `a` in {0.5, 1, 2, 4} (closed-form
rules) and Beta(2, 2) (rules solved numerically from Weber's recursion). 0, 1, 3, 5, 7
or 10 myopic bidders, 2,000 replications.

- **R1.** All equilibrium: slope 0 for every distribution (the interval contains 0). For
  the power family every lot's mean price matches the exact one (|z| < 4).
- **R2.** All myopic: prices fall for every distribution. The decline is concave in the
  number of myopic bidders: `slope(5 myopic) / slope(10 myopic)` lies between 0.6 and 0.85
  for every distribution (uniform: 0.727).
- **R3.** In every mixed market, for every distribution, equilibrium bidders earn more than
  myopic bidders.

**E4. Adaptation by imitation.** Each day fresh values are drawn and the five lots are
sold. Then every bidder looks at one other bidder picked at random and copies its rule
with probability `max(0, surplus_other - surplus_own)` (proportional imitation,
Schlag 1998; surplus lies in [0, 1)). Given one day's surpluses, the expected change in
the number of myopic bidders `m` is exactly `m (n - m) / (n - 1)` times (mean myopic
surplus - mean equilibrium surplus), so the drift at every `m` follows from the H3 table.

- **A1.** The simulated mean drift at each `m` agrees with the drift predicted from the
  first-round H3 table (|z| < 3).
- **A2.** Starting from 5 myopic bidders (1,000 runs, 60 days), the myopic share falls
  towards 0 and the price decline disappears with it.
- **A3.** Starting from 9 myopic bidders and 1 equilibrium bidder (1,000 runs, until one
  rule has taken over), equilibrium bidding takes over in more than 10% of runs (10% is
  what a rule with no payoff advantage would get).

**E5. Counterfactual explorer (a tool, not a hypothesis).** The app keeps a tape: a copy of
the market just before each lot opens. A panel rewinds to any lot, applies one change
(myopic bidders switch to equilibrium, or a new clock speed) and draws both price paths.

## What building it taught me about Mesa

- **A Dutch clock fits Mesa's continuous time well.** A `ContinuousState` for the price
  and a `Threshold` for the stop give one sale event at the exact time, without waiting
  for a time step. Over all 198,000 simulated sales the sale time matches
  `(1 - price) / speed` to within 5e-14, and the clock reads the winning bid to within
  1e-15.
- **Pickling needs mesa#4907.** The clock speed is a model parameter, so the price needs a
  callable rate, and on Mesa main a `ContinuousState` with a callable rate cannot be
  pickled. I first hit this in an earlier auction model and opened mesa#4907 for it.
  `test_a_pickle_taken_mid_lot_finishes_like_the_original` is marked as an expected
  failure; on the #4907 branch it passes. `copy.deepcopy` works today, and a deep copy
  taken in the middle of a lot finishes exactly like the original run.
- **The order of assignment matters.** The threshold's limit (`best_bid`) has to be set
  before the price: setting the price arms the threshold, which reads the limit, and the
  other order raises `AttributeError: 'Clock' object has no attribute '_best_bid'`. This
  is discussed in mesa#4336.
- **SolaraViz steps one time unit at a time.** The app shows the continuous clock in
  steps, so the speed slider reads as "price per step".

## Limitations

- Values are independent and uniform on [0, 1]. The closed forms depend on that.
- Bidders do not learn. An equilibrium bidder keeps Weber's rule even in a mixed market,
  where it is no longer a best response. The results describe these fixed rules, not
  what bidders would end up doing. Learning bidders are what Guerci, Kirman and Moulet
  (2014) study.
- Other explanations of the anomaly are not modelled: risk aversion (McAfee and Vincent
  1993), the buyer's option to take more units at the same price (van den Berg, van Ours
  and Pradhan 2001), budgets, or demand for more than one lot.
- A bidder fixes its stop price when a lot opens, so the clock is equivalent to a sealed
  first-price auction and its speed changes the timing but not the outcome (this is
  tested). Real clocks have reaction times, which this model leaves out.
- The model is not fitted to data.

## How to run

```bash
pip install -r requirements.txt
pytest                    # mechanics, theory and the equilibrium check, about 20 s
python experiments.py     # about 1.5 minutes; writes results/*.csv.gz (not in git)
python analysis.py        # about 1.5 minutes; tables in results/, figures in figures/
solara run app.py         # the interactive clock
```

## References

- Ashenfelter, O. (1989). How auctions work for wine and art. *Journal of Economic
  Perspectives* 3(3), 23-36.
- Guerci, E., Kirman, A. and Moulet, S. (2014). Learning to bid in sequential Dutch
  auctions. *Journal of Economic Dynamics and Control* 48, 374-393.
- McAfee, R. P. and Vincent, D. (1993). The declining price anomaly. *Journal of Economic
  Theory* 60(1), 191-212.
- van den Berg, G. J., van Ours, J. C. and Pradhan, M. P. (2001). The declining price
  anomaly in Dutch rose auctions. *American Economic Review* 91(4), 1055-1062.
- Weber, R. J. (1983). Multiple-object auctions. In Engelbrecht-Wiggans, R., Shubik, M.
  and Stark, R. M. (eds.), *Auctions, Bidding, and Contracting: Uses and Theory*,
  165-191. New York University Press.
