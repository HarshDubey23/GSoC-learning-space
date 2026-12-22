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

## How often the price rises

After a winner takes one unit, the model raises the next price in 13% of two-unit lots, up to 16% of ten-unit lots. Table 2 of the paper has 46% between sales 1 and 2.
