"""How much of the smog follows from the weather? Refits the `weather` column of days.csv.

For each day: log(PM2.5) = MEMORY * log(PM2.5 of the day before) + weather + noise. The fit uses
the winters of 2021-22 to 2024-25, and is tested on 2025-26. Needs internet for the weather.
"""

import csv
import json
import warnings
from datetime import date, timedelta
from pathlib import Path
from urllib.request import urlopen

import numpy as np

from model import AQI, DAYS, PM25, REAL_BANS, log_pm25

URL = (
    "https://archive-api.open-meteo.com/v1/archive?latitude=28.65&longitude=77.2"
    "&start_date={0}-10-01&end_date={1}-02-28&timezone=Asia%2FKolkata&hourly=wind_speed_10m,"
    "wind_direction_10m,boundary_layer_height,temperature_2m,relative_humidity_2m,precipitation"
)
WINTERS = range(2021, 2026)


def weather_terms(winter):
    """The weather of each day, from 16:00 to 16:00 like the AQI of that day."""
    with urlopen(URL.format(winter, winter + 1), timeout=60) as answer:
        hours = json.load(answer)["hourly"]
    wind, direction, height, temperature, humidity, rain = (
        np.array([np.nan if x is None else x for x in hours[key]], float)
        for key in URL.split("hourly=")[1].split(",")
    )
    terms = {}
    for n in range(1, len(wind) // 24):
        day = date(winter, 10, 1) + timedelta(days=n)
        part = slice(24 * n - 8, 24 * n + 16)
        season = n / 151 * np.pi
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # some hours have no height
            air = np.nanmean(height[part] * np.maximum(wind[part], 1) / 3.6)
        from_northwest = np.mean(np.cos(np.radians(direction[part] - 315)) * wind[part])
        terms[day] = [
            1,
            np.log(air),
            humidity[part].mean() / 100,
            min(rain[part].sum(), 10),
            temperature[part].mean() / 10,
            from_northwest / 10,
            np.sin(season),
            np.cos(season),
        ]
    return {day: x for day, x in terms.items() if np.isfinite(x).all()}


def smog(day):
    return log_pm25(DAYS[day])


def main():
    rows = {}
    for winter in WINTERS:
        for day, terms in weather_terms(winter).items():
            if day in DAYS and day - timedelta(days=1) in DAYS:
                rows[day] = terms
    earlier = [day for day in rows if day < date(2025, 10, 1)]
    x = np.array([[smog(day - timedelta(days=1)), *rows[day]] for day in earlier])
    y = np.array([smog(day) for day in earlier])
    fitted = np.linalg.lstsq(x, y, rcond=None)[0]
    print(f"{len(y)} days: MEMORY {fitted[0]:.3f}, NOISE {np.std(y - x @ fitted):.3f}")

    weather = {day: float(np.dot(terms, fitted[1:])) for day, terms in rows.items()}
    test = [day for day in rows if day > date(2025, 10, 1)]
    level, path = smog(test[0]), []
    for day in test:
        level = fitted[0] * level + weather[day]
        path.append(np.interp(np.exp(level), PM25, AQI))
    real = [DAYS[day] for day in test]
    usual = np.mean([DAYS[day] for day in earlier])
    print(f"2025-26 from the weather alone: correlation {np.corrcoef(path, real)[0, 1]:.2f},")
    print(f"mean error {np.mean(np.abs(np.subtract(path, real))):.0f} AQI points, and")
    print(f"{np.mean(np.abs(usual - np.array(real))):.0f} if you always guess the usual AQI")

    # Is there less smog on days with a ban than the weather explains?
    errors = {True: [], False: []}
    for day in test:
        expected = fitted[0] * smog(day - timedelta(days=1)) + weather[day]
        ban = any(first <= day < last for first, last in REAL_BANS)
        errors[ban].append(smog(day) - expected)
    for ban, part in errors.items():
        print(f"ban {ban}: {np.exp(np.mean(part)) - 1:+.1%} PM2.5 against the weather")

    with open(Path(__file__).parent / "days.csv", "w", encoding="utf8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["date", "aqi", "weather"])
        for day, aqi in DAYS.items():
            writer.writerow([day, aqi, round(weather[day], 4) if day in weather else ""])


if __name__ == "__main__":
    main()
