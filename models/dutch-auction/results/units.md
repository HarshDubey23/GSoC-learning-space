# Taking several units at one price

Two-unit lots give a 0.699 chance of taking another unit and 25 bidders.
The Mesa columns are 4000 simulated lots of three units.

## How three units were split

| Units per sale | Field lots | Field % | Predicted % | Mesa % |
|---|---:|---:|---:|---:|
| 3 | 463 | 42.1 | 48.8 | 48.5 |
| 1 + 2 | 267 | 24.3 | 21.0 | 21.7 |
| 2 + 1 | 241 | 21.9 | 21.0 | 20.7 |
| 1 + 1 + 1 | 128 | 11.6 | 9.1 | 9.1 |

## Price change between sales, three-unit lots (%)

| Units per sale | Change | Field | Predicted | Mesa (± 2 s.e.) |
|---|---|---:|---:|---:|
| 1 + 2 | 1→2 | -4.38 | -3.55 | -3.38 ± 0.28 |
| 2 + 1 | 1→2 | -2.52 | -2.78 | -2.92 ± 0.30 |
| 1 + 1 + 1 | 1→2 | -0.73 | -3.55 | -3.76 ± 0.44 |
| 1 + 1 + 1 | 2→3 | -2.18 | -3.76 | -3.78 ± 0.43 |

## Price change by units left before the earlier sale (%)

| Units left | Field 1→2 | Predicted 1→2 | Field 2→3 | Predicted 2→3 |
|---:|---:|---:|---:|---:|
| 2 (used to set the bidders) | -3.57 | -3.60 | -2.66 | -3.76 |
| 3 | -2.94 | -3.24 | -3.33 | -3.38 |
| 4 | -2.35 | -2.88 | -2.34 | -3.01 |
| 5 | -2.16 | -2.53 | -3.07 | -2.65 |
| 6 | -2.06 | -2.21 | -1.65 | -2.31 |
| 7 | -1.63 | -1.91 | -1.82 | -2.00 |
| 8 | -0.64 | -1.64 | -2.69 | -1.72 |
| 9 | -1.94 | -1.40 | -2.94 | -1.47 |
| 10 | -1.12 | -1.18 |  |  |

Mean miss 1→2, without the fitted change: 0.40 points. Repeating the two-unit change for every length misses by 1.71.

Mean miss 2→3, without the fitted change: 0.69 points. Repeating the two-unit change for every length misses by 1.01.

## Falls, ties and rises in all lots

Table 8 and the chance above give 7019 lots of 1 to 10 units. The paper has 7,034.
The t-value of the two-unit change puts its spread at 9.64%. The model has 4.17%. Noise of 6.15% per sale fills the gap.
Shares are falls / ties / rises in percent, after rounding prices to a tick that gives the ties between sales 1 and 2. Table 2 is used for nothing else.

| Sales | Field | Model | With noise | Noise only |
|---|---:|---:|---:|---:|
| 1→2 | 34.0 / 20.0 / 46.0 | 59.3 / 20.6 / 20.1 | 49.0 / 19.9 / 31.1 | 39.8 / 20.0 / 40.1 |
| 2→3 | 42.0 / 29.0 / 29.0 | 61.6 / 21.0 / 17.4 | 49.6 / 20.5 / 29.8 | 39.8 / 20.0 / 40.2 |
| 3→4 | 48.5 / 29.7 / 21.8 | 63.5 / 21.7 / 14.8 | 50.3 / 21.7 / 28.1 | 40.2 / 20.3 / 39.5 |
| 4→5 | 47.0 / 31.0 / 22.0 | 65.8 / 22.4 / 11.7 | 51.6 / 22.2 / 26.2 | 40.3 / 19.7 / 40.0 |
| 5→6 | 42.0 / 38.0 / 20.0 | 70.3 / 21.2 / 8.5 | 53.2 / 22.2 / 24.6 | 41.9 / 20.9 / 37.2 |
| 6→7 | 18.8 / 51.5 / 29.7 | 71.0 / 22.2 / 6.8 | 48.7 / 26.7 / 24.6 | 43.3 / 18.3 / 38.4 |
| Tick | | 0.012 | 0.044 | 0.050 |
| Rises 1→2 before rounding | | 30.5 | 40.7 | 50.2 |
| Distance after sale 2 | | 18.82 | 8.79 | 14.00 |

Distance is the weighted total variation of [the first comparison](roses.md).

After a winner takes exactly one unit the model raises the next price in 13% to 16% of lots. With 100 bidders in place of 25 it is 15% to 22%.
