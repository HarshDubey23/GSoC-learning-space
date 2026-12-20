# Correcting part of the delay

Every bidder decides `share x speed x delay` above its target. Ten bidders,
uniform values, Weber rule, delays uniform on [0, 0.4], seeds 0 through 1999.
Losses are against the same market without delay; 95% t intervals.
Efficiency loss is the share of the best possible surplus lost, in percent.

| Speed | Share | Revenue loss | Efficiency loss (%) |
|---|---|---|---|
| 0.2 | 0.0 | 0.19421 [0.19192, 0.19649] | 0.11 [0.09, 0.12] |
| 0.2 | 0.5 | 0.09848 [0.09734, 0.09963] | 0.03 [0.02, 0.03] |
| 0.2 | 1.0 | 0.00000 [-0.00000, 0.00000] | 0.00 [0.00, 0.00] |
| 0.5 | 0.0 | 0.46649 [0.46088, 0.47210] | 0.73 [0.67, 0.79] |
| 0.5 | 0.5 | 0.24101 [0.23816, 0.24387] | 0.17 [0.15, 0.19] |
| 0.5 | 1.0 | -0.00000 [-0.00000, -0.00000] | 0.00 [0.00, 0.00] |
| 1.0 | 0.0 | 0.87482 [0.86416, 0.88549] | 2.87 [2.72, 3.03] |
| 1.0 | 0.5 | 0.46649 [0.46088, 0.47210] | 0.73 [0.67, 0.79] |
| 1.0 | 1.0 | 0.00057 [0.00033, 0.00080] | 0.00 [0.00, 0.00] |
| 2.0 | 0.0 | 1.50174 [1.48448, 1.51900] | 10.01 [9.65, 10.37] |
| 2.0 | 0.5 | 0.88653 [0.87568, 0.89738] | 3.35 [3.17, 3.53] |
| 2.0 | 1.0 | 0.23172 [0.22283, 0.24062] | 4.78 [4.53, 5.04] |

At speed 0.2, efficiency loss with share 0.5 / share 0: 0.26 [0.21, 0.32] (square law: 0.25).

## Speed 2: top-five bidders who get no lot

| Share | Markets | Mean value lost there | Share of them who hit the opening price |
|---|---|---|---|
| 0.5 | 1271 | 0.189 | 0.180 |
| 1.0 | 1122 | 0.326 | 1.000 |
