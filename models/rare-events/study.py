"""Repeat the estimates many times, and compare them with the exact chances.

Takes about ten minutes on five cores, and writes results.json for figure.py.
"""

import json
import pickle
import time
from concurrent.futures import ProcessPoolExecutor

from rare_events import Outbreak, by_saving, by_waiting, exact, exact_ill_for

DAYS = 200
REPEATS = 60
RUNS = 200  # for each ten days, so 4,000 short runs for one estimate
LONGEST = 30  # days, for the version in which nobody is ill for longer


def separate(seed):
    """Return an estimate from separate runs, and the processor time that it took."""
    began = time.process_time()
    chances = by_waiting(Outbreak(), DAYS, 2000, seed)
    return chances, time.process_time() - began


def saved(seed, **parameters):
    """Return an estimate from saved runs, its time, and how long people were ill.

    The last one is the mean number of people in a run that are ill on the last day, and
    have been for at least 0, 10, 20, ... days.
    """
    began = time.process_time()
    chances, runs = by_saving(Outbreak(**parameters), DAYS, RUNS, seed)
    took = time.process_time() - began
    days = [
        DAYS - agent.ill_since
        for run in runs
        for agent in pickle.loads(run).agents
        if agent.ill_since is not None
    ]
    ill_for = [
        sum(d >= least for d in days) / max(len(runs), 1)
        for least in range(0, DAYS + 1, 10)
    ]
    return chances, took, ill_for


def main():
    """Run the study."""
    with ProcessPoolExecutor(5) as pool:
        calculated = pool.submit(exact, Outbreak(), DAYS)
        saving = [pool.submit(saved, i) for i in range(REPEATS)]
        limited = [pool.submit(saved, i, longest=LONGEST) for i in range(REPEATS)]
        waiting = [pool.submit(separate, i) for i in range(REPEATS)]
        alive, ill = calculated.result()
        results = {
            "exact": alive[::10],
            "exact_ill_for": exact_ill_for(ill)[::10],
            "saving": [job.result() for job in saving],
            "limited": [job.result() for job in limited],
            "waiting": [job.result() for job in waiting],
        }
    with open("results.json", "w") as file:
        json.dump(results, file)


if __name__ == "__main__":
    main()
