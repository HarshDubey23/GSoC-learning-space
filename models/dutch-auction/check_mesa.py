"""Do the three models still give the same results on another version of Mesa?

    python check_mesa.py main 5045 5018 ../mesa

A number is a pull request to mesa/mesa, a word is a branch or commit there, and
anything with a slash or a dot is a folder with Mesa in it. Each one runs the tests of
the three models, and then times one auction lot with 4,000 bidders. The tests of the
auction compare its clock with ledgers worked out without Mesa.
"""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).parent
MODELS = {
    "Auction": "tests",
    "Rare events": "../rare-events",
    "City trees": "../city-trees",
}


def timed() -> float:
    """Seconds to sell one lot to 4,000 bidders, on a clock that slows down."""
    from model import SequentialDutchAuction

    best = float("inf")
    for seed in range(3):
        start = time.perf_counter()
        SequentialDutchAuction(
            n_bidders=4000, n_lots=1, slow_from=0.9999, slow_speed=0.01, rng=seed
        ).run_to_end()
        best = min(best, time.perf_counter() - start)
    return best


def fetch(name: str, folder: str) -> str:
    if "/" in name or "\\" in name or "." in name:
        return str(Path(name).resolve())
    ref = f"refs/pull/{name}/head" if name.isdigit() else name
    target = Path(folder) / name
    source = f"mesa @ git+https://github.com/mesa/mesa@{ref}"
    pip = [sys.executable, "-m", "pip", "install", "-q", "--no-deps", "--target"]
    subprocess.run([*pip, str(target), source], check=True)
    return str(target)


def check(path: str) -> str:
    env = {**os.environ, "PYTHONPATH": path, "PYTHONWARNINGS": "ignore"}

    def python(*args):
        return subprocess.run(
            [sys.executable, *args],
            cwd=HERE,
            env=env,
            capture_output=True,
            text=True,
            check=False,  # a failing version is a row in the table
        )

    def tests(folder):
        # One at a time, because two of the models have a model.py
        last = python("-m", "pytest", "-q", folder).stdout.strip().splitlines()[-1]
        return last.split(" in ")[0]

    speed = python(__file__, "--timed").stdout.strip() or "| | |"
    return f"{' | '.join(map(tests, MODELS.values()))} {speed}"


if __name__ == "__main__":
    if sys.argv[1:] == ["--timed"]:
        from clocks import API

        print(f"| {API} | {timed():.3f} s |")
    else:
        print(f"| Mesa | {' | '.join(MODELS)} | Clock | One lot, 4,000 bidders |")
        print("|---" * (len(MODELS) + 3) + "|")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            for name in sys.argv[1:] or ["main"]:
                print(f"| {name} | {check(fetch(name, folder))}", flush=True)
