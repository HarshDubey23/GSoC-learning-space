"""The exact mean waits for the models in waiting.py: a formula, or a Markov chain.

A chain follows every state that the model can be in, with at most ``LONGEST`` agents in
the queue. Little's law then turns the mean number that wait into the mean wait.
"""

import math
from collections import deque
from itertools import pairwise

import numpy as np
from scipy.integrate import quad
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

LONGEST = 150


def mean_wait(start, moves, waiting, rate):
    """Solve the chain that ``moves`` describes, as (next state, rate) for a state."""
    number, todo, flows = {start: 0}, deque([start]), []
    while todo:
        state = todo.popleft()
        for other, speed in moves(state):
            if other not in number:
                number[other] = len(number)
                todo.append(other)
            here, there = number[state], number[other]
            flows += [(there, here, speed), (here, here, -speed)]
    rows, columns, speeds = zip(*flows)
    size = len(number)
    matrix = coo_matrix((speeds, (rows, columns)), (size, size)).tolil()
    matrix[0, :] = 1  # the chances add up to 1
    chances = spsolve(matrix.tocsc(), np.eye(size)[0])
    return sum(chances[i] * waiting(state) for state, i in number.items()) / rate


def beds(rate, places):
    """Erlang C."""
    full = rate**places / math.factorial(places) * places / (places - rate)
    free = sum(rate**n / math.factorial(n) for n in range(places))
    return full / (free + full) / (places - rate)


def triage(rate, places, shares):
    """Mean wait of each priority, most urgent first (Cobham)."""
    empty = beds(rate, places) * (1 - rate / places)
    load = np.cumsum([0, *shares]) * rate / places
    return [empty / ((1 - a) * (1 - b)) for a, b in pairwise(load)]


def giving_up(rate, places, patience):
    """Erlang A."""

    def moves(n):
        leaving = min(n, places) + max(0, n - places) / patience
        up = [(n + 1, rate)] if n < LONGEST else []
        return up + ([(n - 1, leaving)] if n else [])

    return mean_wait(0, moves, lambda n: max(0, n - places), rate)


def two_wards(rate, beds, places):
    """Follow (waiting, in bed, in bed but done, in the next ward)."""

    def settle(waiting, ill, done, moved):
        go = min(done, places - moved)
        done, moved = done - go, moved + go
        come = min(waiting, beds - ill - done)
        return waiting - come, ill + come, done, moved

    def moves(state):
        waiting, ill, done, moved = state
        if waiting < LONGEST:
            yield settle(waiting + 1, ill, done, moved), rate
        if ill:
            yield settle(waiting, ill - 1, done + 1, moved), ill
        if moved:
            yield settle(waiting, ill, done, moved - 1), moved

    return mean_wait((0, 0, 0, 0), moves, lambda state: state[0], rate)


def clinic(rate, doctors, rooms, share, longest=10):
    """Follow (with a doctor and a room, with a room, who waits), in order of arrival.

    A longer line than ``longest`` is left out, which is fine if the clinic isn't busy.
    """

    def settle(both, room, line):
        waits = ""
        for need in line:
            if both + room < rooms and (need == "r" or both < doctors):
                both, room = both + (need == "b"), room + (need == "r")
            else:
                waits += need
        return both, room, waits

    def moves(state):
        both, room, line = state
        if len(line) < longest:
            yield settle(both, room, line + "b"), rate * share
            yield settle(both, room, line + "r"), rate * (1 - share)
        if both:
            yield settle(both - 1, room, line), both
        if room:
            yield settle(both, room - 1, line), room

    return mean_wait((0, 0, ""), moves, lambda state: len(state[2]), rate)


def gpus(rate, longest=8):
    """Follow (busy, busy, who waits) for jobs that need the first, the second or any GPU."""

    def settle(first, second, line):
        waits = ""
        for need in line:
            if need in "1e" and not first:
                first = 1
            elif need in "2e" and not second:
                second = 1
            else:
                waits += need
        return first, second, waits

    def moves(state):
        first, second, line = state
        if len(line) < longest:
            for need in "12e":
                yield settle(first, second, line + need), rate / 3
        if first:
            yield settle(0, second, line), 1
        if second:
            yield settle(first, 0, line), 1

    either = mean_wait((0, 0, ""), moves, lambda state: state[2].count("e"), rate / 3)
    everyone = mean_wait((0, 0, ""), moves, lambda state: len(state[2]), rate)
    return either, (3 * everyone - either) / 2


