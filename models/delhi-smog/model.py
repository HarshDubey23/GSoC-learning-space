"""In bad smog, most building work in Delhi has to stop. When should such a ban start and end?"""

import csv
from datetime import date, timedelta
from math import exp, log
from pathlib import Path

import numpy as np
from mesa import Agent, Model
from mesa.experimental.scenarios import Scenario

DAYS = {}  # the official AQI of each day
WEATHER = {}  # how much the weather of that day adds to the smog, see fit.py
with open(Path(__file__).parent / "days.csv", encoding="utf8") as file:
    for row in csv.DictReader(file):
        DAYS[date.fromisoformat(row["date"])] = int(row["aqi"])
        if row["weather"]:
            WEATHER[date.fromisoformat(row["date"])] = float(row["weather"])

# When Stage III started and was lifted in the winter of 2025-26. The AQI of a day is about the 24
# hours until 4 pm. So the first day mostly had no ban, and the last day, until the evening, had.
REAL_BANS = [
    (date(2025, 11, 11), date(2025, 11, 26)),
    (date(2025, 12, 13), date(2026, 1, 2)),
    (date(2026, 1, 16), date(2026, 1, 22)),
]

START, END = date(2025, 10, 15), date(2026, 2, 20)

MEMORY = 0.675  # how much the smog of today counts for tomorrow
NOISE = 0.221  # what the weather doesn't explain

# The official table between PM2.5 (24 hours, in ug/m3) and the AQI
PM25 = [0, 30, 60, 90, 120, 250, 380]
AQI = [0, 50, 100, 200, 300, 400, 500]


def log_pm25(aqi):
    return log(np.interp(aqi, AQI, PM25))


class SmogScenario(Scenario):
    """One winter. Money is counted in days of what a worker's family spends."""

    workers: int = 100
    effect: float = 0.1  # share of the smog that a ban takes away in the end
    delay: float = MEMORY  # share of that still missing after a day, 0 is no delay
    savings: float = 3.0  # times what the survey says, see `savings_from_survey`
    wage: float = 1.35  # for one day of work
    work: float = 0.87  # chance of work on a normal day, 26 of 30 days
    work_in_ban: float = 0.35  # chance of work during a ban
    interest: float = 0.05  # on debts, per month
    registered: float = 0.2  # share of the workers that the city pays during a ban
    pay: float = 0.88  # what they get for each day, as a share of the wage


def weather_of(winter, noise=None, shift=0):
    """The weather of an earlier winter, on the days of this one."""
    future = {}
    for n in range((END - START).days + 1):
        day = START + timedelta(days=n)
        there = date(winter + day.year - 2025, day.month, day.day) + timedelta(days=shift)
        while there not in WEATHER:  # a few days are missing
            there -= timedelta(days=1)
        future[day] = WEATHER[there] + (noise.gauss(0, NOISE) if noise else 0)
    return future


def savings_from_survey(random):
    """For how many days a family can live without work.

    In a survey of 3,196 construction workers, 66% said not more than a week and 22% a month.
    This curve has 66% below 7 days and 88% below 30 days.
    """
    return random.lognormvariate(1.16, 1.91)


class Worker(Agent):
    """Somebody who works at building sites and is paid by the day."""

    def __init__(self, model, money, registered):
        super().__init__(model)
        self.money = money  # below zero is a debt
        self.registered = registered

    def live_a_day(self, chance_of_work):
        if self.money < 0:
            self.money *= 1 + self.model.scenario.interest / 30
        self.money -= 1
        if self.random.random() < chance_of_work:
            self.money += self.model.scenario.wage
        if self.model.ban and self.registered:
            self.money += self.model.scenario.pay * self.model.scenario.wage


class Delhi(Model):
    """The smog and the workers, one step is one day.

    Until `follow_until` the smog and the bans are the real ones. After that the smog follows
    from the weather. A ban starts above `start_above` and ends at `stop_at` or lower.
    """

    def __init__(self, scenario=None):
        super().__init__(scenario=scenario or SmogScenario())
        self.today = START
        self.follow_until = END
        self.real_bans = REAL_BANS
        self.start_above = 400
        self.stop_at = 300
        self.future = {}  # the weather of the days after `follow_until`
        self.aqi = DAYS[self.today]
        self.smog = log_pm25(self.aqi)  # without what a ban takes away
        self.ban = False
        self.ban_works = 0.0  # share of its effect that a ban has by now
        self.ban_days = 0
        self.severe_days = 0
        for _ in range(self.scenario.workers):
            Worker(
                self,
                money=savings_from_survey(self.random) * self.scenario.savings,
                registered=self.random.random() < self.scenario.registered,
            )

    def step(self):
        self.today += timedelta(days=1)
        if self.today <= self.follow_until:
            self.aqi = DAYS[self.today]
            self.smog = log_pm25(self.aqi)
            self.ban = any(first < self.today <= last for first, last in self.real_bans)
        else:
            # The city decides in the evening, with the AQI of that day
            self.ban = self.aqi > (self.stop_at if self.ban else self.start_above)
            self.next_smog()
        self.ban_days += self.ban
        self.severe_days += self.aqi > 400
        scenario = self.scenario
        self.agents.do("live_a_day", scenario.work_in_ban if self.ban else scenario.work)

    def next_smog(self):
        scenario = self.scenario
        self.smog = MEMORY * self.smog + self.future[self.today]
        self.ban_works = scenario.delay * self.ban_works + (1 - scenario.delay) * self.ban
        self.pm25 = exp(self.smog + self.ban_works * log(1 - scenario.effect))
        self.aqi = float(np.interp(self.pm25, PM25, AQI))

    @property
    def in_debt(self):
        """Share of the workers that owe money."""
        return sum(worker.money < 0 for worker in self.agents) / len(self.agents)
