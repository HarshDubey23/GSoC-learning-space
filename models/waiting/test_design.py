import statistics

import pytest
from mesa import Agent, Model

import design
import study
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
