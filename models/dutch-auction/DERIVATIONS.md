# Working through the auction

Assume independent private values on $[0,1]$, risk-neutral bidders,
unit demand and $k<n$ identical sales. Each winner exits permanently.
Lot $j$ starts with $m=n-j+1$ bidders. The speed $s$ is positive.
Unless specified, values are uniform, no bidder is delayed, and ties
have probability zero.

## Why the bid depends on the number of lots left

Start with a single lot. Against $m-1$ rivals using an increasing rule
$b$, reporting type $z$ instead of $v$ gives expected surplus
$(v-b(z))z^{m-1}$. Differentiating at $z=v$ gives

$$
v b'(v)=(m-1)(v-b(v)).
$$

Multiply by $v^{m-2}$ and integrate from zero. The left side after
rearranging is the derivative of $v^{m-1}b(v)$. This gives
$b(v)=(m-1)v/m$. A myopic bidder repeats this calculation every round.

For several lots, use the sequential first-price recursion in
[valuations.py](valuations.py). At the marginal win the next highest
type is just below the bidder's own. Waiting leaves the continuation
bid as the relevant cost. Write $h_{k+1}(v)=v$ and let $Y$ be the
maximum of $r=n-j$ independent rival draws. Then

$$
h_j(v)=E[h_{j+1}(Y)\mid Y<v].
$$

For $F(v)=v^a$, the conditional CDF on $0<y<v$ is $(y/v)^{ar}$.
Integrating its density gives $E[Y\mid Y<v]=v\,ar/(ar+1)$.
Each backward step multiplies the next coefficient by that factor.
When $a=1$ the product telescopes.

$$
h_j(v)=v\prod_{q=j}^{k}\frac{n-q}{n-q+1}
      =v\frac{n-k}{n-j+1}.
$$

With ten bidders and five lots the first factors are 0.5 and 0.9.
Both rules end at $5/6$. For a general continuous CDF, the numerical
solver integrates the next bid curve against $d(F^r)$ and divides by
$F(v)^r$. [Tests](tests/test_valuations.py) compare with the power family.

## When the winner can take more than one

At the flower auction the winner says how many units to take at the
price on the clock. Suppose that after each unit the winner takes
another with probability $w$ while any are left, then leaves. Nobody
knows their own number in advance, and each unit is worth $v$.
From $r$ units a winner expects to take $A_r=1+w+\dots+w^{r-1}$.

Let $m$ bidders face $r$ units and bid $c_{m,r}v$. A bidder at the
margin who loses to a rival with the same value is then the highest
bidder left, so the next sale is certain, if there is one. The rival
leaves $r-q$ units with probability $w^{q-1}(1-w)$. The first-order
condition from the single lot becomes

$$
A_r\frac{d}{dv}\left[v^{m-1}c_{m,r}v\right]=(m-1)v^{m-1}
\left[A_r-\sum_{q=1}^{r-1}w^{q-1}(1-w)A_{r-q}(1-c_{m-1,r-q})\right].
$$

Integrating from zero gives the recursion in
[strategies.py](strategies.py), starting at $c_{m,1}=(m-1)/m$.

$$
c_{m,r}=\frac{m-1}{m}\left[1-\frac{1}{A_r}\sum_{q=1}^{r-1}
w^{q-1}(1-w)A_{r-q}(1-c_{m-1,r-q})\right].
$$

At $w=0$ this is Weber's $(m-r)/m$. At $w=1$ it is the myopic
$(m-1)/m$. In between, waiting is worth less than in Weber's auction
because the units may be gone, so early bids are higher and prices
fall on average when a later sale does happen. The next winner's
value is the largest of $m-1$ uniform draws below the last one, so the
mean log price change after $q$ units is

$$
\log\frac{c_{m-1,r-q}}{c_{m,r}}-\frac{1}{m-1}.
$$

