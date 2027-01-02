"""The eight kinds of waiting again, built with the design of mesa/mesa#5449 (design.py).

They draw their random numbers in the same order as the models in waiting.py, so every
agent should wait exactly as long. At the end there are clinics in which the doctors are
people, and GPUs of which one is enough.
"""

from collections import defaultdict
from functools import partial

from mesa import Agent, Model
from mesa.experimental.actions import Action, HasActions
from mesa.time import Priority, Schedule

import waiting
from design import Employee, PriorityQueue, Queue, Request, Resource, Staff, request


class Waiting(Model):
    """Arrivals at random moments, and a table with how long everybody waited."""

    rate = 1.0  # arrivals per unit of time

    def __init__(self, rng=None):
        """Open the doors at time 0."""
        super().__init__(rng=rng)
        self.waits = []  # (since, how long), filled by the signals of a queue
        self.visits = defaultdict(list)  # the same by kind of agent
        self.build()
        self.schedule_recurring(
            self.arrive,
            schedule=Schedule(interval=lambda *_: self.duration(1 / self.rate)),
        )

    def duration(self, mean=1):
        """Draw how long something takes."""
        return self.rng.exponential(mean)

    def write_down(self, what, request):
        """Add a row to the table when somebody leaves the queue."""
        if what == "left":
            self.waits.append((request.since, self.time - request.since))


# Places


class Patient(Agent):
    """Waits for places, uses them for a while and leaves."""

    def __init__(self, model, resources, priority=0, one_of=False):
        """Ask for the places, or for one of them."""
        super().__init__(model)
        self.kind = (priority, len(resources))
        self.request = request(self, self.start, resources, priority, one_of)

    def start(self):
        """Use the places. remove() gives them back."""
        self.count()
        self.model.schedule_event(self.remove, after=self.model.duration())

    def count(self):
        """Write down how long it took."""
        since = self.request.since
        self.model.visits[self.kind].append((since, self.model.time - since))


class Beds(Waiting):
    """Three beds."""

    rate = 2.4
    kind_of_queue = Queue

    def build(self):
        """Put the beds in."""
        self.beds = Resource(self, 3, self.kind_of_queue(self))
        self.beds.queue.observers.append(self.write_down)

    def arrive(self):
        """Ask for a bed."""
        Patient(self, [self.beds])


class Triage(Beds):
    """Three beds. The most urgent patient goes first."""

    kind_of_queue = PriorityQueue

    def arrive(self):
        """Ask for a bed, with a priority."""
        Patient(self, [self.beds], priority=-int(self.rng.choice(3, p=[0.2, 0.3, 0.5])))


class ImpatientPatient(Patient):
    """Leaves if it takes too long, 2 on average."""

    def __init__(self, model, resources):
        """Ask for the places, and decide how long to wait."""
        super().__init__(model, resources)
        model.schedule_event(self.give_up, after=model.duration(2))

    def give_up(self):
        """Leave, unless there was a place in time."""
        if not self.request.granted:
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
        request(self, self.leave_bed, [self.model.places])

    def leave_bed(self):
        """Give the bed back, and use the new place."""
        self.request.release()
        self.model.schedule_event(self.remove, after=self.model.duration())


class TwoWards(Waiting):
    """Two beds, and then one place in the next ward."""

    rate = 0.5

    def build(self):
        """Put the beds and the next ward in."""
        self.beds, self.places = Resource(self, 2), Resource(self, 1)
        self.beds.queue.observers.append(self.write_down)

    def arrive(self):
        """Ask for a bed."""
        MovingPatient(self, [self.beds])


class PassingQueue(Queue):
    """The rule of the modeller: you may pass others who can't start yet."""

    def first(self):
        """Return the first request that can start."""
        return next((request for request in self if request.can_start), None)


