"""Run every model often enough to compare it with the exact mean wait: results.json."""

import json
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor

import exact
import waiting

RUNS, UNTIL, START = 60, 4000, 300  # what happens before START isn't counted
SHARES = [0.2, 0.3, 0.5]
ALL = "all"
EXACT = {  # for each model the kinds of agents, and their exact mean wait
    "Beds": {ALL: exact.beds(2.4, 3)},
    "Triage": dict(zip([(0, 1), (-1, 1), (-2, 1)], exact.triage(2.4, 3, SHARES))),
    "GivingUp": {ALL: exact.giving_up(2.4, 3, 2)},
    "TwoWards": {ALL: exact.two_wards(0.5, 2, 1)},
    "Clinic": {ALL: exact.clinic(1.3, 2, 3, 0.5)},
    "Breaks": {ALL: exact.breaks(0.5, 2)},
    "Lab": {ALL: exact.lab(2.4, 4)},
    "Emergencies": dict(zip([1, 0], exact.emergencies(0.3, 0.4))),
}


def means(name, seed, until=UNTIL):
    """Run a model, and return its mean wait for each kind of agent."""
    model = getattr(waiting, name)(rng=seed)
    model.run_until(until)
    visits = model.visits | {ALL: [wait[:2] for wait in model.queue.waits]}
    return [mean(visits[kind]) for kind in EXACT[name]]


def mean(visits):
    """Return the mean time that the visits took, without the start of the run."""
    return statistics.mean(time for arrival, time in visits if arrival > START)


def hospital(queue, seed):
    """Return the mean waits of urgent and other patients, and how many still wait."""
    model = waiting.Hospital(queue=getattr(waiting, queue), rng=seed)
    model.run_until(UNTIL)
    return mean(model.visits[1, 2]), mean(model.visits[0, 1]), len(model.queue)


def with_error(numbers):
    """Return the mean and its standard error."""
    return statistics.mean(numbers), statistics.stdev(numbers) / len(numbers) ** 0.5


def stuck(same_order, seed, until=1000):
    """Return when each patient of the clinic with two queues was treated."""
    model = waiting.StuckClinic(same_order, rng=seed)
    model.run_until(until)
    return [round(time, 1) for time in model.treated]


def main():
    """Run everything, and write down the results."""
    results = {}
    with ProcessPoolExecutor(6) as pool:
        jobs = {
            name: [pool.submit(means, name, seed) for seed in range(RUNS)]
            for name in EXACT
        }
        hospitals = {
            queue: [pool.submit(hospital, queue, seed) for seed in range(RUNS)]
            for queue in ("StrictQueue", "PassingQueue", "Queue")
        }
        clinics = {
            order: [pool.submit(stuck, order, seed) for seed in range(20)]
            for order in (False, True)
        }
        for name, runs in jobs.items():
            kinds = zip(EXACT[name].values(), zip(*(run.result() for run in runs)))
            results[name] = [
                dict(zip(("exact", "mean", "error"), (right, *with_error(found))))
                for right, found in kinds
            ]
            for kind in results[name]:
                off = (kind["mean"] - kind["exact"]) / kind["error"]
                print(
                    f"{name:12} exact {kind['exact']:.3f}  runs {kind['mean']:.3f}"
                    f" ± {kind['error']:.3f}  {off:+.1f}"
                )
        for queue, runs in hospitals.items():
            found = zip(*(run.result() for run in runs))
            results[queue] = [with_error(numbers) for numbers in found]
            print(f"{queue:12}", *(f"{m:.2f} ± {e:.2f}" for m, e in results[queue]))
        mixed, same = ([run.result() for run in clinics[o]] for o in (False, True))
    print("mixed order, last patient treated at", sorted(run[-1] for run in mixed))
    print("same order, last patient treated at", sorted(run[-1] for run in same))
    results["mixed order"], results["same order"] = mixed, same[:1]
    with open("results.json", "w") as file:
        json.dump(results, file)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
