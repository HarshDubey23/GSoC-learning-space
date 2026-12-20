# Sequential Dutch auctions: who pays when prices fall?

Identical lots sold one after another often get cheaper: the *declining price anomaly*
(Ashenfelter 1989; van den Berg, van Ours and Pradhan 2001). Theory says it should not
happen: if every bidder plays the equilibrium, the expected price is the same for every
lot (Weber 1983). This model asks what breaks that. If some bidders are **myopic** (they
bid as if each lot were the last), how fast do prices fall, who pays, and why? And what
changes when the clock runs in continuous time and bidders take time to react?

The full plan, every result against its prediction, the Mesa lessons, the limitations and
the references are in [RESEARCH.md](RESEARCH.md).

## Interactive demo

![The app: the clock for lot 3, the prices paid so far, and the rewind panel](figures/app.jpg)

```bash
solara run app.py
```

- **Clock** (top left): the price falls continuously; dots are each bidder's stop price,
  coloured by rule. With reaction delays, a cross marks the price the press lands at.
- **This run** (top right): price of each lot, against the exact expectations for all
  equilibrium and all myopic markets.
- **Rewind** (bottom): replays the market from any lot after one change (myopic bidders
  switch to equilibrium, no reaction delays, or a slower clock) and draws both price
  paths. Lots before the rewind point stay identical.

## Model

`n` bidders with private values want one of `k < n` identical lots. Each lot has a Dutch
clock that starts at 1 and falls at speed `s`. A bidder decides when the clock reaches its
stop price `b`, and its press lands `d` later, at price `b - s d`. The first press buys
the lot, the winner leaves, and the next lot opens after a short gap. Rules: equilibrium
(Weber), myopic (one-shot first-price bid), truthful.

Mesa features: the clock is a `ContinuousState`; one `Threshold`, whose `Observable` limit
moves down the queue of stop prices, fires each decision at its exact time; presses and
the next lot are scheduled events. The rewind tape is a deep copy of the model before each
lot.

## Results

All with `n = 10`, `k = 5`, 1,000 to 10,000 seeded runs per setting, 95% intervals.

![Mean price path for different mixes of bidders](figures/2_price_paths.png)

1. **The model matches exact theory.** All equilibrium: flat prices, `5/11` per lot. All
   myopic: prices fall by `1/11` per lot. Largest |z| over 15 lot-by-rule cells: 0.60.
2. **A few myopic bidders make most of the decline.** One myopic bidder in ten gives 23%
   of the full decline, half of them give 73%.
3. **Who pays.** With 5 myopic bidders the seller earns 0.619 more; myopic bidders pay 85%
   of it, equilibrium bidders 15%.
4. **Why prices fall.** Myopic bidders win early and leave; equilibrium bidders are pushed
   to later lots, where their own rule bids a larger share of value. In every simulated
   market no equilibrium bidder ever won earlier or won a lot it would not have won, and
   this follows from a short proof. 91% of their loss comes from waiting.
5. **Reaction delays.** A delay moves money from seller to bidders and wastes almost
   nothing: revenue loss is about `k s d` (first order), efficiency loss grows with `s^2`
   (4.06 times when `s` doubles). At fast clocks fast bidders win first and leave, so
   prices fall even when everyone plays equilibrium.
6. **Other value distributions.** Under five distributions the size of the decline differs
   3.3 times, but the share made by half myopic bidders stays between 0.70 and 0.75.
7. **Imitation.** If bidders copy better-earning bidders, the myopic rule dies out
   (88.7% of markets have none left after 59 days) and the decline goes with it.

Figures 1 to 7 in [figures/](figures/) and every table in [results/](results/).

## How it is checked

- 594 tests: the clock against a no-clock ledger to 1e-9, rewind replays exactly, solvers
  against closed forms, a deviation test that equilibrium bids cannot be improved.
- Mutation testing: 25 injected bugs over two rounds, all caught.
- The analysis plans were committed before the runs ([RESEARCH.md](RESEARCH.md#analysis-plan)).

## Reproduce

```bash
pip install -r requirements.txt   # Mesa is pinned to main 66b8c18
pytest                            # about 1.5 minutes
python experiments.py             # round one data; matches results/checksums.txt
python analysis.py                # tables and figures 1-3
python study_delays.py            # E1 reaction delays, figure 4
python study_mechanism.py         # E2 why prices fall, figure 5
python study_distributions.py     # E3 other distributions, figure 6
python adaptation.py              # E4 imitation, figure 7
```

Each study takes a few minutes on a laptop. Seeds are fixed, so the tables come out the
same.

## Files

| file | what |
|---|---|
| `model.py` | bidders, the clock, the market, the rewind tape |
| `strategies.py`, `valuations.py` | bidding rules; value distributions and their equilibria |
| `theory.py` | exact expectations used in tests and plots |
| `experiments.py`, `analysis.py` | round one |
| `study_*.py`, `adaptation.py` | round two |
| `app.py` | the interactive demo |
| `RESEARCH.md` | plan, full results, Mesa lessons, limitations, references |