class Clinic(Waiting):
    """Two doctors and three rooms. Half of the patients need both."""

    rate = 1.3

    def build(self):
        """Put the doctors and the rooms in."""
        self.doctors = Resource(self, 2, PassingQueue(self))
        self.rooms = Resource(self, 3, PassingQueue(self))

    def arrive(self):
        """Ask for everything at once."""
        both = self.random.random() < 0.5
        Patient(self, [self.doctors, self.rooms] if both else [self.rooms])


# People


class Client(Agent):
    """Waits for the person who works here."""

    def __init__(self, model, priority=0):
        """Join the queue."""
        super().__init__(model)
        self.arrived = model.time
        self.request = Request(self, priority=priority)
        model.clients.add(self.request)


class Worker(Employee, Agent):
    """Serves the first in line."""

    def choose(self):
        """Take the next client, if there is one."""
        if self.model.clients:
            self.start_action(waiting.Serve(self, [self.model.clients.take()]))


class TiredWorker(Worker):
    """Takes a break when nobody waits."""

    def choose(self):
        """Take the next client, or a break."""
        super().choose()
        if not self.is_busy:
            self.start_action(waiting.Break(self))


class LabWorker(Worker):
    """Tests up to four samples at once."""

    def choose(self):
        """Take all that wait, but not more than four."""
        clients = self.model.clients
        if clients:
            taken = [clients.take() for _ in range(min(4, len(clients)))]
            self.start_action(waiting.Serve(self, taken))


class Treat(waiting.Serve):
    """Treat one patient. An urgent one can interrupt it."""

    def on_interrupt(self):
        """Put the patient back in line, at the same place as before."""
        self.agent.model.clients.add(self.claims[0])

    def on_complete(self):
        """Write down how long the visit took."""
        client, model = self.claims[0].agent, self.agent.model
        visit = (client.arrived, model.time - client.arrived)
        model.visits[client.request.priority].append(visit)
        super().on_complete()


class Doctor(Worker):
    """Leaves a normal patient for an urgent one, and goes on with it later."""

    def __init__(self, model):
        """Start with nobody treated."""
        super().__init__(model)
        self.started = {}  # the treatments that were interrupted

    def choose(self):
        """Take the next patient, or go on where the treatment stopped."""
        if self.is_busy or not self.model.clients:
            return
        patient = self.model.clients.take()
        if patient in self.started:
            self.started.pop(patient).resume()
        else:
            self.start_action(Treat(self, [patient]))

    def hurry(self):
        """Start with the first in line now, if the patient here is less urgent."""
        now, first = self.current_action, self.model.clients.first()
        if now and now.claims[0].priority < first.priority:
            self.started[now.claims[0]] = now
            self.interrupt_for(Treat(self, [self.model.clients.take()]))


class Work(Waiting):
    """One person, and a queue of clients."""

    kind_of_worker = Worker
    kind_of_queue = Queue

    def build(self):
        """Hire the person."""
        self.clients, self.idle = self.kind_of_queue(self), Queue(self)
        self.clients.observers += [self.write_down, self.call]
        self.worker = self.kind_of_worker(self)
        self.worker.on_idle(None)

    def call(self, what, request):
        """Call the first idle person when a client joins the queue."""
        if what == "joined" and self.idle:
            person = self.idle.take().agent
            self.schedule_event(person.on_idle, after=0, function_args=[None])

    def arrive(self):
        """Ask for the person."""
        Client(self)


class Breaks(Work):
    """One person, who takes breaks."""

    rate = 0.5
    kind_of_worker = TiredWorker


class Lab(Work):
    """One person, who tests up to four samples at once."""

    rate = 2.4
    kind_of_worker = LabWorker


class Emergencies(Work):
    """One doctor. 3 of every 7 patients are urgent, and don't wait for the others."""

    rate = 0.7
    kind_of_worker = Doctor
    kind_of_queue = PriorityQueue

    def arrive(self):
        """Ask for the doctor, at once if it's urgent."""
        Client(self, priority=int(self.random.random() < 3 / 7))
        self.worker.hurry()


# A clinic in which the doctors are people. Half of the patients also need one


