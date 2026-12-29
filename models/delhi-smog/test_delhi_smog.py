import copy
import random
from datetime import date, timedelta

import numpy as np
import pytest

from model import (
    DAYS,
    END,
    MEMORY,
    NOISE,
    START,
    WEATHER,
    Delhi,
    SmogScenario,
    savings_from_survey,
    weather_of,
)
from study import SPLIT, go_on, until_split

FOUR = [("never", 5), ("never", 5), ("never", 6), ("above 350, until 300", 5)]


def state(city):
    return city.today, city.aqi, city.ban_days, [worker.money for worker in city.agents]


def test_last_winter_is_the_real_one():
    city = Delhi(SmogScenario(workers=1, rng=1))
    city.run_until((END - START).days)
    assert city.today == END
    assert city.aqi == DAYS[END]
    assert city.ban_days == 15 + 20 + 6
    assert city.severe_days == 10


def test_a_ban_counts_until_the_evening_it_is_lifted():
    city = Delhi(SmogScenario(workers=1, rng=1))
    bans = {}
    while city.today < END:
        city.run_for(1)
        bans[city.today] = city.ban
    start, lifted = date(2025, 11, 11), date(2025, 11, 26)
    assert not bans[start] and bans[start + timedelta(days=1)]
    assert bans[lifted] and not bans[lifted + timedelta(days=1)]


def test_savings_are_those_of_the_survey():
    luck = random.Random(1)
    days = np.array([savings_from_survey(luck) for _ in range(20_000)])
    assert np.mean(days <= 7) == pytest.approx(0.66, abs=0.01)
    assert np.mean(days <= 30) == pytest.approx(0.66 + 0.22, abs=0.01)


def pm25_after(days, ban, **settings):
    """PM2.5 after some days of the same weather."""
    city = Delhi(SmogScenario(workers=1, rng=1, **settings))
    city.follow_until = START
    city.future = dict.fromkeys(weather_of(2024), 1.6)
    city.start_above, city.stop_at = (0, 0) if ban else (999, 999)
    city.run_for(days)
    return city.pm25


@pytest.mark.parametrize("delay", [0, MEMORY])
@pytest.mark.parametrize("effect", [0.0, 0.1, 0.2])
def test_a_ban_that_stays_takes_away_its_share_of_the_smog(effect, delay):
    settings = {"effect": effect, "delay": delay}
    share = pm25_after(60, True, **settings) / pm25_after(60, False, **settings)
    assert share == pytest.approx(1 - effect, rel=1e-6)


@pytest.mark.parametrize(("delay", "first_day"), [(0, 0.9), (MEMORY, 0.9**0.325)])
def test_the_delay_says_how_much_a_ban_does_on_its_first_day(delay, first_day):
    share = pm25_after(1, True, delay=delay) / pm25_after(1, False, delay=delay)
    assert share == pytest.approx(first_day)


def test_the_noise_is_added_to_the_weather():
    plain, noisy = weather_of(2024), weather_of(2024, random.Random(1))
    difference = [noisy[day] - plain[day] for day in plain]
    assert np.std(difference) == pytest.approx(NOISE, rel=0.2)
    assert plain[SPLIT] == WEATHER[SPLIT.replace(year=2024)]


def test_debts_grow_by_five_percent_in_a_month():
    city = Delhi(SmogScenario(workers=1, rng=1))
    (worker,) = city.agents
    worker.money = -100
    worker.live_a_day(0)
    assert worker.money == pytest.approx(-100 * (1 + 0.05 / 30) - 1)


def test_the_same_number_gives_every_rule_the_same_future():
    city = until_split(1)
    before = state(city)
    runs = [go_on(city, rule, number) for rule, number in FOUR]
    for run in runs:
        run.run_for(60)
    never, again, other, early = runs
    assert state(never) == state(again) != state(other)
    assert early.future == never.future != other.future
    assert early.severe_days <= never.severe_days
    assert early.ban_days > never.ban_days == 15
    assert state(city) == before


def test_running_again_from_the_start_gives_the_same_as_a_copy():
    first = until_split(1)
    go_on(first, "never", 3).run_for(60)
    ends = [go_on(city, "never", 5) for city in (first, until_split(1))]
    for city in ends:
        city.run_for(60)
    assert state(ends[0]) == state(ends[1])


def test_a_plain_copy_goes_on_like_the_original():
    city = until_split(1)
    city.future = weather_of(2024)
    new = copy.deepcopy(city)
    city.run_for(30)
    assert state(new) != state(city)
    new.run_for(30)
    assert state(new) == state(city)


def test_paying_everybody_changes_nobody_in_the_original():
    city = until_split(1)
    registered = [worker.registered for worker in city.agents]
    paid = go_on(city, "above 400, until 300, all paid", 5)
    assert all(worker.registered for worker in paid.agents)
    assert [worker.registered for worker in city.agents] == registered
