"""Run every seeded experiment and write one row per sale and per bidder.

    python experiments.py

Seeds 0..REPLICATIONS-1 are used for every configuration, so all mixes face the same
values (common random numbers). The output is deterministic: run it twice and the files
hold the same CSV text, which ``results/checksums.txt`` lets anyone check.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
from io import StringIO
from pathlib import Path

from model import SequentialDutchAuction

REPLICATIONS = 2000
RESULTS = Path(__file__).parent / "results"


def configurations() -> list[dict]:
    """The main grid (n = 10, k = 5, 0..10 myopic bidders), the all-truthful
    baseline, and two other market sizes as a robustness check."""
    configs = [dict(n=10, k=5, n_myopic=m, n_truthful=0) for m in range(11)]
    configs.append(dict(n=10, k=5, n_myopic=0, n_truthful=10))
    for n, k in ((6, 3), (20, 10)):
        configs += [dict(n=n, k=k, n_myopic=m, n_truthful=0) for m in (0, n // 2, n)]
    return configs


def run(config: dict, seed: int) -> SequentialDutchAuction:
    model = SequentialDutchAuction(
        n_bidders=config["n"],
        n_lots=config["k"],
        n_myopic=config["n_myopic"],
        n_truthful=config["n_truthful"],
        rng=seed,
    )
    model.run_to_end()
    return model


def first_round(row: dict) -> dict:
    """Drop the columns added later, so the checksums of the first round stand."""
    return {k: v for k, v in row.items() if k not in ("bid", "delay", "units")}


def write(path: Path, rows: list[dict]) -> str:
    """Write rows as gzipped CSV and return the sha256 of the CSV text.

    The hash is of the text, not the .gz file, because different zlib builds can
    compress the same text to different bytes.
    """
    text = StringIO()
    writer = csv.DictWriter(text, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    data = text.getvalue().encode()
    path.write_bytes(gzip.compress(data, mtime=0))
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    sales, bidders = [], []
    for config in configurations():
        for seed in range(REPLICATIONS):
            model = run(config, seed)
            key = {**config, "seed": seed}
            sales += [{**key, **first_round(row)} for row in model.sale_rows()]
            bidders += [{**key, **first_round(row)} for row in model.bidder_rows()]
        print("done", config)
    sums = {
        name: write(RESULTS / name, rows)
        for name, rows in (("sales.csv.gz", sales), ("bidders.csv.gz", bidders))
    }
    (RESULTS / "checksums.txt").write_text(
        "".join(f"{digest}  {name}\n" for name, digest in sums.items()), newline="\n"
    )
    print(sums)


if __name__ == "__main__":
    main()
