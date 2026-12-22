"""Repeat both estimates many times, and compare them with the exact chances.

Takes about ten minutes on five cores, and writes results.json for figure.py.
"""

import json
import time
from concurrent.futures import ProcessPoolExecutor

from rare_events import by_saving, by_waiting, exact, outbreak

DAYS = 200
REPEATS = 60
RUNS = 200  # for each ten days, so 4,000 short runs for one estimate


def timed(estimate, runs, seed):
    """Return an estimate and the processor time that it took."""
    began = time.process_time()
    result = estimate(outbreak(), DAYS, runs, seed)
    return result, time.process_time() - began


def main():
    """Run the study."""
    with ProcessPoolExecutor(5) as pool:
        calculated = pool.submit(exact, outbreak(), DAYS)
        saving = [pool.submit(timed, by_saving, RUNS, i) for i in range(REPEATS)]
        waiting = [pool.submit(timed, by_waiting, 2000, i) for i in range(REPEATS)]
        results = {
            "exact": calculated.result()[::10],
            "saving": [job.result() for job in saving],
            "waiting": [job.result() for job in waiting],
        }
    with open("results.json", "w") as file:
        json.dump(results, file)


if __name__ == "__main__":
    main()
