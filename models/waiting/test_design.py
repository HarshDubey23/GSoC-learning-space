import math
import statistics
from functools import partial

import pytest
from mesa import Agent, Model

import design
import study
import study_design
import waiting
import waiting_design
from design import PriorityQueue, Queue, Resource, request
from waiting_design import PassingQueue


def waits(model, until=1500):
    """Run a model, and return for each agent since when and how long it waited."""
    model.run_until(until)
    kinds = {str(kind): sorted(visits) for kind, visits in model.visits.items()}
    queue = getattr(model, "queue", None)
    table = model.waits if queue is None else [wait[:2] for wait in queue.waits]
    return kinds, sorted(table)


@pytest.mark.parametrize("at_once", [False, True])
@pytest.mark.parametrize("name", study.EXACT)
def test_every_agent_waits_as_long_as_in_my_version(name, at_once, monkeypatch):
    monkeypatch.setattr(design, "AT_ONCE", at_once)
    for seed in range(3):
        kinds, table = waits(getattr(waiting_design, name)(rng=seed))
        right_kinds, right_table = waits(getattr(waiting, name)(rng=seed))
        assert kinds == right_kinds
        assert kinds or table
        if table:
            assert table == right_table


class PassingPriorityQueue(PassingQueue, PriorityQueue):
    pass


@pytest.mark.parametrize(
    ("doctors", "rooms", "works"),
    [
        (PriorityQueue, PriorityQueue, True),
        (PriorityQueue, Queue, False),
        (PassingPriorityQueue, PassingQueue, False),
        (PriorityQueue, None, True),  # one queue for both
    ],
)
def test_two_queues_with_other_rules_get_stuck(doctors, rooms, works):
    model = Model(rng=1)
    queue = doctors(model)
    doctor = Resource(model, 1, queue)
    room = Resource(model, 1, queue if rooms is None else rooms(model))
    started = []

    def patient(name, priority=0):
        agent = Agent(model)

        def start():
            started.append(name)
            model.schedule_event(agent.remove, after=1)

        agent.start = start
        request(agent, agent.start, [doctor, room], priority)
        model.run_for(0.1)

    patient("first")
    patient("normal")
    patient("urgent", priority=1)
    model.run_for(100)
    assert started == (["first", "urgent", "normal"] if works else ["first"])
    assert doctor.free == room.free == 1


def test_a_request_can_ask_for_a_person():
    for seed in range(3):
        people = waits(waiting_design.ClinicWithStaff(rng=seed))
        assert people == waits(waiting_design.Clinic(rng=seed))


def whole(model, mean=1):
    """Draw a whole number, so that a lot happens at the same time."""
    return float(model.rng.geometric(1 / (1 + mean)))


@pytest.mark.parametrize("ticks", [False, True])
def test_a_doctor_can_pick_a_patient_and_then_ask_for_a_room(ticks, monkeypatch):
    if ticks:
        monkeypatch.setattr(waiting_design.Clinic, "duration", whole)
        monkeypatch.setattr(waiting_design.Clinic, "rate", 8)
    for seed in range(3):
        doctor_first = waits(waiting_design.ClinicDoctorFirst(rng=seed))
        assert doctor_first == waits(waiting_design.ClinicWithStaff(rng=seed))


@pytest.mark.parametrize("doctor_first", [False, True])
def test_places_are_handed_out_when_all_doctors_are_idle(doctor_first):
    if doctor_first:
        clinic, patient = (
            waiting_design.ClinicDoctorFirst,
            waiting_design.PatientOfDoctor,
        )
    else:
        clinic = waiting_design.ClinicWithStaff

        def patient(model):
            waiting_design.PatientForBoth(model, [model.doctors, model.rooms])

    class SameTime(clinic):
        def duration(self, mean=1):
            return 1

        def arrive(self):
            pass

    model = SameTime()
    model.rooms.capacity = 2
    for _ in range(4):
        patient(model)
    waiting_design.Patient(model, [model.rooms])  # came last
    model.run_until(5)
    assert [wait for _, wait in model.visits[0, 2]] == [0, 0, 1, 1]
    assert [wait for _, wait in model.visits[0, 1]] == [2]


def test_places_that_are_handed_out_at_once_come_before_idle_doctors(monkeypatch):
    def mean_wait(seed):
        model = waiting_design.ClinicWithStaff(rng=seed)
        model.run_until(1500)
        return statistics.mean(time for _, time in model.visits[0, 2])

    later = [mean_wait(seed) for seed in range(8)]
    monkeypatch.setattr(design, "AT_ONCE", True)
    at_once = [mean_wait(seed) for seed in range(8)]
    assert statistics.mean(at_once) > statistics.mean(later)


@pytest.mark.parametrize("at_once", [False, True])
def test_one_request_for_either_is_the_same_as_two_with_one_cancelled(
    at_once, monkeypatch
):
    monkeypatch.setattr(design, "AT_ONCE", at_once)
    for seed in range(3):
        kinds, _ = waits(waiting_design.Gpus(rng=seed))
        two_kinds, _ = waits(waiting_design.GpusTwoRequests(rng=seed))
        assert kinds == two_kinds
        assert all(visits for visits in kinds.values())


def test_a_job_that_takes_either_gpu_keeps_only_one():
    model = Model(rng=1)
    gpus = [Resource(model, 1), Resource(model, 1)]
    job, other = Agent(model), Agent(model)
    started = []
    request(job, lambda: started.append("either"), gpus, one_of=True)
    request(other, lambda: started.append("second"), gpus[1:])
    model.run_for(1)
    assert started == ["either", "second"]
    assert [gpu.free for gpu in gpus] == [0, 0]
    job.remove()
    assert [gpu.free for gpu in gpus] == [1, 0]


