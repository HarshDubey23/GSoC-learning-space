"""Trees dry out in a heat wave. Which one should the water truck visit first?"""

from mesa import Model
from mesa.discrete_space import CellAgent, FixedAgent, OrthogonalVonNeumannGrid
from mesa.experimental.actions import Action, HasActions
from mesa.experimental.data_collection import DataRecorder
from mesa.experimental.mesa_signals import HasEmitters, Observable
from mesa.experimental.scenarios import Scenario
from mesa.experimental.states import ContinuousState, Threshold


class CityScenario(Scenario):
    """One heat wave. Times are in hours and distances in blocks."""

    size: int = 20
    trees: int = 60
    trucks: int = 2
    speed: float = 20.0  # blocks per hour
    watering_time: float = 0.5
    first_to_die: bool = False  # otherwise the nearest tree
    skip_lost: bool = False  # skip trees that would be dead on arrival
    hours: float = 100.0


class Tree(HasEmitters, FixedAgent):
    """A tree that loses water all the time, and dies when it has none left."""

    drying = Observable(1.0)
    water = ContinuousState(100.0, rate=lambda tree: -tree.drying)
    dries_out = Threshold(water, limit=0.0, callback="die", direction="falling")

    def __init__(self, model, cell, water):
        super().__init__(model)
        self.cell = cell
        self.status = "waiting"
        self.truck = None
        self.drying = cell.heat
        self.water = water

    @property
    def time_left(self):
        return self.water / self.drying

    def die(self):
        self.status = "dead"
        self.drying = 0.0

    def get_water_bag(self):
        """A bag of water at the trunk is enough for the rest of the heat wave."""
        self.status = "saved"
        self.drying = 0.0


class Visit(Action):
    """Drive to a tree and give it water. It only helps if the tree is still alive."""

    def __init__(self, truck, tree):
        super().__init__(truck, duration=truck.visit_time(tree))
        self.tree = tree

    def on_complete(self):
        self.agent.cell = self.tree.cell
        if self.tree.status == "waiting":
            self.tree.get_water_bag()
        else:
            self.agent.too_late += 1


class Truck(HasActions, CellAgent):
    """A truck that chooses the next tree whenever it is done with the last one."""

    def __init__(self, model, cell):
        super().__init__(model)
        self.cell = cell
        self.too_late = 0  # visits to a tree that was already dead

    def visit_time(self, tree):
        x, y = self.cell.coordinate
        to_x, to_y = tree.cell.coordinate
        blocks = abs(x - to_x) + abs(y - to_y)
        return blocks / self.model.scenario.speed + self.model.scenario.watering_time

    def on_idle(self, previous=None):
        rule = self.model.scenario
        trees = [t for t in self.model.trees if t.status == "waiting" and not t.truck]
        if rule.skip_lost:
            trees = [t for t in trees if self.visit_time(t) < t.time_left]
        if trees:
            key = (lambda t: t.time_left) if rule.first_to_die else self.visit_time
            tree = min(trees, key=key)
            tree.truck = self
            self.start_action(Visit(self, tree))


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
        self.trees = [Tree(self, c, self.random.uniform(0, 100)) for c in cells]
        self.trucks = [Truck(self, self.grid[0, 0]) for _ in range(s.trucks)]
        for truck in self.trucks:
            self.schedule_event(truck.on_idle, at=0)
        self.schedule_event(self.stop, at=s.hours)

        self.recorder = DataRecorder(self)
        self.data_registry.track_model(self, "trees", ["saved", "dead"]).record(
            self.recorder
        )

    @property
    def saved(self):
        return sum(tree.status == "saved" for tree in self.trees)

    @property
    def dead(self):
        return sum(tree.status == "dead" for tree in self.trees)
