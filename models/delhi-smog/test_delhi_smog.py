import copy
import random
from math import exp, log

import numpy as np
import pytest

from model import (
    AQI,
    DAYS,
    END,
    NOISE,
    PM25,
    START,
    WEATHER,
    Delhi,
    SmogScenario,
    savings_from_survey,
    weather_of,
)
from study import SPLIT, go_on, until_split


def state(city):
    return city.today, city.aqi, city.ban_days, [worker.money for worker in city.agents]


def test_last_winter_is_the_real_one():
    city = Delhi(SmogScenario(workers=1, rng=1))
    city.run_until((END - START).days)
    assert city.today == END
    assert city.aqi == DAYS[END]
    assert city.ban_days == 15 + 20 + 6
    assert city.severe_days == 10


def test_savings_are_those_of_the_survey():
    luck = random.Random(1)
    days = np.array([savings_from_survey(luck) for _ in range(20_000)])
    assert np.mean(days <= 7) == pytest.approx(0.66, abs=0.01)
    assert np.mean(days <= 30) == pytest.approx(0.66 + 0.22, abs=0.01)


@pytest.mark.parametrize("effect", [0.0, 0.1, 0.2])
def test_a_ban_that_stays_takes_away_its_share_of_the_smog(effect):
    smog = []
    for start_above in (0, 999):
        city = Delhi(SmogScenario(workers=1, effect=effect, rng=1))
        city.follow_until = START
        city.future = dict.fromkeys(weather_of(2024), 1.6)
        city.start_above, city.stop_at = start_above, 0
        city.run_for(60)
        smog.append(np.interp(city.aqi, AQI, PM25))
    assert smog[0] / smog[1] == pytest.approx(1 - effect, rel=1e-6)


def test_on_the_first_day_a_ban_does_a_third_of_that():
    aqi = {}
    for ban in (True, False):
        city = Delhi(SmogScenario(workers=1, rng=1))
        city.today, city.aqi, city.ban = SPLIT, 380, ban
        city.future = {SPLIT: 1.6}
        aqi[ban] = log(np.interp(city.next_aqi(), AQI, PM25))
    assert exp(aqi[True] - aqi[False]) == pytest.approx(0.9**0.325)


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
    first, _ = go_on(city, "no ban", 5)
    again, _ = go_on(city, "no ban", 5)
    other, _ = go_on(city, "no ban", 6)
    ban, _ = go_on(city, "above 350, until 300", 5)
    assert state(first) == state(again) != state(other)
    assert ban.future == first.future != other.future
    assert ban.severe_days <= first.severe_days
    assert state(city) == before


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
    paid, _ = go_on(city, "above 400, until 300, all paid", 5)
    assert all(worker.registered for worker in paid.agents)
    assert [worker.registered for worker in city.agents] == registered