In a two-unit lot everything but the draw is constant, so the change has
standard deviation $1/(n-1)$. If each sale adds its own noise with standard
deviation $s$ to the log price, the change has variance
$1/(n-1)^2+2s^2$. [The noise test](FINDINGS.md#why-the-price-does-not-rise-often-enough)
sets $s$ from that.

[A test](tests/test_units.py) integrates the surplus of every other
first bid without using the model, for two, three and four units.

## A flat mean can hide a lot of price changes

In a homogeneous market the largest remaining value wins. The $j$-th
highest uniform draw $V_j$ has distribution $\mathrm{Beta}(m,j)$.
Its mean is $m/(n+1)$ and variance is $mj/((n+1)^2(n+2))$.
Multiply the mean by the bid factor and the variance by its square.

$$
E[P_j^{W}]=\frac{n-k}{n+1},\qquad
E[P_j^{M}]=\frac{n-j}{n+1},\qquad
E[P_j^{T}]=\frac{n-j+1}{n+1}.
$$

For $n=10,k=5$ the Weber mean is $5/11$ each round. Myopic means
start at $9/11$ and end at $5/11$. The expected slope is $-1/11$
for myopic bidders. This is why the studies multiply slopes by 11.
A single run can move either way under Weber.

There is a stronger check on the field comparison. Conditional on $V_j$,
the next value divided by $V_j$ is the maximum of $m-1$ uniforms.
Weber's price falls exactly when this ratio is below $(m-1)/m$.
The probability of a fall is $((m-1)/m)^{m-1}$, about 38.74% on the
first transition for ten bidders. Compare the unrounded [simulation](results/roses.md).

For the power family, the transformed values $F(V_j)$ are uniform
order statistics. The conditional mean of $V_{j+1}/V_j$ is
$a(m-1)/(a(m-1)+1)$, exactly the ratio of successive Weber
coefficients $c_j/c_{j+1}$. The expected price stays flat again.

## Who gets pushed back?

Rank values from high to low. A Weber bidder of rank $r$ wins sale $r$
in an all-Weber market if $r\leq k$. Switch some other bidders to myopic
rules. Each higher type still bids more than this bidder on every lot.
To win lot $j<r$, all $r-1$ higher types must have exited. Only $j-1$
exits have happened. This is impossible. The same argument excludes a Weber bidder
with $r>k$ from winning any of the $k$ sales.

If the bidder moves from $r$ to $j>r$, its lost surplus is
$v(c_j-c_r)$. If it stops winning, it loses $v(1-c_r)$. Sum these two
groups separately to get the waiting and exclusion components in
[E2](results/e2_crowding_out.md). The 91% share is measured.
The counting proof gives the direction only. Unequal delays can break it.

## When timing changes a winner

A decision at $b$ arrives after $(1-b)/s+d$. Multiply by $s$ and
rearrange. The earliest arrival maximizes $x=b-sd$. Compare **raw**
scores before flooring the winner's price at zero. Two negative scores
can produce the same payment and still imply different arrival times.

For decisions at 0.60 and 0.58 with delays 0.5 and 0, the first bidder
wins when $0.60-0.5s>0.58$, or $s<0.04$.

To aim for price $p$, decide at $\min(1,p+sd)$. The landing score is
$\min(p,1-sd)$. When every target fits, the winner and time match the
zero-delay auction. The same bidders start the next sale, so induction
restores the whole sequence. With ties, simultaneous arrivals also
require a consistent tie policy.

Because the regression slope is linear, the observed price slope is

$$
L(P)=L(b)-sL(d)+L(\max(0,sd-b)).
$$

All three series use the winners of the delayed market. The final term
is the zero-price correction in [E1](results/e1_delays_equilibrium.md).

## Why revenue and allocation respond differently

For a fixed market with distinct values, small enough $s$ leaves every
winner unchanged and the floor inactive. The revenue loss then equals
$s\sum_{j=1}^k d_j$. Independent delays with mean $\bar d$ give a
first-order term $ks\bar d$ in the homogeneous uniform model.

To see the remainder, bound delays by $D$ and the common bid factor
below by $c>0$. A reversal requires two values within $sD/c$ of each
other. With fixed $n$ and bounded density, a union bound gives probability
$O(s)$. Even on these paths, a winner can be at most $sD/c$ below the
best remaining value. Each mistaken allocation therefore costs $O(s)$
in absolute value and the expected total value loss is $O(s^2)$.
The same near-tie argument limits changes to ordered winning values,
so switching winners alters the first-order revenue calculation by
$O(s^2)$ in expectation. A binding floor at small speeds also requires
a winning target near zero.

This argument concerns absolute value loss. E1 divides by the sum of the
top $k$ values. For uniform draws, condition on the maximum $M$. The
remaining draws rescale to uniforms on $[0,M]$, so the relative gap and
the near-tie probability each scale at most as a constant times $s/M$.
For $n>2$, $E[1/M^2]=n/(n-2)$ is finite. The quadratic upper bound
therefore also applies to the reported relative loss. An upper bound
does not establish the leading coefficient. The observed doubling
ratio is [4.06 with a 95% interval of 3.13 to 5.36](results/e1_scaling.md).

## One strategic bidder

One lot, $n-1$ naive rivals. Each rival's raw score is $aU-Z$ where
$a=(n-1)/n$, $U$ is uniform on $[0,1]$ and $Z$ is independently uniform
on $[0,w]$ with $w=2s\bar d$. For $x\geq0$, averaging
$\min(1,(x+Z)/a)$ gives

$$
G(x)=\begin{cases}
1 & x\geq a,\\
(x+w/2)/a & x+w\leq a,\\
1-(a-x)^2/(2aw) & \text{otherwise}.
\end{cases}
$$

At $w=0$ use $\min(1,x/a)$. A focal bidder knows $v,d,s$ and the rival
distribution. If $sd\geq1$, even an opening press pays zero and earlier
is weakly better. Otherwise a negative score cannot improve on zero.
Above $a$ the win probability cannot improve. Maximize

$$
(v-x)G(x)^{n-1},\qquad 0\leq x\leq\min(v,a,1-sd).
$$

On the positive interior the log objective is concave because $G$ is
nonnegative and concave there. The sign of its derivative equals the
sign of $(n-1)(v-x)G'(x)-G(x)$. Check both endpoints and bisect a
sign change. Press at $x+sd$. When rivals have zero delay this reduces
to targeting $\min(av,1-sd)$. The [grid test](tests/test_timing.py)
integrates over rival delays independently and compares 10,001 choices.

## Imitation

Each bidder samples another bidder uniformly and copies a better rule
with probability equal to the positive surplus difference. For a pair
with different rules and surpluses $u_M,u_W$, the two directions
contribute $[(u_M-u_W)_+-(u_W-u_M)_+]/(n-1)$ to the expected change
in the myopic count. This simplifies to $(u_M-u_W)/(n-1)$.
Summing across $q(n-q)$ mixed pairs gives

$$
E[\Delta q\mid u]=\frac{q(n-q)}{n-1}(\bar u_M-\bar u_W).
$$

At either absorbing endpoint the change is zero. Negative drift inside
the interval does not guarantee extinction in every run.
[Fixation frequencies](results/e4_fixation.md) check this distinction.