def large_jobs(rate, places, passing=False, longest=10):
    """Follow (small jobs, large jobs, who waits), if half of the jobs needs two places."""

    def settle(small, large, line):
        waits = ""
        for need in line:
            if small + 2 * large + int(need) <= places and (passing or not waits):
                small, large = small + (need == "1"), large + (need == "2")
            else:
                waits += need
        return small, large, waits

    def moves(state):
        small, large, line = state
        if len(line) < longest:
            for need in "12":
                yield settle(small, large, line + need), rate / 2
        if small:
            yield settle(small - 1, large, line), small
        if large:
            yield settle(small, large - 1, line), large

    return [
        mean_wait((0, 0, ""), moves, lambda state, n=need: state[2].count(n), rate / 2)
        for need in "21"
    ]


def breaks(rate, length):
    """One person: the wait without breaks, and the rest of a break (exponential)."""
    return beds(rate, 1) + length


def lab(rate, most):
    """Follow how many wait while the person works, or None if they don't."""

    def moves(waiting):
        if waiting is None:
            yield 0, rate
            return
        if waiting < LONGEST:
            yield waiting + 1, rate
        yield (max(waiting - most, 0) if waiting else None), 1

    return mean_wait(None, moves, lambda waiting: waiting or 0, rate)


def emergencies(urgent, normal):
    """Mean time from arrival to departure, urgent first."""
    return 1 / (1 - urgent), 1 / ((1 - urgent) * (1 - urgent - normal))


def bikes(rate, first, docks, number, patience, longest=20):
    """Mean wait for a bike at both stations, and for a dock at the second.

    Follow (bikes minus waiting riders) at each station, and who rides to the second.
    """
    rates = (rate * first, rate * (1 - first))

    def moves(state):
        *stations, to_second = state
        riding = number - sum(max(0, bikes) for bikes in stations)
        for here in (0, 1):
            bikes, arriving = stations[here], (riding - to_second, to_second)[here]

            def new(change, leave, arrive=0, here=here):
                other = list(stations)
                other[here] += change
                return *other, to_second + (leave if here == 0 else 0) - arrive * here

            if bikes > -longest:
                yield new(-1, bikes > 0), rates[here]
            if bikes < 0:
                yield new(1, 0), -bikes / patience
            if arriving:  # who waits for a bike takes it at once
                yield new(1, bikes < 0, 1), arriving

    def mean(what):
        return mean_wait((0, 0, number // 2), moves, what, 1)

    arrive_at_second = mean(lambda state: state[2])
    return [
        mean(lambda state: max(0, -state[0])) / rates[0],
        mean(lambda state: max(0, -state[1])) / rates[1],
        mean(lambda state: max(0, state[1] - docks)) / arrive_at_second,
    ]


def breakdowns(rate, places, works, broken):
    """Mean time until a car leaves. ``broken`` is the mean time of a repair."""

    def moves(state):
        cars, open_ = state
        yield (cars, not open_), 1 / (works if open_ else broken)
        if cars < LONGEST:
            yield (cars + 1, open_), rate
        if cars and open_:
            yield (cars - 1, open_), min(cars, places)

    return mean_wait((0, True), moves, lambda state: state[0], rate)


def batches(rate, size, longest):
    """Mean wait if there's always a free machine.

    A batch starts when it's full, or ``longest`` after its first sample.
    """

    def more(number, time):  # the chance of so many others within this time
        return math.exp(-rate * time) * (rate * time) ** number / math.factorial(number)

    others = range(size - 1)
    waited = quad(
        lambda time: sum((n + 1) * more(n, time) for n in others), 0, longest
    )[0]
    taken = size - sum((size - 1 - n) * more(n, longest) for n in others)
    return waited / taken