class TreatInRoom(waiting.Serve):
    """Treat a patient, who gives the room back afterwards."""

    def __init__(self, doctor, patient):
        """Take a random time."""
        super().__init__(doctor, [patient.request])


class PatientForBoth(Patient):
    """Gets a room and a doctor at once."""

    def start(self):
        """Let the doctor do the rest."""
        self.count()
        doctor = self.request.got[self.model.doctors]
        doctor.start_action(TreatInRoom(doctor, self))


class IdleDoctor(Employee, Agent):
    """Waits until a request asks for somebody."""


class ClinicWithStaff(Clinic):
    """A request can also ask for somebody from the queue of idle doctors."""

    def build(self):
        """Hire the doctors, and put the rooms in."""
        self.idle = Queue(self)
        self.doctors = Staff(self, self.idle, PassingQueue(self))
        self.rooms = Resource(self, 3, PassingQueue(self))
        for _ in range(2):
            IdleDoctor(self).on_idle(None)

    def arrive(self):
        """Ask for everything at once."""
        if self.random.random() < 0.5:
            PatientForBoth(self, [self.doctors, self.rooms])
        else:
            Patient(self, [self.rooms])


class PatientInRoom(Patient):
    """Takes a room first, and waits there for a doctor."""

    def start(self):
        """Join the queue of the doctors."""
        self.model.clients.add(Request(self))


class ChoosingDoctor(Worker):
    """Treats the first patient who has a room."""

    def choose(self):
        """Take the next patient, if there is one."""
        if self.model.clients:
            patient = self.model.clients.take().agent
            patient.count()
            self.start_action(TreatInRoom(self, patient))


class ClinicRoomFirst(Clinic):
    """The same with only the parts of the design: first a room, and then a doctor."""

    call = Work.call

    def build(self):
        """Hire the doctors, and put the rooms in."""
        self.rooms = Resource(self, 3)
        self.clients, self.idle = Queue(self), Queue(self)
        self.clients.observers.append(self.call)
        for _ in range(2):
            ChoosingDoctor(self).on_idle(None)

    def arrive(self):
        """Ask for a room."""
        if self.random.random() < 0.5:
            PatientInRoom(self, [self.rooms]).kind = (0, 2)
        else:
            Patient(self, [self.rooms])


class PatientOfDoctor(Patient):
    """Waits for a doctor, who then asks for a room."""

    def __init__(self, model):
        """Join the queue of the doctors."""
        Agent.__init__(self, model)
        self.kind = (0, 2)
        self.request = Request(self)
        model.clients.add(self.request)


class RoomAskingDoctor(Worker):
    """Picks a patient, and then asks for a room."""

    def on_idle(self, previous):
        """Take the next patient, or wait until somebody calls."""
        if not self.model.clients:
            self.model.idle.add(Request(self))
            return
        first = self.model.clients.take()
        self.patient = first.agent
        self.patient.request = request(self.patient, self.treat, [self.model.rooms])
        self.patient.request.since = first.since

    def treat(self):
        """Start, now that there's a room."""
        self.patient.count()
        self.start_action(TreatInRoom(self, self.patient))


class ArrivalQueue(PassingQueue):
    """Who came to the clinic first goes first, also if they asked for a room later."""

    def order(self, request):
        """Sort by when the patient came."""
        return request.agent.unique_id


class ClinicDoctorFirst(Clinic):
    """The same with only the parts of the design: first a doctor, and then a room."""

    call = Work.call

    def build(self):
        """Hire the doctors, and put the rooms in."""
        self.rooms = Resource(self, 3, ArrivalQueue(self))
        self.clients, self.idle = Queue(self), Queue(self)
        self.clients.observers.append(self.call)
        for _ in range(2):
            RoomAskingDoctor(self).on_idle(None)

    def arrive(self):
        """Ask for a doctor, or for a room."""
        if self.random.random() < 0.5:
            PatientOfDoctor(self)
        else:
            Patient(self, [self.rooms])


