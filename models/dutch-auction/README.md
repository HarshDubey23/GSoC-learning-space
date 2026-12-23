# Sequential Dutch auctions

**Can a bidder win by deciding later?** A decides at 0.60, but takes
0.5 seconds to react. B acts immediately at 0.58. If the price falls by
0.05 per second, A's press would land at 0.575. B gets there first.
At 0.03 per second A wins. [Run the worked example](tests/test_delays.py).

With five identical lots the effect carries over. Each winner leaves,
so a change in timing can change who competes in every later sale.

## Try it

Run these commands here with Python 3.13, Git and an active virtual environment.

```bash
python -m pip install -r requirements.txt
python -m solara run app.py
```

![Earlier demo showing the auction clock, price history and a rewind from lot three](figures/app.jpg)

1. Set **myopic** to 0, **clock speed** to 0.5 and **mean reaction delay** to 0.2. Reset the model.
2. Follow the clock. A dot marks a decision and a cross marks where the press would land. The dashed price paths are expectations without delays.
3. Rewind to lot 3 and choose **Compensate for delay**. The first two sales stay fixed. Compare with **Remove delays** from the same lot.
4. Try speed 2. A bidder can press at opening, but cannot press before it. Now those two replays can diverge.

## What changed the price?

| Experiment | Observation |
| --- | --- |
| [Change the rule](results/mixtures_n10_k5.md) | With 10 bidders and 5 lots, switching 5 bidders to the one-shot rule raised mean seller revenue from 2.273 to 2.892. |
| [Change the timing](results/timing.md) | At speed 0.5, pressing early recovered the entire mean loss of 0.46649. At speed 2, a loss of 0.23172 remained. |
| [Slow the clock down](results/two_speeds.md) | A clock that slows down at 0.6 lost 0.107 of revenue to delays. One steady speed that took the same time per lot lost 0.316. |
| [Compare with rose auctions](results/roses.md) | The mixed market came closer on later price changes but predicted far too many declines between sales 1 and 2. |
| [Let the winner take several units](results/units.md) | Set on two-unit rose lots only, the model predicts the first price drop in longer lots to within 0.40 points on average. Prices rise too rarely, and [giving each sale its own noise](FINDINGS.md#why-the-price-does-not-rise-often-enough) explains part of that. |
| [Vary every assumption at once](results/sensitivity.md) | [Each question has its own deciding assumption](FINDINGS.md#which-assumption-matters-most). Knowing the share of myopic bidders would remove only a third of the variance in the price trend, so a falling price alone does not show that bidders are myopic. |

The timing study also lets one bidder optimize expected surplus against
nine delayed rivals in a single sale. The multi-lot experiment uses a
simpler rule that compensates for a known delay. [Assumptions and evidence](FINDINGS.md).

## Reproduce

```bash
python -m pytest -q
python study_timing.py
python study_two_speeds.py
python study_partial.py
python study_roses.py
python study_units.py
python study_sensitivity.py 4  # about 10 minutes
python sweep.py 6
```

The studies regenerate their [result tables](results/) independently.
[`sweep.py`](sweep.py) runs the main experiment through Mesa's `run_scenarios` in
worker processes and checks that all 42,000 runs reproduce the stored
[checksums](results/checksums.txt).
The [original experiments](RESEARCH.md#how-to-run) cover bidding rules,
reaction delays, value distributions and imitation. The [derivations](DERIVATIONS.md)
give the checks behind them. Mesa is pinned to [4c0f4cc](https://github.com/mesa/mesa/commit/4c0f4cc3b896da8f4879c6fb3b418b5ecfdd4f1d).
One pickle test is an expected failure on that revision. Rewind uses in-memory copies.

## Check another version of Mesa

Mesa is still deciding how a value that changes over time should work. The
[clock](clocks/) is written three times: for
[Mesa main](clocks/main.py) and for the proposals
[#5018](clocks/pr5018.py) and [#5045](clocks/pr5045.py). Everything else is the same
code, so the same tests run on each of them:

```bash
python check_mesa.py main 5045 5018 ../mesa
```

A number is a pull request to Mesa, and the last one is a folder. The tests compare the
sales with ledgers worked out without Mesa. The same can be run
[on GitHub](https://github.com/HarshDubey23/GSoC-learning-space/actions/workflows/check-mesa.yml).
