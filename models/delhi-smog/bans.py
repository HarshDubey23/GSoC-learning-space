"""Do the bans on building work lower the smog of Delhi? Four winters with 16 bans.

A ban starts on a bad day, so days with a ban are worse anyway. So this compares Delhi with 26
cities outside the region, which had no ban. Then it pretends that these cities had bans too,
which take away a share of the smog that I choose. That shows what the comparison says when the
answer is known. Needs internet (22 MB) and takes about a minute.
"""

import random
from datetime import date
from math import exp, log
from multiprocessing import Pool

import numpy as np
import pandas as pd

from model import AQI, MEMORY, PM25, REAL_BANS

URL = (
    "https://raw.githubusercontent.com/urbanemissions-info/AQI_bulletins/"
    "7795b59c3db79045fe36e52494a95c52713863a3/data/Processed/"
    "AllIndiaBulletinsMaster2026_openrefined.csv"
)
BANS = [  # when Stage III started and was lifted
    (date(2022, 10, 29), date(2022, 11, 14)),
    (date(2022, 12, 4), date(2022, 12, 7)),
    (date(2022, 12, 30), date(2023, 1, 4)),
    (date(2023, 1, 6), date(2023, 1, 15)),
    (date(2023, 11, 2), date(2023, 11, 28)),
    (date(2023, 12, 22), date(2024, 1, 1)),
    (date(2024, 1, 14), date(2024, 1, 18)),
    (date(2024, 11, 15), date(2024, 12, 5)),
    (date(2024, 12, 16), date(2024, 12, 27)),
    (date(2025, 1, 3), date(2025, 1, 5)),
    (date(2025, 1, 9), date(2025, 1, 12)),
    (date(2025, 1, 15), date(2025, 1, 17)),
    (date(2025, 1, 29), date(2025, 2, 3)),
    *REAL_BANS,
]
# fmt: off
CITIES = [
    "Chandigarh", "Ludhiana", "Mandi Gobindgarh", "Jalandhar", "Amritsar", "Patiala",
    "Khanna", "Rupnagar", "Bathinda", "Agra", "Lucknow", "Kanpur", "Moradabad", "Bareilly",
    "Firozabad", "Vrindavan", "Gwalior", "Jaipur", "Baddi", "Patna", "Gorakhpur", "Prayagraj",
    "Varanasi", "Hajipur", "Muzaffarpur", "Kota",
]
# fmt: on
TRIES = 10  # for each city

# How much the pretended bans know about tomorrow, because the real ones also use a forecast. The
# smog of Delhi was 4% lower the day after a start and 6% lower after an end. Here it is about 1%
# lower for both with 0.3, but 16% lower and 13% higher with 0.
FORECAST = 0.3


def read_smog(source=URL):
    """log(PM2.5) of Delhi and the 26 cities, a row for each day from October to February."""
    table = pd.read_csv(source, usecols=["date", "city", "aqi"], parse_dates=["date"])
    table = table[table.city.isin(["Delhi", *CITIES])].drop_duplicates(["date", "city"])
    aqi = table.pivot(index="date", columns="city", values="aqi")
    aqi = aqi.reindex(pd.date_range("2022-10-01", "2026-02-28"))
    aqi[aqi.index.month.isin(range(3, 10))] = np.nan
    return np.log(aqi.apply(lambda city: np.interp(city, AQI, PM25)))


def compare(smog, others, ban, **more):
    """The extra smog on days with a ban, after the day before, the other cities and `more`."""
    winter = smog.index.year - (smog.index.month < 6)
    level = others - others.groupby(winter).transform("mean")
    season = ((smog.index - pd.to_datetime(winter.astype(str) + "-10-01")).days) / 151 * np.pi
    x = pd.DataFrame({"ban": ban, "before": smog.shift(1), "others": level.mean(axis=1)})
    x["others before"] = x["others"].shift(1)
    x["sin"], x["cos"] = np.sin(season), np.cos(season)
    x = x.assign(**more)
    for year in winter.unique():
        x[year] = (winter == year) * 1.0
    good = x.notna().all(axis=1) & smog.notna()
    return np.linalg.lstsq(x[good].to_numpy(float), smog[good].to_numpy(), rcond=None)[0][0]


def real_bans(days, bans=BANS):
    """1 for a day with a ban. The AQI of a day ends at 4 pm, and a ban ends in the evening."""
    return sum(((days > pd.Timestamp(a)) & (days <= pd.Timestamp(z))) * 1.0 for a, z in bans)


def pretend(smog, delhi, effect, luck, real=BANS):
    """The smog of a city if it had bans that take away `effect` of it when they last."""
    known, levels = delhi.dropna(), smog.dropna()

    def limit(which):
        """A level as unusual for this city as one of the real starts or ends was for Delhi."""
        level = np.nan
        while np.isnan(level):
            level = delhi[pd.Timestamp(luck.choice(real)[which])]
        return levels.quantile((known <= level).mean())

    delay, ban, works, until = luck.choice([0, MEMORY]), False, 0.0, limit(0)
    days, bans = smog.to_numpy().copy(), np.zeros(len(smog))
    tomorrow = np.append(days[1:], np.nan)
    for n, today in enumerate(days):
        if smog.index[n].month == 10 and smog.index[n].day == 1:
            ban, works = False, 0.0
        if np.isnan(today):
            continue
        bans[n] = ban
        works = delay * works + (1 - delay) * ban
        change = works * log(1 - effect)
        days[n] = today + change
        ahead = today if np.isnan(tomorrow[n]) else tomorrow[n]
        seen = (1 - FORECAST) * today + FORECAST * ahead + change
        if (ban and seen <= until) or (not ban and seen >= until):
            ban = not ban
            until = limit(1 if ban else 0)
    return pd.Series(days, smog.index), bans


def tries(job):
    smog, city, effect = job
    others = smog[[name for name in CITIES if name != city]]
    luck = random.Random(f"{city} {effect}")
    found = []
    for _ in range(TRIES):
        new, bans = pretend(smog[city], smog.Delhi, effect, luck)
        found.append(compare(new, others, bans))
    return found


def main():
    smog = read_smog()
    delhi = compare(smog.Delhi, smog[CITIES], real_bans(smog.index))
    print(f"Delhi, on days with a ban: {exp(delhi) - 1:+.1%} PM2.5")
    print("The 26 cities, if a ban that lasts takes away this share of the smog:")
    with Pool(4) as pool:
        for effect in (0, 0.1, 0.2, 0.3):
            found = np.array(pool.map(tries, [(smog, city, effect) for city in CITIES]))
            print(
                f"{effect:4.0%}: {exp(found.mean()) - 1:+.1%} on average, "
                f"as high as Delhi in {(found >= delhi).mean():.0%} of the tries"
            )


if __name__ == "__main__":
    main()
