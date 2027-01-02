"""Compare the models at the end of waiting_design.py: python study_design.py."""

import math
import sys
from concurrent.futures import ProcessPoolExecutor

import design
import exact
import study
import waiting_design

RATE = 2.0  # patients per unit of time. On average, 2 of the 3 rooms are needed
CLINICS = {
    "doctors are places": ("Clinic", False),
    "somebody from the idle doctors": ("ClinicWithStaff", False),
    "the same, handed out at once": ("ClinicWithStaff", True),
    "first a room, then a doctor": ("ClinicRoomFirst", False),
    "first a doctor, then a room": ("ClinicDoctorFirst", False),
    "one request for either GPU": ("Gpus", False),
    "two requests, one cancelled": ("GpusTwoRequests", False),
    "two requests, none cancelled": ("GpusNotCancelled", False),
    "some jobs need two GPUs": ("LargeJobs", False),
    "the same, small ones may pass": ("LargeJobsPassing", False),
    "cars that share a station, in W": ("Charging", False),
    "the same, in kW": ("ChargingInKilowatts", False),
}

# For each model the kinds of waiting, and their exact mean
NEW = {
    "Bikes": dict(
        zip([("bike", 0), ("bike", 1), ("dock", 1)], exact.bikes(2.0, 0.75, 4, 6, 2))
    ),
    "Breakdowns": {"car": exact.breakdowns(1.5, 3, 10, 2)},
    "BreakdownsFinishFirst": {"car": math.nan},
    "Batches": {study.ALL: exact.batches(1.0, 4, 2.0)},
}


def new_means(name, seed):
    """Return the mean wait of each kind."""
    model = getattr(waiting_design, name)(rng=seed)
    model.run_until(study.UNTIL)
    visits = model.visits | {study.ALL: model.waits}
    return [study.mean(visits[kind]) for kind in NEW[name]]


def means(clinic, seed):
    """Return the mean waits of those who ask for two things, and for one."""
    name, design.AT_ONCE = CLINICS[clinic]
    clinic = getattr(waiting_design, name)
    if "Clinic" in name:
        clinic.rate = RATE
    model = clinic(rng=seed)
    model.run_until(study.UNTIL)
    return study.mean(model.visits[0, 2]), study.mean(model.visits[0, 1])


def main():
    """Run every model 60 times."""
    either, one = exact.gpus(waiting_design.Gpus.rate)
    print(f"{'exact, for the GPUs':32} {either:.2f} {one:.2f}")
    large = exact.large_jobs(waiting_design.LargeJobs.rate, 3)
    passing = exact.large_jobs(waiting_design.LargeJobs.rate, 3, passing=True)
    print(f"{'exact, for two GPUs':32} {large[0]:.2f} {large[1]:.2f}")
    print(f"{'the same, passing':32} {passing[0]:.2f} {passing[1]:.2f}")
    with ProcessPoolExecutor(6) as pool:
        jobs = {
            clinic: [pool.submit(means, clinic, seed) for seed in range(study.RUNS)]
            for clinic in CLINICS
        }
        new = {
            name: [pool.submit(new_means, name, seed) for seed in range(study.RUNS)]
            for name in NEW
        }
        for clinic, runs in jobs.items():
            found = [
                study.with_error(kind) for kind in zip(*(r.result() for r in runs))
            ]
            print(
                f"{clinic:32}", *(f"{mean:.2f} ± {error:.2f}" for mean, error in found)
            )
        for name, runs in new.items():
            found = zip(NEW[name].items(), zip(*(run.result() for run in runs)))
            for (kind, right), waits in found:
                mean, error = study.with_error(waits)
                print(f"{name:22} {kind!s:12} {right:.3f}  {mean:.3f} ± {error:.3f}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
