"""How likely is it that the virus is still around after 200 days?

Mesa's virus example, on one network and with one first patient. Most runs end within
two months, so a run that lasts 200 days is too rare to wait for. Two ways to estimate
the chance, and one to calculate it:

- ``by_waiting`` runs the model many times and counts.
- ``by_saving`` saves the runs that are still going every few days, and starts the next
  runs from those. The chances of the parts multiply to the chance of the whole.
- ``exact`` follows the probability of all 3**10 states of the network.

``exact_ill_for`` and the runs that ``by_saving`` ends with show how the virus lasts.
"""

import math
import pickle
import random
from itertools import pairwise

import numpy as np
from mesa.examples.basic.virus_on_network.agents import State
from mesa.examples.basic.virus_on_network.model import VirusOnNetwork, VirusScenario

# Written out and not drawn from a seed, because another version of Mesa can turn the same
# seed into other random numbers, and so into another network.
LINKS = [(0, 2), (0, 7), (0, 8), (1, 3), (1, 7), (1, 9), (2, 5), (2, 6), (3, 6)]
LINKS += [(3, 8), (3, 9), (4, 8), (5, 7), (5, 8), (5, 9), (7, 9), (8, 9)]


class Outbreak(VirusOnNetwork):
    """Mesa's virus example on a given network, which knows since when everybody is ill.

    Nobody is ill for more than ``longest`` days. Mesa's example has no such limit.
    """

    def __init__(self, links=LINKS, patient=7, longest=math.inf):
        """Create the model that every run starts from, with one person who is ill."""
        nodes = 1 + max((node for link in links for node in link), default=0)
        scenario = VirusScenario(
            num_nodes=nodes, avg_node_degree=0, initial_outbreak_size=0, rng=0
        )
        super().__init__(scenario)
        cells = {cell.coordinate: cell for cell in self.grid.all_cells}
        for one, other in links:
            self.grid.add_connection(cells[one], cells[other])
        self.longest = longest
        for agent in self.agents:
            agent.ill_since = None
        first = cells[patient].agents[0]
        first.state = State.INFECTED
        first.ill_since = 0

    def step(self):
        """Do a day of Mesa's model, and keep up how long everybody is ill."""
        super().step()
        for agent in self.agents:
            if agent.state is not State.INFECTED:
                agent.ill_since = None
            elif agent.ill_since is None:
                agent.ill_since = self.time
            elif self.time - agent.ill_since >= self.longest:
                agent.state = State.SUSCEPTIBLE
                agent.ill_since = None
                agent.try_gain_resistance()


def is_alive(model):
    """Return whether anybody is infected."""
    return any(agent.state is State.INFECTED for agent in model.agents)


def continue_run(saved, end, rng):
    """Load a saved model, give it new random numbers, and run it until ``end``."""
    model = pickle.loads(saved)
    # The agents and the network share this object, so they all get the new numbers.
    model.random.seed(rng.getrandbits(64))
    while model.time < end and is_alive(model):
        model.run_for(1)
    return model


def by_waiting(start, days, runs, seed, every=10):
    """Estimate the chance for days 0, ``every``, ... ``days``, from separate runs."""
    rng = random.Random(seed)
    saved = pickle.dumps(start)
    models = [continue_run(saved, days, rng) for _ in range(runs)]
    # A run stops on the first day without the virus.
    lasted = [model.time if is_alive(model) else model.time - 1 for model in models]
    return [sum(t >= day for t in lasted) / runs for day in range(0, days + 1, every)]


def by_saving(start, days, runs, seed, every=10):
    """Estimate the same chances, with ``runs`` runs for each part of the time.

    Also returns the saved runs that lasted until the end.
    """
    rng = random.Random(seed)
    saved = [pickle.dumps(start)]
    chances = [1.0]
    for _, end in pairwise(range(0, days + 1, every)):
        models = [continue_run(rng.choice(saved), end, rng) for _ in range(runs)]
        saved = [pickle.dumps(model) for model in models if is_alive(model)]
        chances.append(chances[-1] * len(saved) / runs)
        if not saved:
            break
    return chances + [0.0] * (days // every + 1 - len(chances)), saved


def exact(start, days):
    """Calculate the chance that the virus is alive after 0, 1, ... ``days`` days.

    Also returns the mean number of people who are ill on each of these days.
    """
    if start.longest < math.inf:
        raise ValueError(
            "This only works if there is no limit to how long people are ill."
        )
    agents = sorted(start.agents, key=lambda agent: agent.cell.coordinate)
    n = len(agents)
    spread = agents[0].virus_spread_chance
    leaves = agents[0].virus_check_frequency * agents[0].recovery_chance
    resists = agents[0].gain_resistance_chance
    neighbors = [
        {cell.coordinate for cell in agent.cell.neighborhood} - {agent.cell.coordinate}
        for agent in agents
    ]
    # chance[s0, s1, ...] with a 0, 1 or 2 for each node: susceptible, infected, resistant
    chance = np.zeros((3,) * n)
    chance[tuple(list(State).index(agent.state) for agent in agents)] = 1
    check = np.array(
        [[1, leaves * (1 - resists), 0], [0, 1 - leaves, 0], [0, leaves * resists, 1]]
    )
    nobody_infected = np.ix_(*[[0, 2]] * n)
    alive, ill = [1.0], [1.0]
    for _ in range(days):
        after = np.zeros_like(chance)
        for infected in np.ndindex((2,) * n):
            part = chance[np.ix_(*[[1] if i else [0, 2] for i in infected])]
            if not part.any():
                continue
            for node in range(n):
                if not infected[node]:
                    stays = (1 - spread) ** sum(infected[k] for k in neighbors[node])
                    catches = np.array([[stays, 0], [1 - stays, 0], [0, 1]])
                    part = np.moveaxis(np.tensordot(catches, part, (1, node)), 0, node)
            after[np.ix_(*[[1] if i else [0, 1, 2] for i in infected])] += part
        for node in range(n):
            after = np.moveaxis(np.tensordot(check, after, (1, node)), 0, node)
        # Without anybody infected nothing changes anymore, so only follow the rest.
        after[nobody_infected] = 0
        chance = after
        alive.append(chance.sum())
        ill.append(sum(chance.take(1, axis=node).sum() for node in range(n)))
    return alive, ill


def exact_ill_for(ill, stays_ill=0.88):
    """Calculate how long the people who are ill on the last day have been ill.

    Returns the share who are ill for at least 0, 1, 2, ... days. Whoever is ill stays ill
    with the same chance each day, whatever the others do. So the mean number of people who
    are ill all the time from some day on is the number on that day, times that chance for
    every day since.
    """
    return [
        number * stays_ill**days / ill[-1] for days, number in enumerate(reversed(ill))
    ]
