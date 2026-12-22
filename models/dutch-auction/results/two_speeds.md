# One speed or two, in the same time

10 equilibrium bidders, 5 lots, uniform values, delays uniform on [0, 0.4],
seeds 0 through 999. The two-speed clock falls at 2.0, then at 0.1
from the given price on. The one-speed clock is set to take the same mean time per
lot. Losses are per market, relative to the same market without delays, with
paired 95% t intervals.

| Slows at | Time per lot, two / one | One speed | Revenue loss, two speeds | Revenue loss, one speed | Efficiency loss, two speeds | Efficiency loss, one speed |
|---|---|---|---|---|---|---|
| 0.4 | 0.592 / 0.584 | 1.312 | 0.42217 [0.40790, 0.43644] | 1.10729 [1.08780, 1.12679] | 0.05624 [0.04949, 0.06298] | 0.17105 [0.16016, 0.18193] |
| 0.5 | 1.013 / 1.010 | 0.658 | 0.16398 [0.15732, 0.17065] | 0.60488 [0.59429, 0.61548] | 0.01503 [0.01197, 0.01808] | 0.04263 [0.03853, 0.04674] |
| 0.6 | 1.848 / 1.847 | 0.328 | 0.10708 [0.10468, 0.10948] | 0.31574 [0.31030, 0.32118] | 0.00293 [0.00204, 0.00383] | 0.01123 [0.00969, 0.01276] |
| 0.7 | 2.783 / 2.783 | 0.210 | 0.09988 [0.09818, 0.10159] | 0.20537 [0.20187, 0.20888] | 0.00135 [0.00101, 0.00168] | 0.00448 [0.00367, 0.00528] |
