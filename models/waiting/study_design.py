"""Compare the clinics of waiting_design.py: python study_design.py takes a minute."""

import sys
from concurrent.futures import ProcessPoolExecutor

import design
import study
import waiting_design

RATE = 2.0  # patients per unit of time. On average, 2 of the 3 rooms are needed
CLINICS = {
    "doctors are places": ("Clinic", False),
    "somebody from the idle doctors": ("ClinicWithStaff", False),
    "the same, handed out at once": ("ClinicWithStaff", True),
    "first a room, then a doctor": ("ClinicRoomFirst", False),
}


def means(clinic, seed):
    """Return the mean waits of patients who need both, and who only need a room."""
    name, design.AT_ONCE = CLINICS[clinic]
    clinic = getattr(waiting_design, name)
    clinic.rate = RATE
    model = clinic(rng=seed)
    model.run_until(study.UNTIL)
    return study.mean(model.visits[0, 2]), study.mean(model.visits[0, 1])


def main():
    """Run every clinic 60 times."""
    with ProcessPoolExecutor(6) as pool:
        jobs = {
            clinic: [pool.submit(means, clinic, seed) for seed in range(study.RUNS)]
            for clinic in CLINICS
        }
        for clinic, runs in jobs.items():
            found = [
                study.with_error(kind) for kind in zip(*(r.result() for r in runs))
            ]
            print(
                f"{clinic:32}", *(f"{mean:.2f} ± {error:.2f}" for mean, error in found)
            )


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
