"""Do the bans on building work lower the coarse dust? The same comparison as in bans.py.

Dust from building is mostly coarser than PM2.5, so this looks at PM10 without its PM2.5. The
weather that keeps smog in a city keeps this dust there as well. So it compares days with the
same PM2.5. There are hourly numbers for winter 2025-26 and autumn 2026, with four bans.

`python dust.py download` makes dust.csv again. It reads 20,000 small files.
"""

import csv
import gzip
import io
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from math import exp, log
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import numpy as np
import pandas as pd

from bans import compare, pretend, real_bans
from model import REAL_BANS

HERE = Path(__file__).parent
URL = "https://openaq-data-archive.s3.amazonaws.com/records/csv.gz/locationid={}/year={:%Y}/month={:%m}/location-{}-{:%Y%m%d}.csv.gz"
BANS = [*REAL_BANS, (date(2026, 11, 6), date(2026, 11, 17))]
DAYS = pd.date_range("2025-10-01", "2026-11-30")
WINTERS = [("2025-10-01", "2026-02-28"), ("2026-10-01", "2026-12-01")]
TRIES = 10  # for each town


def read_file(job):
    """The hours of one station on one day: station, hour, coarse dust and PM2.5."""
    station, day = job
    for _ in range(3):
        try:
            with urlopen(URL.format(station, day, day, station, day), timeout=30) as answer:
                text = gzip.decompress(answer.read()).decode()
            break
        except HTTPError:
            return []  # nothing was measured on this day
        except OSError:
            continue
    else:
        raise ConnectionError(f"station {station}, {day:%Y-%m-%d}")
    hours = {}
    for row in csv.DictReader(io.StringIO(text)):
        if row["parameter"] in ("pm10", "pm25") and float(row["value"]) > 0:
            hour = hours.setdefault(row["datetime"][:13], {"pm10": [], "pm25": []})
            hour[row["parameter"]].append(float(row["value"]))
    rows = []
    for hour, found in hours.items():
        if found["pm10"] and found["pm25"]:
            pm10, pm25 = np.median(found["pm10"]), np.median(found["pm25"])
            if 2 < pm25 < pm10 <= 1000:
                rows.append((station, hour, pm10 - pm25, pm25))
    return rows


def download():
    """Write dust.csv: a row for each place and day, from 16:00 to 16:00 like the AQI."""
    stations = pd.read_csv(HERE / "stations.csv", index_col="id")
    days = [day for first, last in WINTERS for day in pd.date_range(first, last)]
    with ThreadPoolExecutor(48) as pool:
        files = pool.map(
            read_file, [(station, day) for station in stations.index for day in days]
        )
        hours = pd.DataFrame(
            [row for rows in files for row in rows], columns=["id", "hour", "coarse", "pm25"]
        )
    hours["date"] = (pd.to_datetime(hours["hour"]) + pd.Timedelta(hours=8)).dt.normalize()
    each = hours.groupby(["id", "date"])[["coarse", "pm25"]]
    each = np.log(each.mean()[each.size() >= 14]).reset_index()
    each["place"] = each["id"].map(stations["place"])
    each["winter"] = each["date"] > "2026-06-01"
    # A station that misses a day would change the mean of its place. So take the mean of how
    # much each station differs from its own mean, and add the mean of the place.
    values = ["coarse", "pm25"]
    own = each.groupby(["id", "winter"])[values].transform("mean")
    each[values] += each.groupby(["place", "winter"])[values].transform("mean") - own
    table = np.exp(each.groupby(["place", "date"])[values].mean()).round(1)
    table.to_csv(HERE / "dust.csv", lineterminator="\n")


def read_dust():
    """log(coarse dust) and log(PM2.5), a row for each day and a column for each place."""
    table = pd.read_csv(HERE / "dust.csv", parse_dates=["date"])
    table = np.log(table.pivot(index="date", columns="place").reindex(DAYS))
    return table["coarse"], table["pm25"]


def extra_dust(place, others, coarse, fine, ban):
    """The extra coarse dust of a place on days with a ban, at the same PM2.5."""
    return compare(
        coarse[place],
        coarse[others],
        ban,
        fine=fine[place],
        fine_before=fine[place].shift(1),
        fine_others=fine[others].mean(axis=1),
    )


def main():
    coarse, fine = read_dust()
    towns = [place for place in coarse if place != "Delhi"]
    delhi = extra_dust("Delhi", towns, coarse, fine, real_bans(DAYS, BANS))
    print(f"In and near Delhi, on days with a ban: {exp(delhi) - 1:+.1%} coarse dust")
    print(f"The {len(towns)} towns, if a ban takes away this share of the coarse dust:")
    for effect in (0, 0.1, 0.2, 0.3):
        found = []
        for town in towns:
            others = [name for name in towns if name != town]
            luck = random.Random(f"{town} {effect}")
            for _ in range(TRIES):
                _, ban = pretend(fine[town], fine["Delhi"], 0, luck, BANS)
                new = coarse.assign(**{town: coarse[town] + ban * log(1 - effect)})
                found.append(extra_dust(town, others, new, fine, ban))
        found = np.array(found)
        print(
            f"{effect:4.0%}: {exp(found.mean()) - 1:+.1%} on average, "
            f"as high as Delhi in {(found >= delhi).mean():.0%} of the tries"
        )


if __name__ == "__main__":
    if sys.argv[1:] == ["download"]:
        download()
    main()