# One of two is enough


class Gpus(Waiting):
    """A third of the jobs needs the first GPU, a third the second, a third takes either."""

    rate = 0.8

    def build(self):
        """Put the GPUs in."""
        self.gpus = [Resource(self, 1), Resource(self, 1)]

    def arrive(self):
        """Send in a job."""
        needs = self.rng.integers(3)
        if needs == 2:
            self.either()
        else:
            Patient(self, [self.gpus[needs]])

    def either(self):
        """Make one request, which stands in both queues."""
        Patient(self, self.gpus, one_of=True)


class TwoRequests(Patient):
    """Makes a request for each GPU, and uses the first one that it gets."""

    def __init__(self, model):
        """Ask for both."""
        super().__init__(model, model.gpus[:1])
        self.kind = (0, 2)
        self.other = request(self, self.start_other, model.gpus[1:])

    def start(self):
        """Use the first GPU."""
        self.use(self.other)

    def start_other(self):
        """Use the second GPU."""
        self.use(self.request)

    def use(self, other):
        """Start, unless the other GPU came first."""
        if self.model.cancels:
            other.release()
        elif other.granted and other._event is None:
            return
        super().start()


class GpusTwoRequests(Gpus):
    """The same with two requests, and the job cancels the other one itself."""

    cancels = True

    def either(self):
        """Make two requests."""
        TwoRequests(self)


class GpusNotCancelled(GpusTwoRequests):
    """The job also gets the other GPU, and keeps it until it's done."""

    cancels = False


class LargeJobs(Waiting):
    """Three GPUs. Half of the jobs needs two of them."""

    rate = 0.8
    kind_of_queue = Queue

    def build(self):
        """Put the GPUs in."""
        self.gpus = Resource(self, 3, self.kind_of_queue(self))

    def arrive(self):
        """Send in a job."""
        Patient(self, [self.gpus] * int(self.rng.integers(1, 3)))


class LargeJobsPassing(LargeJobs):
    """The same, but a job that can start may pass one that can't."""

    kind_of_queue = PassingQueue


class Charging(LargeJobs):
    """The same with amounts: cars that take 3.7 or 7.4 of the 11.1 kW, in whole watts."""

    power = 11_100
    cars = (3_700, 7_400)

    def build(self):
        """Put the charging station in."""
        self.station = Resource(self, self.power)

    def arrive(self):
        """Let a car come."""
        places = int(self.rng.integers(1, 3))
        car = Patient(self, {self.station: self.cars[places - 1]})
        car.kind = (0, places)


class ChargingInKilowatts(Charging):
    """The same, but 3.7 + 7.4 and 3.7 + 3.7 + 3.7 are a bit more than 11.1."""

    power = 11.1
    cars = (3.7, 7.4)


# Places that come and go


class Rider(Agent):
    """Takes a bike here, and leaves it at the other station."""

    def __init__(self, model, here, there):
        """Ask for a bike, and decide how long to wait, 2 on average."""
        super().__init__(model)
        self.here, self.there = here, there
        self.request = request(self, self.ride, [here.bikes])
        self.giving_up = model.schedule_event(self.remove, after=model.duration(2))

    def ride(self):
        """Take the bike, which leaves a free dock."""
        self.giving_up.cancel()
        self.move(self.here.bikes, self.here.docks)
        self.model.schedule_event(self.arrive, after=self.model.duration())

    def arrive(self):
        """Ask for a dock."""
        self.request = request(self, self.park, [self.there.docks])

    def park(self):
        """Leave the bike, which the next rider can take."""
        self.move(self.there.docks, self.there.bikes)
        self.remove()

    def move(self, used, new):
        """Use up what I asked for, and make a place of the other kind."""
        used.capacity -= 1
        self.request.release()
        new.capacity += 1


class Station:
    """Bikes, and docks without a bike."""

    def __init__(self, model, bikes, docks):
        """Put the bikes in."""
        self.bikes, self.docks = Resource(model, bikes), Resource(model, docks)


