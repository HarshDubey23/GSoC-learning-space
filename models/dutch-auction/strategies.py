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


STRATEGIES = {"equilibrium": equilibrium, "myopic": myopic, "truthful": truthful}
