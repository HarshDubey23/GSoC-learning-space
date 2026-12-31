"""Two blocks for models in which agents wait: a Queue, and a Resource it hands out.

A try-out for my own models, not a part of Mesa.
"""

from bisect import insort


class Resource:
    """A number of places that make no choices themselves, such as beds or rooms."""

    def __init__(self, capacity):
        """Create a resource with this many places."""
        self.capacity = capacity
        self.in_use = 0
        self.queues = []  # the queues that hand out its places


class Claim:
    """An agent in a queue, or the places that it got there. Made by ``Queue.join``."""

    def __init__(self, queue, agent, callback, resources, priority, number):
        """Create a claim; use ``Queue.join`` instead."""
        self.queue, self.agent, self.callback = queue, agent, callback
        self.resources, self.priority, self.number = resources, priority, number
        self.since = queue.model.time
        self.granted = False
        self._event = None  # calls the callback, while that has yet to run

    def release(self):
        """Leave the queue, or give the places back. Does nothing the second time."""
        if self in self.queue:
            self.queue._take(self, served=False)
        elif self.granted:
            self.granted = False
            if self._event is not None:
                self._event.cancel()
            for resource in self.resources:
                resource.in_use -= 1
        for queue in [self.queue] + [q for r in self.resources for q in r.queues]:
            queue._grant()

    def _start(self):
        self._event = None
        self.callback()


class Queue:
    """Agents that wait, by priority and then by arrival. Removed agents leave it.

    There are two ways out. An agent that asked for places gets all of them at once. It
    may pass others who can't start yet, but nobody who is more urgent. An agent that
    waits for a person is taken out by that person, with ``next``.

    Attributes:
        waits: For everybody who left the queue: since when they waited, how long, and
            whether they were served.
    """

    def __init__(self, model, changed=None):
        """Create a queue. ``changed`` is called when somebody joins or leaves."""
        self.model = model
        self.waits = []
        self._changed = changed
        self._line = []
        self._resources = []  # everything that somebody asked for
        self._claims = {}  # the claims of each agent, to release when it's removed
        self._joined = 0
        model._register_agent_removal_callback(self._remove_agent)

    def __len__(self):
        """Return how many agents wait."""
        return len(self._line)

    def __iter__(self):
        """Go through the claims, first in line first."""
        return iter(self._line)

    def join(self, agent, callback=None, resources=(), priority=0):
        """Wait in line, for a place in each of the resources or for a person."""
        self._joined += 1
        claim = Claim(self, agent, callback, resources, priority, self._joined)
        self._claims.setdefault(agent, []).append(claim)
        for resource in resources:
            if self not in resource.queues:
                resource.queues.append(self)
                self._resources.append(resource)
        self.put_back(claim)
        self._grant()
        return claim

    def next(self):
        """Take the first claim out of the queue. Return None if nobody waits."""
        return self._take(self._line[0], served=True) if self._line else None

    def put_back(self, claim):
        """Put a claim back where it was, for example after an interruption."""
        insort(self._line, claim, key=lambda other: (-other.priority, other.number))
        self._tell()

    def _take(self, claim, served):
        self._line.remove(claim)
        self.waits.append((claim.since, self.model.time - claim.since, served))
        self._tell()
        return claim

    def _grant(self):
        """Give places to everybody who can start, all that they asked for or none."""
        stuck = None  # the priority of the most urgent claim that can't start
        for claim in list(self._line):
            everything_full = all(r.in_use >= r.capacity for r in self._resources)
            if everything_full or (stuck is not None and claim.priority < stuck):
                return
            if any(r.in_use >= r.capacity for r in claim.resources):
                stuck = claim.priority
            elif claim.resources:
                self._give(claim)

    def _give(self, claim):
        self._take(claim, served=True)
        claim.granted = True
        for resource in claim.resources:
            resource.in_use += 1
        claim._event = self.model.schedule_event(claim._start, after=0)

    def _tell(self):
        if self._changed is not None:
            self._changed()

    def _remove_agent(self, agent):
        for claim in self._claims.pop(agent, []):
            claim.release()
