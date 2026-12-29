import copy
import random
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from bans import compare, pretend, real_bans
from dust import BANS, extra_dust, read_dust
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
from pathways import RULE, finish, pathways
from study import SPLIT, go_on, guess, until_split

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


def smog_like(seed):
    """Four winters of made-up smog in Delhi and three cities that share its weather."""
    luck = np.random.default_rng(seed)
    days = pd.date_range("2022-10-01", "2026-02-28")
    weather = luck.normal(size=len(days))
    cities = {}
    for city in ("Delhi", "a", "b", "c"):
        level, cities[city] = 5.0, []
        for today in weather:
            level = 2.5 + 0.5 * level + 0.2 * today + 0.1 * luck.normal()
            cities[city].append(level)
    smog = pd.DataFrame(cities, days)
    smog[days.month.isin(range(3, 10))] = np.nan
    return smog


def test_a_pretended_ban_that_does_nothing_leaves_the_smog_alone():
    smog = smog_like(1)
    same, bans = pretend(smog.a, smog.Delhi, 0, random.Random(1))
    less, _ = pretend(smog.a, smog.Delhi, 0.2, random.Random(1))
    pd.testing.assert_series_equal(same, smog.a, check_names=False)
    assert 50 < bans.sum() < 400
    assert np.nanmin(less - smog.a) == pytest.approx(np.log(0.8), abs=0.01)
    assert np.nanmax(less - smog.a) == 0


def test_the_comparison_finds_what_a_ban_takes_away():
    smog = smog_like(2)
    ban = real_bans(smog.index)
    assert ban.sum() == 157
    others = smog[["a", "b", "c"]]
    # A ban takes away 10% on its first day, and half of that is still there a day later
    gone, level = [], 0.0
    for on in ban:
        level = 0.5 * level + np.log(0.9) * on
        gone.append(level)
    assert compare(smog.Delhi, others, ban) == pytest.approx(0, abs=0.03)
    assert compare(smog.Delhi + gone, others, ban) == pytest.approx(np.log(0.9), abs=0.03)


def test_the_comparison_finds_a_loss_of_coarse_dust_only():
    """With the real numbers, and a loss that I add to them."""
    coarse, fine = read_dust()
    towns = [place for place in coarse if place != "Delhi"]
    ban = real_bans(coarse.index, BANS)
    assert len(towns) == 28
    assert ban[coarse["Delhi"].notna()].sum() == 48
    before = extra_dust("Delhi", towns, coarse, fine, ban)
    less = coarse.assign(Delhi=coarse["Delhi"] + ban * np.log(0.8))
    # Some of the loss of a day is in the day before, which the comparison takes into account
    assert np.log(0.8) < extra_dust("Delhi", towns, less, fine, ban) - before < np.log(0.9)
    # If all of the smog changes by the same share, that isn't an effect on the dust alone
    both = extra_dust(
        "Delhi", towns, less, fine.assign(Delhi=fine["Delhi"] + ban * np.log(0.8)), ban
    )
    assert abs(both - before) < 0.05


def test_a_split_in_the_middle_is_the_same_as_running_again():
    split, plans = pathways(0)
    assert split > SPLIT
    again = go_on(until_split(0, **guess(0)), RULE, 0)
    again.run_for((split - SPLIT).days - 1)
    assert again.in_debt < 0.2
    again.run_for(1)
    assert again.in_debt >= 0.2
    assert finish(again, pay=True) == plans["once 20% are in debt"]
    assert plans["once 20% are in debt"][0] < plans["never"][0]
    assert 0 < plans["once 20% are in debt"][1] < plans["from 12 December"][1]


def test_nobody_is_paid_when_few_are_in_debt():
    split, plans = pathways(3)
    assert split is None
    assert plans["once 20% are in debt"] == plans["never"]
    assert plans["never"][1] == 0 < plans["from 12 December"][1]
