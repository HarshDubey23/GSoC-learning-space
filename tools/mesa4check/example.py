"""A small Mesa 3 model, to try mesa4check.py on."""

from mesa import Agent, Model
from mesa.space import MultiGrid


class Walker(Agent):
    def step(self):
        options = self.model.grid.get_neighborhood(self.pos, moore=True)
        self.model.grid.move_agent(self, self.random.choice(options))


class Walk(Model):
    def __init__(self, seed=None):
        super().__init__(seed=seed)
        self.steps = 0
        self.grid = MultiGrid(10, 10, torus=True)
        for walker in Walker.create_agents(self, 20):
            self.grid.place_agent(walker, (5, 5))

    def step(self):
        self.agents.shuffle_do("step")
        self.running = self.steps < 100
