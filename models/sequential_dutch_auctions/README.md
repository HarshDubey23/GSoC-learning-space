# Sequential Dutch auctions: who pays when prices fall?

## The question

When identical lots are sold one after another, later lots often sell for less. This is
the *declining price anomaly*, seen in wine auctions (Ashenfelter 1989) and in the Dutch
flower auctions (van den Berg, van Ours and Pradhan 2001). It is called an anomaly because
standard theory says it should not happen: if every bidder plays the equilibrium of the
sequential game, the expected price is the same for every lot (Weber 1983).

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

*Filled in from `results/*.md` after the runs.*

## How to run

```bash
pip install -r requirements.txt
pytest                    # exact mechanics, and theory checked two ways
python experiments.py     # about 2 minutes; writes results/*.csv.gz
python analysis.py        # tables in results/, figures in figures/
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
- Weber, R. J. (1983). Multiple-object auctions. In Engelbrecht-Wiggans, Shubik and Stark
  (eds.), *Auctions, Bidding, and Contracting*, 165-191. New York University Press.