class Bikes(Waiting):
    """Two stations with four docks and three bikes. Most riders start at the first."""

    rate = 2.0
    first = 0.75  # the share of the riders who start there

    def build(self):
        """Put the stations in."""
        self.stations = [Station(self, 3, 1), Station(self, 3, 1)]
        for kind, resource in {
            ("bike", 0): self.stations[0].bikes,
            ("bike", 1): self.stations[1].bikes,
            ("dock", 1): self.stations[1].docks,
        }.items():
            resource.queue.observers.append(partial(self.left, kind))

    def left(self, kind, what, request):
        """Write down how long somebody waited."""
        if what == "left":
            self.visits[kind].append((request.since, self.time - request.since))

    def arrive(self):
        """Ask for a bike."""
        there = self.rng.random() < self.first
        Rider(self, self.stations[not there], self.stations[there])


class Charge(Action):
    """Charge a car. It can stop halfway."""

    def __init__(self, car):
        """Take a random time."""
        super().__init__(car, duration=car.model.duration())

    def on_interrupt(self):
        """Ask for a charger again, before the others, to go on where it stopped."""
        self.agent.ask(self.resume, priority=1)

    def on_complete(self):
        """Write down how long it took, and leave."""
        car = self.agent
        car.model.visits["car"].append((car.since, car.model.time - car.since))
        car.remove()


class Car(HasActions, Agent):
    """Waits for a charger."""

    def __init__(self, model):
        """Ask for a charger."""
        super().__init__(model)
        self.since, self.request = model.time, None
        self.ask(lambda: self.start_action(Charge(self)))

    def ask(self, callback, priority=0):
        """Ask for a charger. If there is one already, give it back."""
        if self.request:
            self.request.release()
        self.request = request(self, callback, [self.model.chargers], priority)


class Breakdowns(Waiting):
    """Three chargers, which all stop now and then."""

    rate = 1.5
    works, broken = 10, 2  # the mean times

    def build(self):
        """Put the chargers in."""
        self.chargers = Resource(self, 3, PriorityQueue(self))
        self.schedule_event(self.stop_chargers, after=self.duration(self.works))

    def stop_chargers(self):
        """Close, and plan the repair."""
        self.chargers.capacity = 0
        self.send_away()
        self.schedule_event(self.repair, after=self.duration(self.broken))

    def send_away(self):
        """Stop the cars that have a charger.

        shortcut: a car that got its charger at this very moment still starts.
        """
        for user in list(self.chargers.users):
            user.agent.interrupt_action()

    def repair(self):
        """Open again."""
        self.chargers.capacity = 3
        self.schedule_event(self.stop_chargers, after=self.duration(self.works))

    def arrive(self):
        """Send in a car."""
        Car(self)


class BreakdownsFinishFirst(Breakdowns):
    """The same, but cars that have a charger may finish."""

    def send_away(self):
        """Let them finish."""


# A group


class PatientWorker(Worker):
    """Starts when four samples wait, or when the first one waited long enough."""

    def choose(self):
        """Take up to four samples, if it's time."""
        clients = self.model.clients
        if clients and (
            len(clients) >= 4
            or self.model.time >= clients.first().since + self.model.longest
        ):
            taken = [clients.take() for _ in range(min(4, len(clients)))]
            self.start_action(waiting.Serve(self, taken))


class Batches(Work):
    """Machines that wait for a full batch, but not too long."""

    rate = 1.0
    longest = 2.0
    machines = 8

    def build(self):
        """Put the machines in."""
        self.clients, self.idle = Queue(self), Queue(self)
        self.clients.observers += [self.write_down, self.call]
        for _ in range(self.machines):
            PatientWorker(self).on_idle(None)

    def arrive(self):
        """Bring a sample, and look again when it has waited long enough."""
        client = Client(self)
        self.schedule_event(
            self.call,
            after=self.longest,
            priority=Priority.LOW,
            function_args=["joined", client.request],
        )
