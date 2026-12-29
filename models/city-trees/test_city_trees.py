from itertools import pairwise

import pytest
import solara

from ahead import small_city
from model import City, CityScenario, Truck, blocks_between
from pressure import pressure
from springs import busiest

ALL_RULES = [(False, False), (False, True), (True, False), (True, True)]


def run(**kwargs):
    city = City(CityScenario(**kwargs))
    city.run_until(city.scenario.hours)
    return city


def test_a_tree_dies_when_its_water_is_gone():
    # The truck is too slow to matter
    city = City(CityScenario(trees=1, speed=0.001, rng=3))
    tree = city.trees[0]
    dies_at = tree.water.value / tree.cell.heat
    city.run_until(dies_at - 1e-6)
    assert tree.status == "waiting"
    assert tree.water.value == pytest.approx(0, abs=1e-5)
    city.run_until(dies_at + 1e-6)
    assert tree.status == "dead"


@pytest.mark.parametrize("seed", range(20))
def test_one_tree_is_saved_if_the_truck_gets_there_in_time(seed):
    scenario = {"trees": 1, "trucks": 1, "speed": 0.5, "rng": seed}
    tree = City(CityScenario(**scenario)).trees[0]
    x, y = tree.cell.coordinate
    in_time = (x + y) / 0.5 + 0.5 < tree.water.value / tree.cell.heat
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
    first.water.value = 0.1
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
    last = city.recorder.datasets["trees"].to_pandas().iloc[-1]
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


@pytest.mark.parametrize("tank", [1, 2, 5])
def test_an_empty_truck_first_goes_back_to_the_depot(tank):
    city = City(CityScenario(trees=5, trucks=1, speed=10.0, tank=tank, rng=4))
    for tree in city.trees:
        tree.water.value = 10_000  # so that none of them dies

    # The same trip by hand
    waiting, times = list(city.trees), []
    place, bags, clock = city.grid[0, 0], tank, 0
    while waiting:
        if bags == 0:
            clock += blocks_between(place, city.grid[0, 0]) / 10 + 0.5
            place, bags = city.grid[0, 0], tank
        tree = min(waiting, key=lambda tree: blocks_between(place, tree.cell))
        clock += blocks_between(place, tree.cell) / 10 + 0.5
        place, bags = tree.cell, bags - 1
        waiting.remove(tree)
        times.append(clock)

    for already_saved, time in enumerate(times):
        city.run_until(time - 1e-6)
        assert city.saved == already_saved
        city.run_until(time + 1e-6)
        assert city.saved == already_saved + 1


@pytest.mark.parametrize("first_to_die", [False, True])
def test_a_tank_for_all_trees_is_the_same_as_no_limit(first_to_die):
    scenario = {"trees": 100, "first_to_die": first_to_die, "rng": 5}
    a, b = run(**scenario, tank=100), run(**scenario)
    assert [tree.status for tree in a.trees] == [tree.status for tree in b.trees]


@pytest.fixture
def promises(monkeypatch):
    """The number of trees that each copy saves, for both rules at each choice."""
    promises = []

    def note_promise(truck, first_to_die, saved_with=Truck.saved_with):
        promises.append(saved_with(truck, first_to_die))
        return promises[-1]

    monkeypatch.setattr(Truck, "saved_with", note_promise)
    return promises


@pytest.mark.parametrize(
    ("trees", "trucks", "tank", "seed"),
    [(30, 1, None, 1), (40, 1, None, 6), (40, 2, None, 3), (40, 2, 3, 3)],
)
def test_looking_ahead_keeps_its_promises(trees, trucks, tank, seed, promises):
    scenario = {"trees": trees, "trucks": trucks, "tank": tank, "rng": seed}
    scenario["skip_lost"] = True
    saved = run(**scenario, look_ahead=True).saved
    choices = list(zip(promises[::2], promises[1::2], strict=True))

    # At the start, a copy saves what a city with that rule saves
    both = [run(**scenario, first_to_die=rule).saved for rule in (False, True)]
    assert list(choices[0]) == both
    # Going on with the chosen rule keeps the promise, so a choice never makes it worse
    for now, later in pairwise(choices):
        chosen = now.index(max(now))
        assert later[chosen] == max(now)
    assert saved == max(choices[-1]) >= max(both)


@pytest.mark.parametrize("seed", range(4))
def test_no_rule_beats_the_best_route(seed):
    _, nearest, first, ahead, best = small_city(seed)
    assert max(nearest, first) <= ahead <= best


@pytest.mark.parametrize(("guess", "promise"), [(1.0, 0), (100.0, 1)])
def test_a_truck_plans_with_what_it_thinks(guess, promise, promises):
    city = City(CityScenario(trees=1, trucks=1, skip_lost=True, look_ahead=True, rng=1))
    (tree,), (truck,) = city.trees, city.trucks
    tree.water.value, tree.guess = 0.6, guess  # it dies before the truck can water it
    city.run_until(0.1)
    assert promises == [promise, promise]
    city.run_until(5)
    assert (city.saved, truck.too_late) == (0, promise)


def test_all_rules_start_with_the_same_city():
    cities = [
        City(CityScenario(first_to_die=f, skip_lost=s, one_depot=d, rng=7))
        for f, s in ALL_RULES
        for d in (True, False)
    ]
    starts = [[(t.cell.coordinate, t.water.value) for t in c.trees] for c in cities]
    assert all(start == starts[0] for start in starts)


def test_the_app_shows_the_current_time():
    import app

    app.model.run_until(50)
    _, rc = solara.render(app.SavedAndDead(app.model), handle_error=False)
    app.renderer.render()
    now = app.counts_until_now(app.model).iloc[-1]
    assert list(now) == [50, app.model.saved, app.model.dead]
    rc.close()


def test_pressure_counts_the_work_in_a_real_city():
    """A city full of trees, so nothing depends on where the trees happen to be."""
    design = CityScenario(trees=400, trucks=3, speed=16.0, watering_time=0.4)
    city = City(design)
    corners = list(city.grid.all_cells)
    blocks = [blocks_between(a, b) for a in corners for b in corners]
    hours_per_visit = sum(blocks) / len(blocks) / 16.0 + 0.4
    # A full tree in this heat lasts 100 / heat hours, and all amounts are as likely
    trees_per_hour = sum(cell.heat / 100 for cell in corners)
    assert pressure(design) == pytest.approx(trees_per_hour * hours_per_visit / 3)


def test_after_a_dry_spring_the_same_work_comes_in_twice_as_fast():
    city = {"trees": 40, "trucks": 2, "speed": 16.0, "watering_time": 0.4}
    normal, dry = CityScenario(**city), CityScenario(**city, wettest=50.0)
    assert busiest(normal) == pytest.approx(pressure(normal))
    assert busiest(dry) == pytest.approx(2 * busiest(normal))
    late = City(CityScenario(**city, driest=30.0, wettest=50.0))
    assert all(30 <= tree.water.value <= 50 for tree in late.trees)
