"""How likely is it that the virus is still around after 200 days?

Mesa's virus example, on one network and with one first patient. Most runs end within
two months, so a run that lasts 200 days is too rare to wait for. Two ways to estimate
the chance, and one to calculate it:

- ``by_waiting`` runs the model many times and counts.
- ``by_saving`` saves the runs that are still going every few days, and starts the next
  runs from those. The chances of the parts multiply to the chance of the whole.
- ``exact`` follows the probability of all 3**10 states of the network.
"""

import pickle
import random
from itertools import pairwise

import numpy as np
from mesa.examples import VirusOnNetwork
from mesa.examples.basic.virus_on_network.agents import State


def outbreak(seed=3, **parameters):
    """Create the model that every run starts from."""
    return VirusOnNetwork(rng=seed, **parameters)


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
    """Estimate the same chances, with ``runs`` runs for each part of the time."""
    rng = random.Random(seed)
    saved = [pickle.dumps(start)]
    chances = [1.0]
    for _, end in pairwise(range(0, days + 1, every)):
        models = [continue_run(rng.choice(saved), end, rng) for _ in range(runs)]
        saved = [pickle.dumps(model) for model in models if is_alive(model)]
        chances.append(chances[-1] * len(saved) / runs)
        if not saved:
            break
    return chances + [0.0] * (days // every + 1 - len(chances))


def exact(start, days):
    """Calculate the chance that the virus is alive after 0, 1, ... ``days`` days."""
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
    chance[tuple(agent.state.value for agent in agents)] = 1
    check = np.array(
        [[1, leaves * (1 - resists), 0], [0, 1 - leaves, 0], [0, leaves * resists, 1]]
    )
    nobody_infected = np.ix_(*[[0, 2]] * n)
    alive = [1.0]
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
    return alive
