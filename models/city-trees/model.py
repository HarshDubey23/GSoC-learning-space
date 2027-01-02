"""Trees dry out in a heat wave. Which one should the water truck visit first?"""

import copy

from mesa import Model
from mesa.discrete_space import CellAgent, FixedAgent, OrthogonalVonNeumannGrid
from mesa.experimental.actions import Action, HasActions
from mesa.experimental.continuous_values import ContinuousValue
from mesa.experimental.data_collection import Recorder
from mesa.experimental.scenarios import Scenario


class CityScenario(Scenario):
    """One heat wave. Times are in hours and distances in blocks."""

    size: int = 20
    trees: int = 60
    trucks: int = 2
    speed: float = 20.0  # blocks per hour
    watering_time: float = 0.5
    tank: int | None = None  # trees that a full truck can water, None is no limit
    refill_time: float = 0.5
    first_to_die: bool = False  # otherwise the nearest tree
    skip_lost: bool = False  # skip trees that would be dead on arrival
    look_ahead: bool = False  # try both rules on a copy of the city before each choice
    error: float = 0.0  # how wrong trucks can be about the water in a tree, 0.5 is 50%
    driest: float = 0.0  # each tree starts with a random amount of water between these
    wettest: float = 100.0
    # A truck avoids the trees that trucks within this many blocks are going to. 38 blocks
    # is the whole city, 0 only the trucks at the same corner, and -1 is no radio.
    radio: int = 38
    one_depot: bool = True  # otherwise each truck starts at a random corner
    hours: float = 100.0


class Tree(FixedAgent):
    """A tree that loses water all the time, and dies when it has none left."""

    def __init__(self, model, cell, water):
        super().__init__(model)
        self.cell = cell
        self.status = "waiting"
        self.water = ContinuousValue(self, water, rate=-cell.heat)
        self.water.when_below(0, self.die)
        self.guess = 1.0  # what the trucks think, as a share of the real water

    @property
    def time_left(self):
        """How long the trucks think that this tree can still wait."""
        return self.water.value * self.guess / -self.water.rate

    def die(self):
        self.status = "dead"
        self.water.rate = 0

    def get_water_bag(self):
        """A bag of water at the trunk is enough for the rest of the heat wave."""
        self.status = "saved"
        self.water.rate = 0


def blocks_between(a, b):
    return sum(abs(p - q) for p, q in zip(a.coordinate, b.coordinate, strict=True))


class Drive(Action):
    """Drive one block, so the truck can change its mind at every corner."""

    def __init__(self, truck, goal):
        super().__init__(truck, duration=1 / truck.model.scenario.speed)
        self.goal = goal

    def on_complete(self):
        truck = self.agent
        truck.cell = min(
            truck.cell.neighborhood, key=lambda c: blocks_between(c, self.goal)
        )


class Water(Action):
    """Give water to a tree. It only helps if the tree is still alive at the end."""

    def __init__(self, truck):
        super().__init__(truck, duration=truck.model.scenario.watering_time)

    def on_complete(self):
        truck = self.agent
        if truck.tree.status == "waiting":
            truck.tree.get_water_bag()
            if truck.bags is not None:
                truck.bags -= 1


class Refill(Action):
    """Fill the tank at the depot."""

    def __init__(self, truck):
        super().__init__(truck, duration=truck.model.scenario.refill_time)

    def on_complete(self):
        self.agent.bags = self.agent.model.scenario.tank


class Truck(HasActions, CellAgent):
    """A truck that goes to one tree at a time, and turns around if the tree dies."""

    def __init__(self, model, cell):
        super().__init__(model)
        self.cell = self.depot = cell
        self.bags = model.scenario.tank  # how many trees it can still water
        self.first_to_die = model.scenario.first_to_die
        self.look_ahead = model.scenario.look_ahead
        self.tree = None
        self.too_late = 0  # trees that died while this truck was on its way

    def visit_time(self, tree):
        blocks = blocks_between(self.cell, tree.cell)
        return blocks / self.model.scenario.speed + self.model.scenario.watering_time

    def on_idle(self, previous=None):
        if self.tree is None or self.tree.status != "waiting":
            self.too_late += self.tree is not None and self.tree.status == "dead"
            self.tree = None if self.bags == 0 else self.choose_tree()
        if self.bags == 0:
            goal, work = self.depot, Refill
        elif self.tree is not None:
            goal, work = self.tree.cell, Water
        else:
            return
        self.start_action(work(self) if self.cell is goal else Drive(self, goal))

    def choose_tree(self):
        if self.look_ahead:
            return self.next_tree(max([False, True], key=self.saved_with))
        return self.next_tree(self.first_to_die)

    def saved_with(self, first_to_die):
        """Copy the whole city, and count the trees that this rule saves in the copy."""
        city = copy.deepcopy(self.model)
        for tree in city.trees:
            if tree.status == "waiting":
                tree.water.value, tree.guess = tree.water.value * tree.guess, 1.0
        for truck in city.trucks:
            truck.look_ahead, truck.first_to_die = False, first_to_die
        # This truck is choosing a tree right now, so it has to do that in the copy too
        city.trucks[self.model.trucks.index(self)].on_idle()
        city.run_until(city.scenario.hours)
        return city.saved

    def next_tree(self, first_to_die):
        rule = self.model.scenario
        taken = [
            truck.tree
            for truck in self.model.trucks
            if truck is not self and blocks_between(self.cell, truck.cell) <= rule.radio
        ]
        trees = [
            t for t in self.model.trees if t.status == "waiting" and t not in taken
        ]
        if rule.skip_lost:
            trees = [t for t in trees if self.visit_time(t) < t.time_left]
        if not trees:
            return None
        key = (lambda t: t.time_left) if first_to_die else self.visit_time
        return min(trees, key=key)


class City(Model):
    """Streets in a grid, with trees that stand in hotter and cooler places."""

    def __init__(self, scenario=None):
        super().__init__(scenario=scenario or CityScenario())
        s = self.scenario
        self.grid = OrthogonalVonNeumannGrid((s.size, s.size), random=self.random)
        # From 1 at the edge of the city to 2 in the centre
        self.grid.create_property_layer("heat", default_value=1.0)
        for cell in self.grid.all_cells:
            x, y = cell.coordinate
            middle = (s.size - 1) / 2
            cell.heat = 2 - max(abs(x - middle), abs(y - middle)) / middle

        cells = self.random.sample(list(self.grid.all_cells), s.trees)
        self.trees = [
            Tree(self, c, self.random.uniform(s.driest, s.wettest)) for c in cells
        ]
        if s.one_depot:
            corners = [self.grid[0, 0]] * s.trucks
        else:
            corners = self.random.sample(list(self.grid.all_cells), s.trucks)
        self.trucks = [Truck(self, corner) for corner in corners]
        for tree in self.trees:
            tree.guess = self.random.uniform(1 - s.error, 1 + s.error)
        for truck in self.trucks:
            self.schedule_event(truck.on_idle, at=0)
        self.schedule_event(self.stop, at=s.hours)

        self.recorder = Recorder(self)
        self.recorder.record(self.states.track_model("trees", fields=["saved", "dead"]))

    @property
    def saved(self):
        return sum(tree.status == "saved" for tree in self.trees)

    @property
    def dead(self):
        return sum(tree.status == "dead" for tree in self.trees)
