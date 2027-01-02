"""Eight kinds of waiting, each as a small model made with the two blocks in blocks.py.

Arrivals are random, and everything that takes time takes 1 on average, unless the model
says otherwise. The mean wait of each model can be calculated, see exact.py.
"""

from collections import defaultdict

from mesa import Agent, Model
from mesa.experimental.actions import Action, HasActions
from mesa.time import Schedule

from blocks import Queue, Resource


class Waiting(Model):
    """One queue, and arrivals at random moments."""

    rate = 1.0  # arrivals per unit of time

    def __init__(self, rng=None):
        """Open the doors at time 0."""
        super().__init__(rng=rng)
        self.queue = Queue(self)
        self.visits = defaultdict(list)  # (arrival, time it took), by kind of agent
        self.build()
        self.schedule_recurring(
            self.arrive,
            schedule=Schedule(interval=lambda *_: self.duration(1 / self.rate)),
        )

    def duration(self, mean=1):
        """Draw how long something takes."""
        return self.rng.exponential(mean)


# Places: the agent asks for them, uses them, and gives them back when it leaves


class Patient(Agent):
    """Waits for places, uses them for a while and leaves."""

    def __init__(self, model, resources, priority=0):
        """Join the queue."""
        super().__init__(model)
        self.claim = model.queue.join(self, self.start, resources, priority)
        self.kind = (priority, len(resources))

    def start(self):
        """Use the places. remove() gives them back."""
        since = self.claim.since
        self.model.visits[self.kind].append((since, self.model.time - since))
        self.model.schedule_event(self.remove, after=self.model.duration())


class Beds(Waiting):
    """Three beds."""

    rate = 2.4

    def build(self):
        """Put the beds in."""
        self.beds = Resource(3)

    def arrive(self):
        """Ask for a bed."""
        Patient(self, [self.beds])


class Triage(Beds):
    """Three beds. The most urgent patient goes first: 20% are urgent, 30% less so."""

    def arrive(self):
        """Ask for a bed, with a priority."""
        Patient(self, [self.beds], priority=-int(self.rng.choice(3, p=[0.2, 0.3, 0.5])))


class ImpatientPatient(Patient):
    """Leaves if it takes too long, 2 on average."""

    def __init__(self, model, resources):
        """Join the queue, and decide how long to wait."""
        super().__init__(model, resources)
        model.schedule_event(self.give_up, after=model.duration(2))

    def give_up(self):
        """Leave, unless there was a place in time."""
        if not self.claim.granted:
            self.remove()


class GivingUp(Beds):
    """Three beds, and patients who give up."""

    def arrive(self):
        """Ask for a bed."""
        ImpatientPatient(self, [self.beds])


class MovingPatient(Patient):
    """Keeps the bed until there is a place in the next ward."""

    def start(self):
        """Use the bed."""
        self.model.schedule_event(self.move, after=self.model.duration())

    def move(self):
        """Ask for a place in the next ward."""
        self.model.next_ward.join(self, self.leave_bed, [self.model.places])

    def leave_bed(self):
        """Give the bed back, and use the new place."""
        self.claim.release()
        self.model.schedule_event(self.remove, after=self.model.duration())


class TwoWards(Waiting):
    """Two beds, and then one place in the next ward."""

    rate = 0.5

    def build(self):
        """Put the beds in, and a second queue for the next ward."""
        self.beds, self.places = Resource(2), Resource(1)
        self.next_ward = Queue(self)

    def arrive(self):
        """Ask for a bed."""
        MovingPatient(self, [self.beds])


class Clinic(Waiting):
    """Two doctors and three rooms. Half of the patients need both."""

    rate = 1.3

    def build(self):
        """Put the doctors and the rooms in."""
        self.doctors, self.rooms = Resource(2), Resource(3)

    def arrive(self):
        """Ask for everything at once."""
        both = self.random.random() < 0.5
        Patient(self, [self.doctors, self.rooms] if both else [self.rooms])


# Who may pass whom, if the first in line can't start yet?


class StrictQueue(Queue):
    """Nobody passes the first in line."""

    def _grant(self):
        """Give places to the first in line, until it can't start."""
        while self._line and all(
            r.in_use < r.capacity for r in self._line[0].resources
        ):
            self._give(self._line[0])


class PassingQueue(Queue):
    """Everybody who can start may pass, also somebody more urgent."""

    def _grant(self):
        """Give places to everybody who can start."""
        for claim in list(self._line):
            if all(r.in_use < r.capacity for r in claim.resources):
                self._give(claim)


class Hospital(Waiting):
    """Two doctors and two rooms. 10% are urgent and need both, the others need one."""

    def __init__(self, busy=0.8, queue=Queue, rng=None):
        """Choose which part of the places is needed on average, and the queue."""
        self.rate = busy * 2 / 0.55
        self.kind_of_queue = queue
        super().__init__(rng=rng)

    def build(self):
        """Put the doctors and the rooms in."""
        self.queue = self.kind_of_queue(self)
        self.doctors, self.rooms = Resource(2), Resource(2)

    def arrive(self):
        """Ask for both, for a doctor or for a room."""
        draw = self.random.random()
        if draw < 0.1:
            Patient(self, [self.doctors, self.rooms], priority=1)
        else:
            Patient(self, [self.doctors if draw < 0.55 else self.rooms])


