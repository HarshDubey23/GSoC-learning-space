"""The design of mesa/mesa#5449 as I understand it, to try my eight kinds of waiting with it.

A try-out, not a part of Mesa. ``Staff`` isn't in the design, see the README.
"""

from bisect import insort
from collections import Counter
from itertools import count

from mesa.experimental.actions import HasActions
from mesa.time import Priority

AT_ONCE = False  # hand out places immediately, or in an event at the same time

_numbers = count()


class Request:
    """What waits in a queue, and later the places that it got."""

    def __init__(self, agent, callback=None, resources=(), priority=0, one_of=False):
        """Create a request, without a place in line yet."""
        self.agent, self.callback = agent, callback
        self.amounts = Counter(resources)  # how much of each resource
        self.priority = priority
        self.one_of = one_of  # any one of the resources is enough
        self.model, self.since = agent.model, agent.model.time
        self.number = next(_numbers)
        self.queues = []  # it can stand in several
        self.granted = False
        self.got = {}  # the person that it got, for each Staff
        self._event = None  # calls the callback, while that has yet to run
        self.model._register_agent_removal_callback(_release_all)
        vars(agent).setdefault("_requests", []).append(self)

    @property
    def can_start(self):
        """Whether there are enough places in everything that it asks for.

        ``[beds, beds]`` asks for two beds, and so does ``{beds: 2}``.
        """
        enough = any if self.one_of else all
        return enough(
            resource.free >= amount for resource, amount in self.amounts.items()
        )

    def leave(self):
        """Leave all queues."""
        while self.queues:
            queue = self.queues.pop()
            queue._line.remove(self)
            queue._tell("left", self)

    def release(self):
        """Leave the queues, or give the places back."""
        if self.granted:
            self.granted = False
            if self._event is not None:
                self._event.cancel()
            for resource in self.amounts:
                resource.give_back(self)
        self.leave()
        hand_out(self.model, self.amounts)

    def _grant(self):
        self.leave()
        self.granted = True
        for resource in self.amounts:
            resource.take_place(self)
        self._event = self.model.schedule_event(self._start, after=0)

    def _start(self):
        self._event = None
        self.callback()


def _release_all(agent):
    for request in vars(agent).pop("_requests", []):
        request.release()


class Queue:
    """Requests in line. Override ``order`` and ``first`` for another policy."""

    def __init__(self, model):
        """Create an empty queue."""
        self.model = model
        self.observers = []  # called with "joined" or "left", and the request
        self._line = []

    def order(self, request):
        """Sort by when the request was made, so it can also return to its old place."""
        return request.number

    def first(self):
        """Return the request whose turn it is, or None."""
        return self._line[0] if self._line else None

    def add(self, request):
        """Let a request join the line."""
        insort(self._line, request, key=self.order)
        request.queues.append(self)
        self._tell("joined", request)

    def take(self):
        """Take out the first request."""
        first = self.first()
        first.leave()
        return first

    def _tell(self, what, request):
        for observer in self.observers:
            observer(what, request)

    def __len__(self):
        """Return how many requests wait."""
        return len(self._line)

    def __iter__(self):
        """Go through the requests, first in line first."""
        return iter(self._line)


class PriorityQueue(Queue):
    """The highest priority goes first."""

    def order(self, request):
        """Sort by priority, and then by when the request was made."""
        return -request.priority, request.number


class Resource:
    """A number of places, with a queue. Resources can also share one."""

    def __init__(self, model, capacity, queue=None):
        """Create a resource with this many places."""
        self.model, self._capacity = model, capacity
        self.queue = Queue(model) if queue is None else queue
        self.users = []  # the requests that have a place

    @property
    def capacity(self):
        """How many places there are. It can change, and nobody loses a place then."""
        return self._capacity

    @capacity.setter
    def capacity(self, capacity):
        self._capacity = capacity
        hand_out(self.model, [self])

    @property
    def free(self):
        """How many places are free."""
        return self.capacity - sum(user.amounts[self] for user in self.users)

    def take_place(self, request):
        """Give a place to the request."""
        self.users.append(request)

    def give_back(self, request):
        """Get a place back."""
        self.users.remove(request)


class Staff:
    """People from a queue of idle employees, for requests that need somebody."""

    def __init__(self, model, idle, queue=None):
        """Let requests ask for somebody from the queue ``idle``."""
        self.model, self.idle = model, idle
        self.queue = Queue(model) if queue is None else queue
        idle.observers.append(self._changed)

    @property
    def free(self):
        """How many people are idle."""
        return len(self.idle)

    def take_place(self, request):
        """Give the first idle person to the request."""
        request.got[self] = self.idle.take().agent

    def give_back(self, request):
        """Do nothing: people join the queue again themselves, when they're idle."""

    def _changed(self, what, request):
        if what == "joined":
            hand_out(self.model, [self])


class Employee(HasActions):
    """The mix-in: stands in the queue ``model.idle`` while there's nothing to do."""

    def on_idle(self, previous):
        """Choose what to do, or wait until somebody calls."""
        self.choose()
        if not self.is_busy:
            self.model.idle.add(Request(self))

    def choose(self):
        """Start an action, if there's something to do."""


def request(agent, callback, resources, priority=0, one_of=False):
    """Ask for a place in each of the resources, all at once, or in one of them."""
    new = Request(agent, callback, resources, priority, one_of)
    for resource in resources:
        if resource.queue not in new.queues:
            resource.queue.add(new)
    hand_out(agent.model, resources)
    return new


def hand_out(model, resources):
    """Give the free places of these resources to whose turn it is."""
    if AT_ONCE:
        _hand_out(resources)
        return
    todo = vars(model).setdefault("_to_hand_out", [])
    if not todo:
        # on_idle has priority LOW too, and several people can become idle at this time.
        # So wait for the others with this priority first
        model.schedule_event(
            _hand_out_last, after=0, priority=Priority.LOW, function_args=[model, todo]
        )
    todo.extend(resources)


def _hand_out_last(model, todo):
    model.schedule_event(
        _hand_out, after=0, priority=Priority.LOW, function_args=[todo]
    )


def _hand_out(resources):
    todo = list(resources)
    if not AT_ONCE:
        resources.clear()
    while todo:
        resource = todo.pop(0)
        while (first := resource.queue.first()) and first.can_start:
            if first.one_of:
                if resource.free < first.amounts[resource]:
                    break
                # and it leaves the other queues
                first.amounts = Counter({resource: first.amounts[resource]})
            # A request in several queues has to be the first in all of them
            if any(other.queue.first() is not first for other in first.amounts):
                break
            first._grant()
            todo.extend(first.amounts)
