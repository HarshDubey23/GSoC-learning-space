"""Three rules for where a bidder stops a Dutch clock.

Every rule maps (value, lot, n, k) to a stop price. Values are private and drawn from
U[0, 1]; ``n`` bidders compete for ``k`` identical lots sold one after another, and each
bidder wants one lot. ``lot`` counts from 1, so ``m = n - lot + 1`` bidders are still in
the market when that lot opens.
"""


def equilibrium(value: float, lot: int, n: int, k: int) -> float:
    """Weber (1983): the symmetric equilibrium of sequential first-price auctions.

    For uniform values the bid is the fraction (n - k) / m of the value. It is lowest
    on the first lot and rises to the one-shot bid on the last: a bidder who loses now
    still has a chance at a later lot, so it shades more while lots remain.
    """
    return (n - k) / (n - lot + 1) * value


def myopic(value: float, lot: int, n: int, k: int) -> float:
    """Treat the current lot as if it were the only one.

    This is the one-shot first-price equilibrium against the m - 1 rivals still in
    the market: (m - 1) / m of the value. It ignores the lots still to come, so it
    bids more than ``equilibrium`` on every lot but the last, where the two agree.
    """
    m = n - lot + 1
    return (m - 1) / m * value


def truthful(value: float, lot: int, n: int, k: int) -> float:
    """Stop the clock at your own value: no shading at all."""
    return value


def rival_cdf(x: float, a: float, width: float) -> tuple[float, float]:
    """CDF and density of a*U - Uniform(0, width) at a nonnegative x."""
    if x >= a:
        return 1.0, 0.0
    if x + width <= a:
        return (x + width / 2) / a, 1 / a
    # Only the triangular upper tail is still above x.
    tail = (a - x) / width
    return 1 - (a - x) * tail / (2 * a), tail / a


def best_response_stop(value, delay, speed, mean_delay, n):
    """One strategic bidder facing n-1 naive, independent uniform rivals.

    Maximize (value - x) * F(x)**(n-1) over attainable landing prices x.
    The log objective is concave. Bisect the sign of its derivative,
    multiplied by (value - x)*F(x), avoiding tiny win probabilities.
    """
    offset = speed * delay
    if offset >= 1:
        return 1.0  # even the earliest press pays zero, maximize priority
    a = (n - 1) / n
    width = 2 * speed * mean_delay
    if width == 0:
        return min(1.0, a * value + offset)
    lo, hi = 0.0, min(value, a, 1 - offset)

    def score(x):
        cdf, density = rival_cdf(x, a, width)
        return (n - 1) * (value - x) * density - cdf

    if score(lo) <= 0:
        return offset
    if score(hi) >= 0:
        return min(1.0, hi + offset)
    for _ in range(54):
        mid = (lo + hi) / 2
        if score(mid) > 0:
            lo = mid
        else:
            hi = mid
    return min(1.0, offset + (lo + hi) / 2)


STRATEGIES = {"equilibrium": equilibrium, "myopic": myopic, "truthful": truthful}