def test_a_request_can_ask_for_two_places_of_a_resource():
    model = Model(rng=1)
    gpus = Resource(model, 3)
    started = []

    def job(name, need):
        agent = Agent(model)

        def start():
            started.append((name, model.time))
            model.schedule_event(agent.remove, after=1)

        agent.start = start
        request(agent, agent.start, [gpus] * need)

    job("large", 2)
    job("another large one", 2)
    job("small", 1)
    model.run_for(0.5)
    assert started == [("large", 0)]
    assert gpus.free == 1
    model.run_for(5)
    assert started[1:] == [("another large one", 1), ("small", 1)]
    assert gpus.free == 3


def test_amounts_wait_as_long_as_the_same_number_of_places():
    for seed in range(3):
        kinds, _ = waits(waiting_design.Charging(rng=seed))
        assert kinds == waits(waiting_design.LargeJobs(rng=seed))[0]
        assert len(kinds) == 2


def test_kilowatts_that_just_fit_are_too_much():
    """Adding them up exactly doesn't help, because 3.7 isn't exactly 3.7."""
    for cars in ([3.7, 3.7, 3.7], [3.7, 7.4]):
        assert math.fsum(cars) > 11.1
        assert sum(round(1000 * kilowatts) for kilowatts in cars) == 11_100


def test_two_jobs_that_need_most_of_the_memory_dont_get_stuck():
    """The jobs of 6 GB from the discussion, which each need a GPU as well."""
    model = Model(rng=1)
    memory, gpus = Resource(model, 8), Resource(model, 2)
    started = []

    def job(name, gigabytes):
        agent = Agent(model)

        def start():
            started.append((name, model.time))
            model.schedule_event(agent.remove, after=1)

        agent.start = start
        request(agent, agent.start, {memory: gigabytes, gpus: 1})

    job("first", 6)
    job("second", 6)
    job("small", 2)
    model.run_for(0.5)
    assert (memory.free, gpus.free) == (2, 1)
    model.run_for(5)
    assert started == [("first", 0), ("second", 1), ("small", 1)]
    assert (memory.free, gpus.free) == (8, 2)


def test_nobody_loses_a_place_if_there_are_fewer_and_new_places_are_handed_out():
    model = Model(rng=1)
    beds = Resource(model, 2)
    started = []
    patients = [Agent(model) for _ in range(4)]
    for number, patient in enumerate(patients):
        request(patient, partial(started.append, number), [beds])
    model.run_for(1)
    assert started == [0, 1]
    assert [user.agent for user in beds.users] == patients[:2]
    beds.capacity = 1
    patients[0].remove()
    model.run_for(1)
    assert started == [0, 1]
    assert (len(beds.users), beds.free) == (1, 0)
    beds.capacity = 3
    model.run_for(1)
    assert started == [0, 1, 2, 3]


@pytest.mark.parametrize("at_once", [False, True])
def test_no_bike_or_dock_gets_lost(at_once, monkeypatch):
    monkeypatch.setattr(design, "AT_ONCE", at_once)
    model = waiting_design.Bikes(rng=1)
    for _ in range(300):
        model.run_for(1)
        riding = [rider for rider in model.agents if rider.giving_up.CANCELED]
        parked = [station.bikes.capacity for station in model.stations]
        assert sum(parked) + len(riding) == 6
        for station in model.stations:
            assert station.bikes.capacity + station.docks.capacity == 4
            assert station.bikes.free >= 0
            assert station.docks.free >= 0


@pytest.mark.parametrize("at_once", [False, True])
def test_a_car_goes_on_first_after_a_breakdown(at_once, monkeypatch):
    monkeypatch.setattr(design, "AT_ONCE", at_once)
    model = Model(rng=1)
    model.visits = {"car": []}
    model.duration = lambda: 3.0
    model.chargers = Resource(model, 1, PriorityQueue(model))
    first = waiting_design.Car(model)
    waiting_design.Car(model)
    model.run_until(1)
    action = first.current_action
    model.chargers.capacity = 0
    waiting_design.Breakdowns.send_away(model)
    model.run_until(5)
    assert action.remaining_time == 2
    assert model.visits["car"] == []
    model.chargers.capacity = 1
    model.run_until(20)
    assert model.visits["car"] == [(0, 7), (0, 10)]


def test_a_batch_starts_when_it_is_full_or_has_waited_long_enough():
    model = waiting_design.Batches(rng=1)
    sizes = []
    start = waiting.Serve.on_start

    def on_start(action):
        sizes.append((len(action.claims), model.time - action.claims[0].since))
        start(action)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(waiting.Serve, "on_start", on_start)
        model.run_until(1000)
    assert {size for size, _ in sizes} == {1, 2, 3, 4}
    for size, waited in sizes:
        assert waited == pytest.approx(2) if size < 4 else waited <= 2


@pytest.mark.parametrize("name", ["Bikes", "Breakdowns", "Batches"])
def test_the_waits_are_close_to_the_exact_ones(name):
    runs = zip(*(study_design.new_means(name, seed) for seed in range(8)))
    for exact, found in zip(study_design.NEW[name].values(), runs):
        mean, error = study.with_error(found)
        assert abs(mean - exact) < 4 * error
