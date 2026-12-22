# Sequential Dutch auctions: full research notes

The short version, the demo and how to reproduce everything are in [README.md](README.md).
These notes cover rounds one and two. The original plans are in
[45b8777](https://github.com/HarshDubey23/GSoC-learning-space/commit/45b8777) and
[f930aa1](https://github.com/HarshDubey23/GSoC-learning-space/commit/f930aa1).
A later check corrected the price-floor accounting in D3. The new
[timing and field studies](FINDINGS.md) are exploratory.
[Worked derivations](DERIVATIONS.md) give the mathematical checks.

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

Katok and Kwasnica (2008, section 3.4) consider slow reactions explicitly.
Their laboratory results suggest that reaction errors alone are insufficient.
They study the cost of time as an explanation for clock speed effects. Hafalir, Kesten, Sherstyuk and Tao (working paper) model time costs in a single
hybrid Dutch-English auction. van den Berg and van der Klaauw (2007) use the losing bids
that reach the Aalsmeer flower clock within a second of the winning one, and take 0.2 s
as a conservative reaction time. Mezzetti (2011) explains falling prices by aversion to
price risk. In none of them did I find reaction delays as a cause of revenue loss,
efficiency loss and falling prices in sequential sales. For Guerci, Kirman and Moulet
(2014) I could read only the abstract (the open copy sits behind a bot check), so I
cannot rule out that it covers parts of E2 or E4. Imitation itself is standard
(Schlag 1998).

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

Second-round additions (all off by default, so the first-round runs are unchanged):

- **Reaction delays.** Bidder `i` has a fixed delay `d_i`. It decides when the clock
  reaches its stop price `b`, but its press reaches the clock `d_i` later, when the clock
  shows `b - s * d_i` (`s` is the clock speed). The first press to arrive buys the lot at
  the displayed price floored at zero. Bidders in E1 do not correct for their delay.
- **Other value distributions** (`valuations.py`). For `F(v) = v^a` both rules have
  closed forms; for any other `F` (here Beta(2, 2)) the equilibrium is solved on a grid
  from Weber's recursion `h_l(x) = E[h_(l+1)(Y) | Y < x]`, where `Y` is the highest of the
  `n - l` rival values left (Krishna 2010, ch. 15), and the myopic bid is `E[Y | Y < x]`.
- **A tape for rewinding** (`record=True`): a copy of the market just before each lot
  opens. `model.rewind(lot, change)` resumes a copy from there after `change` has been
  applied to it, so a counterfactual changes one thing and keeps the same values and
  delays.

**Mesa features used.** The clock price is a `ContinuousState` with a falling rate. Each
decision is a `Threshold` crossing on it: the limit (an `Observable`) is the highest stop
price the clock has not reached yet, and when the clock reaches it the model moves the
limit down to the next one, which makes Mesa schedule the next crossing. Each press is
one event scheduled `d_i` later (`schedule_event(after=d_i)`). So a sale happens at its
exact time and does not wait for a time step. The next lot is a scheduled event too, and
the interactive app uses `SolaraViz`.

Because bidders fix their stop price when a lot opens, this Dutch auction is a sealed
first-price auction in disguise, a textbook equivalence; with delays it is a sealed
auction with bids `b - s * d`. The tests use that: the clock must give exactly the ledger
that a plain "highest effective bid wins" calculation gives, at exactly the time
`(1 - b) / s + d` after the lot opened.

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
0.136 (-23%). Round one did not say why; E2 in the second round does: 91% of it is from
winning later lots, where the equilibrium rule bids a larger share of value.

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
decides at stop price `b` pays `max(0, b - s * delay)`, where `s` is the clock speed. Speeds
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
  the original plan split the raw arrival score into bid and delay parts.
  **Correction after the study.** The paid price also includes a zero floor.
  The updated tables report its contribution separately. See [the identity](DERIVATIONS.md).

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

### Results (second round)

Every number below is copied from a table in `results/` (`e1_*.md` to `e4_*.md`);
figures 4 to 7 are in `figures/`.

#### E1: reaction delays (D1 holds, D2 holds, D3 answered)

All equilibrium bidders, 10,000 runs per speed, mean delay `d = 0.2`:

| speed s | revenue loss | loss / (k s d) | efficiency loss | runs where other bidders win | slope x (n+1) |
|---|---|---|---|---|---|
| 0.01 | 0.0100 | 1.000 | 2.8e-06 | 0.008 | -0.003 [-0.010, 0.003] |
| 0.1 | 0.0987 | 0.987 | 2.8e-04 | 0.079 | -0.006 [-0.012, 0.001] |
| 0.5 | 0.4679 | 0.936 | 7.2e-03 | 0.357 | -0.059 [-0.065, -0.052] |
| 2 | 1.5072 | 0.754 | 1.0e-01 | 0.870 | -0.445 [-0.452, -0.438] |

- **D1 holds.** At slow clocks the seller loses `k s d` (ratio 1.000 at `s = 0.01`): each
  winner pays its stop price minus what the clock fell while it reacted. At fast clocks
  the loss is smaller than that, because the first press tends to come from a fast bidder:
  the mean delay of the winner of lot 1 is 0.198 at `s = 0.01` and 0.061 at `s = 2`.
- **D2 holds.** Doubling the speed from 0.01 to 0.02 doubles the revenue loss
  (2.00 [2.00, 2.00]) and multiplies the efficiency loss by 4.06 [3.13, 5.36], inside the predicted 3
  to 5. The interval is wide and its top end passes 5, because only 0.8% of runs lose any
  efficiency at `s = 0.01`. The square law holds far beyond the smallest speeds: the
  efficiency loss grows 3.9 to 4.1 times for each doubling up to `s = 0.2`, and 6.4 times
  from 0.2 to 0.5, where the square law says 6.25 (figure 4). At `s = 0.05` delays cost
  the seller 2.2% of revenue (0.0497 of 2.273) and cost efficiency 0.007%. To first order,
  a reaction delay moves money from the seller to the bidders and wastes almost nothing.
- **D3: delays alone make prices fall.** With every bidder playing equilibrium, the
  slope is 0 at slow clocks and -0.445 (in units where all myopic is -1) at `s = 2`. The
  corrected split includes the zero floor. Delay part: fast bidders win the early lots and leave, so later
  lots are bought by slower bidders, who lose more to the falling clock (at `s = 0.5` the
  winner's mean delay rises from 0.118 on lot 1 to 0.212 on lot 5; delay part -0.122).
  Bid part, the other way (+0.063): the slower high-value bidders who were passed over
  win later lots, where equilibrium bid factors are higher. The delay part wins. This is a
  second route to declining prices. Everyone retains the zero-delay Weber rule,
  which need not be optimal with latency. At speed 2 the bid and delay terms
  alone add up to about -0.523. The zero floor adds 0.077 before rounding the total.
- With 5 myopic bidders the two routes add up: the slope goes from -0.727 at slow clocks
  to -1.002 at `s = 2` (`e1_delays_half_myopic.md`).

Scale check, a rough guess and not a measurement: van den Berg and van der Klaauw (2007)
report 3 to 4 seconds per transaction at Aalsmeer and use 0.2 s as reaction time. If a
clock covers about half its range in about two seconds, `s d` is about 0.05, between the
`s = 0.2` and `s = 0.5` rows. The 0.2 second cutoff for observing losing
presses does not estimate the average delay. E1 is a scenario, and
[anticipating the delay](FINDINGS.md) changes its conclusions.

#### E2: what moves the price (M1 holds up to lot 4, M2 holds, M3 holds)

- **M1.** The share of lots won by myopic bidders falls: with 5 myopic bidders it is
  0.974, 0.772, 0.413, 0.224, 0.235 on lots 1 to 5. It stops falling after lot 4,
  because on the last lot both rules bid the same; the prediction "falls from lot to lot"
  is true only up to lot 4. The shift-share split (`e2_composition.md`) shows the
  decline changes nature with the mix. With 1 myopic bidder, 66% of it is *who wins*
  (-0.149 of -0.226): the myopic bidder takes lot 1 in 49.9% of runs and pays 0.672, an
  equilibrium winner of lot 1 pays 0.454. With 9 myopic bidders, 93% is *how much* each
  type pays (-0.891 of -0.960).
- **M2 holds exactly.** In all 6,000 markets no equilibrium bidder won a lot it would not
  have won, and none won earlier. This is a theorem, not luck: an equilibrium bidder with
  the `r`-th highest value wins lot `r` when everybody plays equilibrium. To win an
  earlier lot `j < r` in a mixed market, it would have to outbid the `r - 1` bidders with
  higher values, but each of them bids more on lot `j` (an equilibrium rival because the
  rule rises with value, a myopic one because a myopic bid is never below the equilibrium
  bid), so all of them must already have won, and only `j - 1` lots were sold before `j`.
  The same argument rules out winning when it would not have won (`r > k`). It needs
  bids that follow values, so it holds without delays, as in E2; with delays a fast bidder
  can jump ahead. With 5 myopic bidders an equilibrium bidder loses
  0.0312 [0.0300, 0.0324] of surplus (the 23% drop of round one): 0.0285 (91%) because it
  wins a *later* lot, only 0.0027 because it wins none. Its own bid on a lot does not
  depend on anyone, but the equilibrium bid factor `(n - k) / (n - l + 1)` rises with
  the lot number, so being pushed back costs it. The seller's extra 0.619 is paid 0.528
  (85%) by myopic bidders and 0.091 (15%) by equilibrium bidders.
- **M3 holds.** The checks pass in all 6,000 markets: switching at lot 5 reproduces the
  run, switching at lot 1 reproduces all equilibrium. With 1 myopic bidder 95.6% of the
  extra revenue is made on lot 1 (predicted at least 70%); with 5, 53.9%; with 9, 41.6%.
  Once the myopic bidders switch, prices fall back to the equilibrium level almost at
  once (5 myopic, switch at lot 2: 0.751, then 0.477, 0.465, 0.459, 0.455). The extra is
  made by overbidding while it happens; the market it leaves behind carries little of it
  forward.

**So, the mechanism in one paragraph.** A myopic bidder bids more on early lots, wins
them and leaves. That alone tilts prices (who wins), and it pushes equilibrium bidders to
later lots, where their own rule makes them pay a larger share of their value. The seller
gains from both. Myopic bidders pay most of it; equilibrium bidders pay by waiting, not by
losing lots.

#### E3: other value distributions (R1, R2, R3 hold)

- **R1.** All equilibrium: every slope interval contains 0. For the power family every
  lot's mean price matches the exact value, max |z| 0.65 (as in H1, the two rules scale
  the same order statistics, so these are 5 independent checks per distribution).
- **R2.** All myopic, prices fall under every distribution, by very different amounts:
  slope x (n+1) from -1.250 (`v^0.5`) to -0.374 (`v^4`). Yet the *share* of that decline
  reached with a given number of myopic bidders is almost the same: half myopic gives
  0.703 to 0.750 (predicted 0.6 to 0.85), one myopic bidder 0.208 to 0.244, and the curve
  is concave in all five (figure 6). I do not have a derivation of why.
- **R3.** Equilibrium bidders earn more in every mix and distribution; the smallest gap is
  0.0201 [0.0190, 0.0213] (`v^4`, 7 myopic).

Values for the five distributions are transforms of the same uniform draws, so the
comparison is paired across distributions too.

#### E4: imitation (A1, A2, A3 hold)

- **A1.** The observed mean daily change in the number of myopic bidders matches the
  drift predicted from the round-one H3 table at every `m` (|z| at most 1.06), from 13,302
  days at `m = 9` to 5,435 at `m = 7`. Two separate experiments agree through an exact
  identity.
- **A2.** From 5 myopic bidders, the mean falls to 2.02 by day 20 and 0.29 by day 59, when
  88.7% of populations have none left. The decline goes with them: slope x (n+1) from
  -0.726 on day 0 to -0.045 on day 59 (figure 7).
- **A3.** From one equilibrium bidder among nine myopic ones, equilibrium bidding takes
  over in 64.2% [61.2%, 67.1%] of populations, against 10% for a rule with no payoff
  advantage (median 47 days). This is not a risky prediction: the drift is negative at
  every `m`, so optional stopping already guarantees at least 10%. The informative part
  is the other 35.8%: a lone equilibrium bidder often copies a myopic bidder who happened
  to earn more that day, and the worse rule takes over.

#### What the rewind tool adds

The tape is the same idea as my snapshot-replay prototype for Mesa, cut down to what this
model needs: a copy of the market before each lot, and resume from any copy. Restoring a
model from a snapshot is not part of Mesa, so the tape uses `copy.deepcopy`, which works on
Mesa main today (pickle would need mesa#4907). Tests check that resuming without a change
replays every sale exactly, and that a change at lot `L` leaves lots before `L` alone. M3 is
run with it, and the app has a panel that rewinds the market on screen to any lot, applies
one change (myopic bidders switch to equilibrium, a slower clock, or no delays) and draws
both price paths.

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
  taken in the middle of a lot finishes exactly like the original run. Until 23 December
  that was not true while a press was on its way, see the point about partials below.
- **The order of assignment matters.** The threshold's limit (`best_bid`) has to be set
  before the price: setting the price arms the threshold, which reads the limit, and the
  other order raises `AttributeError: 'Clock' object has no attribute '_best_bid'`. This
  is discussed in mesa#4336.
- **SolaraViz steps one time unit at a time.** The app shows the continuous clock in
  steps, so the speed slider reads as "price per step".
- **One `Threshold` can watch a queue of decisions.** Moving its `Observable` limit makes
  Mesa schedule the next crossing, so the clock walks down the stop prices one by one.
  One catch: Mesa skips a crossing at zero distance (the state already sits at the
  limit), so equal stop prices have to be handled inside the callback, which is why
  `decide` takes all bidders at the reached price at once.
- **Mesa holds event callbacks weakly.** `schedule_event(functools.partial(...))` is
  refused ("function must be alive at Event creation"), and if the last reference goes
  away before the event runs, the event does nothing and only warns.
- **A deep copy can lose a partial.** The clock used to schedule a partial of its own
  method and keep a reference to it. A copy made between a press and its arrival could
  still lose that press, so another bidder won. `copy.deepcopy` makes two copies of such
  a partial, one for the event and one for the clock, and the event's copy is collected.
  A press is now a method of the bidder, which has no such problem. The studies only copy
  a market when a lot opens, when no press is on its way, so their results are the same.
  The replay panel in the app copies the live market at any moment, so it was affected:
  with a mean delay of 0.5, 120 of 3,876 copies (60 auctions, copied after every time
  unit) ended with other sales than the market itself. Now none do.
- **A slow clock costs empty steps.** Mesa's default step event still fires every time
  unit, so a lot at speed 1e-7 means ten million empty steps. I found this through a test
  that never finished.
- **A deep copy taken inside an event resumes exactly.** The tape copies the model while
  `open_lot` is running; every rewind without a change replays all sales exactly
  (tested on every lot, with and without delays).

## Limitations

- Values are independent. Closed forms exist for the power family only; for Beta(2, 2)
  the rules come from a grid (error at most 1.2e-5 where it can be checked).
- An equilibrium bidder keeps Weber's rule even in a mixed market or with delays, where it
  is no longer a best response. The adaptation in E4 copies whole rules from other
  bidders; nobody learns bid levels. Individual learning is what Guerci, Kirman and
  Moulet (2014) study.
- E1 assumes fixed delays and no anticipation. Speeds 1 and 2 are stress tests.
  There is no estimate here of the clock speeds or delay distribution in rose auctions.
- Other explanations of the anomaly are not modelled: risk aversion (McAfee and Vincent
  1993), the buyer's option to take more units at the same price (van den Berg, van Ours
  and Pradhan 2001), budgets, or demand for more than one lot.
- A bidder fixes its stop price when a lot opens. Without delays the clock is a sealed
  first-price auction and its speed changes only the timing (tested); with delays it is a
  sealed auction with bids `b - s d` (tested).
- The first two rounds are simulations. The follow-up [field comparison](FINDINGS.md)
  fits a reporting increment to the first tie rate and checks later price directions.
  No individual bidding parameters are estimated.

## How to run

```bash
pip install -r requirements.txt
pytest                    # about 1.5 minutes
python experiments.py     # round one, about 1.5 minutes; results/*.csv.gz (not in git)
python analysis.py        # round one, about 1.5 minutes; tables and figures 1-3
python study_delays.py         # E1, tables e1_*.md and figure 4
python study_mechanism.py      # E2, tables e2_*.md and figure 5
python study_distributions.py  # E3, tables e3_*.md and figure 6
python adaptation.py           # E4, tables e4_*.md and figure 7
solara run app.py         # the interactive clock and the rewind panel
```

The four studies took 4 to 8 minutes each when run at the same time on one laptop.

## References

- Ashenfelter, O. (1989). How auctions work for wine and art. *Journal of Economic
  Perspectives* 3(3), 23-36.
- Hafalir, I., Kesten, O., Sherstyuk, K. and Tao, C. When speed is of essence:
  perishable goods auctions. Working paper.
- Katok, E. and Kwasnica, A. M. (2008). Time is money: the effect of clock speed on
  seller's revenue in Dutch auctions. *Experimental Economics* 11(4), 344-357.
- Krishna, V. (2010). *Auction Theory*, 2nd edition, chapter 15. Academic Press.
- Mezzetti, C. (2011). Sequential auctions with informational externalities and aversion
  to price risk: decreasing and increasing price sequences. *Economic Journal* 121(555),
  990-1016.
- Schlag, K. H. (1998). Why imitate, and if so, how? A boundedly rational approach to
  multi-armed bandits. *Journal of Economic Theory* 78(1), 130-156.
- Guerci, E., Kirman, A. and Moulet, S. (2014). Learning to bid in sequential Dutch
  auctions. *Journal of Economic Dynamics and Control* 48, 374-393.
- McAfee, R. P. and Vincent, D. (1993). The declining price anomaly. *Journal of Economic
  Theory* 60(1), 191-212.
- van den Berg, G. J. and van der Klaauw, B. (2007). If winning isn't everything, why do
  they keep score? A structural empirical analysis of Dutch flower auctions. Tinbergen
  Institute Discussion Paper 2007-041/3.
- van den Berg, G. J., van Ours, J. C. and Pradhan, M. P. (2001). The declining price
  anomaly in Dutch rose auctions. *American Economic Review* 91(4), 1055-1062.
- Weber, R. J. (1983). Multiple-object auctions. In Engelbrecht-Wiggans, R., Shubik, M.
  and Stark, R. M. (eds.), *Auctions, Bidding, and Contracting: Uses and Theory*,
  165-191. New York University Press.
