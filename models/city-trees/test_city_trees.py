import pytest
import solara

from model import City, CityScenario

ALL_RULES = [(False, False), (False, True), (True, False), (True, True)]


def run(**kwargs):
    city = City(CityScenario(**kwargs))
    city.run_until(city.scenario.hours)
    return city


def test_a_tree_dies_when_its_water_is_gone():
    # The truck is too slow to matter
    city = City(CityScenario(trees=1, speed=0.001, rng=3))
    tree = city.trees[0]
    dies_at = tree.water / tree.cell.heat
    city.run_until(dies_at - 1e-6)
    assert tree.status == "waiting"
    assert tree.water == pytest.approx(0, abs=1e-5)
    city.run_until(dies_at + 1e-6)
    assert tree.status == "dead"


@pytest.mark.parametrize("seed", range(20))
def test_one_tree_is_saved_if_the_truck_gets_there_in_time(seed):
    scenario = {"trees": 1, "trucks": 1, "speed": 0.5, "rng": seed}
    tree = City(CityScenario(**scenario)).trees[0]
    x, y = tree.cell.coordinate
    in_time = (x + y) / 0.5 + 0.5 < tree.water / tree.cell.heat
    assert run(**scenario).saved == in_time


def most_that_can_be_saved(deadlines, hours):
    """Moore's algorithm: the fewest late jobs on one machine, equal job times."""
    planned = 0
    for deadline in sorted(deadlines):
        if (planned + 1) * hours < deadline:
            planned += 1
    return planned


@pytest.mark.parametrize("trees", [20, 100, 200])
@pytest.mark.parametrize("seed", range(10))
def test_first_to_die_is_the_best_rule_without_driving(trees, seed):
    scenario = {"trees": trees, "trucks": 1, "speed": 1e9, "rng": seed}
    deadlines = [t.time_left for t in City(CityScenario(**scenario)).trees]
    best = most_that_can_be_saved(deadlines, 0.5)
    assert run(**scenario, first_to_die=True, skip_lost=True).saved == best
    assert run(**scenario).saved <= best


def test_the_truck_turns_around_when_its_tree_dies():
    city = City(CityScenario(trees=2, trucks=1, speed=1, first_to_die=True, rng=1))
    truck = city.trucks[0]
    first, second = sorted(city.trees, key=lambda tree: tree.time_left)
    city.run_until(1.5)
    assert truck.tree is first
    first.water = 0.1
    city.run_until(3.5)
    assert first.status == "dead"
    assert (truck.tree, truck.too_late) == (second, 1)


@pytest.mark.parametrize("trucks", [1, 3])
@pytest.mark.parametrize(("first_to_die", "skip_lost"), ALL_RULES)
def test_every_tree_ends_up_saved_or_dead(first_to_die, skip_lost, trucks):
    city = run(
        trees=90, trucks=trucks, first_to_die=first_to_die, skip_lost=skip_lost, rng=1
    )
    assert city.saved + city.dead == 90
    if skip_lost:
        assert sum(truck.too_late for truck in city.trucks) == 0
    last = city.recorder.get_table_dataframe("trees").iloc[-1]
    assert (last.saved, last.dead) == (city.saved, city.dead)


@pytest.mark.parametrize("first_to_die", [False, True])
def test_without_a_radio_trucks_from_one_depot_do_the_work_of_one(first_to_die):
    scenario = {"trees": 150, "first_to_die": first_to_die, "skip_lost": True, "rng": 2}
    alone = City(CityScenario(**scenario, trucks=1))
    convoy = City(CityScenario(**scenario, trucks=4, radio=-1))
    for hour in range(1, 101):
        alone.run_until(hour)
        convoy.run_until(hour)
        places = {truck.cell.coordinate for truck in alone.trucks + convoy.trucks}
        assert len(places) == 1
        assert [t.status for t in convoy.trees] == [t.status for t in alone.trees]


@pytest.mark.parametrize("one_depot", [False, True])
@pytest.mark.parametrize("first_to_die", [False, True])
def test_trucks_that_can_talk_never_go_to_the_same_tree(first_to_die, one_depot):
    city = City(
        CityScenario(
            trees=150, trucks=5, first_to_die=first_to_die, one_depot=one_depot, rng=2
        )
    )
    for quarter in range(1, 401):
        city.run_until(quarter / 4)
        trees = [t.tree for t in city.trucks if t.tree and t.tree.status == "waiting"]
        assert len(trees) == len(set(trees))


def test_a_truck_only_hears_the_trucks_within_the_range():
    for radio, avoids in [(-1, False), (6, False), (7, True)]:
        city = City(CityScenario(trees=2, trucks=2, radio=radio, rng=1))
        asking, other = city.trucks
        asking.cell, other.cell = city.grid[0, 0], city.grid[3, 4]
        other.tree = asking.choose_tree()
        assert (asking.choose_tree() is not other.tree) == avoids


def test_all_rules_start_with_the_same_city():
    cities = [
        City(CityScenario(first_to_die=f, skip_lost=s, one_depot=d, rng=7))
        for f, s in ALL_RULES
        for d in (True, False)
    ]
    starts = [[(t.cell.coordinate, t.water) for t in c.trees] for c in cities]
    assert all(start == starts[0] for start in starts)


def test_the_app_shows_the_current_time():
    import app

    app.model.run_until(50)
    _, rc = solara.render(app.SavedAndDead(app.model), handle_error=False)
    app.renderer.render()
    now = app.counts_until_now(app.model).iloc[-1]
    assert list(now) == [50, app.model.saved, app.model.dead]
    rc.close()
