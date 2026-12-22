# Why I am learning Mesa

## Who I am

I'm Harsh Dubey, a B.Tech student in Computer Science and Engineering
(AI & ML) at KIET, Ghaziabad. In my work on language models, I've been
looking at what happens when a system can retry a decision. A final answer
can hide a lot about how the system got there. I wanted to study a setting
where I could see every decision and check the outcome by hand.

## Why Mesa

The Dutch auction gave me a small enough example. Suppose I decide to buy
at 0.60. My button press takes half a second to reach the auctioneer. At a
clock speed of 0.05 per second, the price has already reached 0.575 when
my press arrives. Someone who decided **later**, at 0.58, can still beat me.

That distinction between deciding and acting is why I kept the clock in
the model. For these simple rules I can calculate the winner by sorting
the arrival times. In Mesa I can also stop the clock between those events,
inspect the bidders and replay a sale from the next lot. I use the
[calculation](models/dutch-auction/tests/test_delays.py) to check that
the event sequence makes sense.

## What I want to learn

I want to get better at finding out when an explanation is wrong.
One of my first checks was whether the average price stayed flat when
everyone used the same forward-looking rule. It did. Then I looked at
[rose auctions](models/dutch-auction/FINDINGS.md). In the first two
transactions, one price in five stayed unchanged. My continuous model
almost never produced that outcome. Rounding helped with the ties, but
the model still got the frequency of price increases wrong later on.

The next question I'd like to try is what happens when the winner can
take more than one unit at the same price. That changes who comes back
for the next sale, something rounding alone cannot do.
[I tried it](models/dutch-auction/FINDINGS.md#letting-the-winner-take-more).
It gets close to the average price drop, but it predicts far fewer
price increases than the auction had.

## Where I want to contribute

I care about being able to pause a simulation, inspect it and trust what
happens after it resumes. Trying to save the auction mid-lot led to
[mesa/mesa#4907](https://github.com/mesa/mesa/pull/4907). The clock's
rate was a function, and saving the initialized state with pickle failed.
The check I care about is whether the same bidders win at the same times
and pay the same prices after a reload.

I'd like to keep working on event scheduling, state and data collection.
A useful starting point for me is a small model that another contributor
can run, a prediction they can check, and a test that shows exactly where
the two diverge.
