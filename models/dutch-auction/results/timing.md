# Timing decisions with known delays

10 bidders, uniform values, delays uniform on [0, 0.4], seeds 0 through 1999.
Brackets give paired 95% t intervals across markets. Zero means below 1e-12.

## Five lots, all bidders use the same timing policy

Revenue loss is relative to the same market without delay. Clipping counts
markets with at least one desired decision before opening, including losers.
Order compares the full winner sequence under compensation to zero delay.

| Speed | Naive loss | Compensated loss | Clipping | Order changed |
|---|---|---|---|---|
| 0.2 | 0.19421 [0.19192, 0.19649] | 0 | 0.00% | 0.00% |
| 0.5 | 0.46649 [0.46088, 0.47210] | 0 | 0.00% | 0.00% |
| 1.0 | 0.87482 [0.86416, 0.88549] | 0.00057 [0.00033, 0.00080] | 2.65% | 0.50% |
| 2.0 | 1.50174 [1.48448, 1.51900] | 0.23172 [0.22283, 0.24062] | 87.00% | 70.85% |

## One lot, only bidder 1 changes timing

Mean surplus gain of the best response against nine naive rivals.

| Speed | Over naive | Over compensation |
|---|---|---|
| 0.2 | 0.00120 [0.00026, 0.00213] | 0.00086 [0.00027, 0.00145] |
| 0.5 | 0.00411 [0.00256, 0.00567] | 0.00254 [0.00136, 0.00372] |
| 1.0 | 0.01071 [0.00832, 0.01310] | 0.00417 [0.00255, 0.00579] |
| 2.0 | 0.01518 [0.01164, 0.01872] | 0.00673 [0.00460, 0.00886] |