# People: they choose their next job themselves, so they are agents


class Client(Agent):
    """Waits for the person who works here."""

    def __init__(self, model, priority=0):
        """Join the queue, and tell the person if they have nothing to do."""
        super().__init__(model)
        self.arrived = model.time
        self.claim = model.queue.join(self, priority=priority)
        if not model.worker.is_busy:
            model.schedule_event(model.worker.look, after=0)


class Serve(Action):
    """Serve one or more clients, who leave afterwards."""

    def __init__(self, worker, claims):
        """Take a random time."""
        super().__init__(worker, duration=worker.model.duration())
        self.claims = claims

    def on_complete(self):
        """Let them go."""
        for claim in self.claims:
            claim.agent.remove()


class Worker(HasActions, Agent):
    """Serves the first in line."""

    def on_idle(self, previous):
        """Look for the next job after each one."""
        self.look()

    def look(self):
        """Take the next client, if there is one."""
        if not self.is_busy and (claim := self.model.queue.next()):
            self.start_action(Serve(self, [claim]))


class Break(Action):
    """Take a break of 2 on average."""

    def __init__(self, worker):
        """Take a random time."""
        super().__init__(worker, duration=worker.model.duration(2))


class TiredWorker(Worker):
    """Takes a break when nobody waits."""

    def look(self):
        """Take the next client, or a break."""
        super().look()
        if not self.is_busy:
            self.start_action(Break(self))


class Breaks(Waiting):
    """One person, who takes breaks."""

    rate = 0.5

    def build(self):
        """Hire the person."""
        self.worker = TiredWorker(self)
        self.worker.look()

    def arrive(self):
        """Ask for the person."""
        Client(self)


class LabWorker(Worker):
    """Tests up to four samples at once."""

    def look(self):
        """Take all that wait, but not more than four."""
        queue = self.model.queue
        if len(queue) and not self.is_busy:
            claims = [queue.next() for _ in range(min(4, len(queue)))]
            self.start_action(Serve(self, claims))


class Lab(Waiting):
    """One person, who tests up to four samples at once."""

    rate = 2.4

    def build(self):
        """Hire the person."""
        self.worker = LabWorker(self)

    def arrive(self):
        """Bring a sample."""
        Client(self)


class Treat(Serve):
    """Treat one patient. An urgent one can interrupt it."""

    def on_interrupt(self):
        """Put the patient back in line, at the same place as before."""
        self.agent.model.queue.put_back(self.claims[0])

    def on_complete(self):
        """Write down how long the visit took."""
        client = self.claims[0].agent
        visit = (client.arrived, client.model.time - client.arrived)
        client.model.visits[client.claim.priority].append(visit)
        super().on_complete()


class Doctor(Worker):
    """Leaves a normal patient for an urgent one, and goes on with it later."""

    def __init__(self, model):
        """Start with nobody treated."""
        super().__init__(model)
        self.started = {}  # the treatments that were interrupted

    def look(self):
        """Take the next patient, or go on where the treatment stopped."""
        if self.is_busy or not (claim := self.model.queue.next()):
            return
        if claim in self.started:
            self.started.pop(claim).resume()
        else:
            self.start_action(Treat(self, [claim]))

    def hurry(self):
        """Start with the first in line now, if the patient here is less urgent."""
        now = self.current_action
        if now and now.claims[0].priority < next(iter(self.model.queue)).priority:
            self.started[now.claims[0]] = now
            self.interrupt_for(Treat(self, [self.model.queue.next()]))


class Emergencies(Waiting):
    """One doctor. 3 of every 7 patients are urgent, and don't wait for the others."""

    rate = 0.7

    def build(self):
        """Hire the doctor."""
        self.worker = Doctor(self)

    def arrive(self):
        """Ask for the doctor, at once if it's urgent."""
        Client(self, priority=int(self.random.random() < 3 / 7))
        self.worker.hurry()


# What goes wrong if patients ask for a doctor and a room one by one


class OneByOne(Agent):
    """Asks for the first thing, and keeps it while it waits for the second."""

    def __init__(self, model, first, second):
        """Join the first queue."""
        super().__init__(model)
        self.second = second
        first[0].join(self, self.ask, [first[1]])

    def ask(self):
        """Join the second queue."""
        self.second[0].join(self, self.start, [self.second[1]])

    def start(self):
        """Use both for a while and leave."""
        self.model.schedule_event(self.leave, after=self.model.duration())

    def leave(self):
        """Count the patient, and give both back."""
        self.model.treated.append(self.model.time)
        self.remove()


class StuckClinic(Waiting):
    """Two doctors and two rooms, a queue for each, and everybody needs both.

    Half of the patients ask for the doctor first, or nobody if ``same_order``.
    """

    def __init__(self, same_order=False, rng=None):
        """Open the clinic."""
        self.same_order, self.treated = same_order, []
        super().__init__(rng=rng)

    def build(self):
        """Put the doctors and the rooms in, with a second queue."""
        self.doctor = self.queue, Resource(2)
        self.room = Queue(self), Resource(2)

    def arrive(self):
        """Ask for one, and then the other."""
        doctor_first = self.random.random() < 0.5 and not self.same_order
        order = (self.doctor, self.room) if doctor_first else (self.room, self.doctor)
        OneByOne(self, *order)
