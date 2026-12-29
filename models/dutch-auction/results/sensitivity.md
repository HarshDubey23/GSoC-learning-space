# Which assumption decides the result?

Sobol indices from 3,584 design points, each the mean of
the same 20 markets, with five lots. *Alone* is the share of the variance
that goes away if only this input is known. *In total* also counts what it does
together with the others. 95% bootstrap intervals. The last column repeats the
study in 20 other markets.

## Mean price

90% of the design points lie between 0.286 and 0.857.

| Input | Alone | In total | In total, other markets |
|---|---|---|---|
| shape of values | 0.58 [0.50, 0.67] | 0.60 [0.54, 0.68] | 0.63 |
| bidders | 0.17 [0.12, 0.23] | 0.20 [0.18, 0.23] | 0.22 |
| price drop | 0.12 [0.08, 0.16] | 0.13 [0.11, 0.15] | 0.10 |
| correction | 0.04 [0.01, 0.07] | 0.06 [0.05, 0.07] | 0.05 |
| share myopic | 0.02 [-0.00, 0.05] | 0.03 [0.03, 0.04] | 0.03 |

## Price trend

90% of the design points lie between -0.093 and -0.010.

| Input | Alone | In total | In total, other markets |
|---|---|---|---|
| share myopic | 0.36 [0.28, 0.44] | 0.43 [0.36, 0.51] | 0.56 |
| shape of values | 0.19 [0.13, 0.26] | 0.30 [0.25, 0.34] | 0.30 |
| bidders | 0.18 [0.12, 0.24] | 0.27 [0.23, 0.32] | 0.20 |
| price drop | 0.07 [0.02, 0.11] | 0.13 [0.11, 0.16] | 0.11 |
| correction | 0.02 [-0.00, 0.04] | 0.04 [0.03, 0.05] | 0.04 |

## Surplus lost

90% of the design points lie between 0.000 and 0.076.

| Input | Alone | In total | In total, other markets |
|---|---|---|---|
| price drop | 0.68 [0.59, 0.79] | 0.81 [0.71, 0.92] | 0.78 |
| shape of values | 0.02 [-0.04, 0.08] | 0.21 [0.17, 0.27] | 0.25 |
| correction | 0.04 [-0.02, 0.09] | 0.19 [0.15, 0.24] | 0.27 |
| bidders | -0.01 [-0.05, 0.03] | 0.11 [0.09, 0.14] | 0.13 |
| share myopic | -0.00 [-0.01, 0.01] | 0.00 [0.00, 0.01] | 0.00 |
