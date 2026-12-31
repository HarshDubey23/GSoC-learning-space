import statistics

import pytest
from mesa import Agent, Model

import exact
import study
import waiting
from blocks import Queue, Resource


def visitor(queue, *resources, **options):
    """An agent that asks for places and writes down when it got them."""
    agent = Agent(queue.model)
    agent.got = []
    agent.claim = queue.join(
        agent, lambda: agent.got.append(queue.model.time), resources, **options
    )
    return agent


def test_exact_agrees_with_known_cases():
    assert exact.lab(0.5, 1) == pytest.approx(exact.beds(0.5, 1))
    assert exact.two_wards(1.2, 2, 60) == pytest.approx(exact.beds(1.2, 2), rel=1e-5)
    assert exact.clinic(0.8, 2, 3, 1) == pytest.approx(exact.beds(0.8, 2), rel=2e-3)
    assert exact.clinic(1.2, 2, 3, 0) == pytest.approx(exact.beds(1.2, 3), rel=2e-3)
    assert exact.giving_up(2.4, 3, 1e9) == pytest.approx(exact.beds(2.4, 3), rel=1e-4)
    waits = exact.triage(2.4, 3, [0.2, 0.3, 0.5])
    mean = sum(share * wait for share, wait in zip([0.2, 0.3, 0.5], waits))
    assert mean == pytest.approx(exact.beds(2.4, 3))


@pytest.mark.parametrize("name", study.EXACT)
def test_models_match_the_exact_waits(name):
    runs = [study.means(name, seed, until=1500) for seed in range(8)]
    for right, found in zip(study.EXACT[name].values(), zip(*runs), strict=True):
        error = statistics.stdev(found) / len(found) ** 0.5
        assert abs(statistics.mean(found) - right) < 4 * error


@pytest.mark.parametrize("seed", range(5))
def test_places_are_never_lost_or_used_twice(seed):
    """Remove agents at random moments, whatever they are doing."""
    model = waiting.Clinic(rng=seed)
    queue = model.queue
    for _ in range(600):
        model.run_for(0.5)
        if model.agents and model.random.random() < 0.3:
            model.random.choice(list(model.agents)).remove()
        here = set(model.agents)
        granted = [agent.claim for agent in here if agent.claim.granted]
        for resource in (model.doctors, model.rooms):
            assert resource.in_use == sum(resource in c.resources for c in granted)
            assert resource.in_use <= resource.capacity
        assert {claim.agent for claim in queue} | {c.agent for c in granted} == here
        for claim in queue:  # nobody waits for places that are free
            assert any(r.in_use == r.capacity for r in claim.resources)
    model.remove_all_agents()
    assert model.rooms.in_use == model.doctors.in_use == len(queue) == 0
    assert not queue._claims


def test_a_removed_agent_makes_room_for_the_next():
    model = Model()
    queue, bed = Queue(model), Resource(1)
    first, second, third = (visitor(queue, bed) for _ in range(3))
    model.run_for(1)
    second.remove()
    first.remove()
    model.run_for(1)
    assert (first.got, second.got, third.got) == ([0], [], [1])
    assert queue.waits == [(0, 0, True), (0, 1, False), (0, 1, True)]


def test_an_agent_removed_before_its_turn_starts_is_not_called():
    model = Model()
    queue, bed = Queue(model), Resource(1)
    first, second = visitor(queue, bed), visitor(queue, bed)
    first.remove()
    model.run_for(1)
    assert (first.got, second.got, bed.in_use) == ([], [0], 1)


def test_releasing_twice_gives_one_place_back():
    model = Model()
    queue, beds = Queue(model), Resource(2)
    first, _, third, fourth = (visitor(queue, beds) for _ in range(4))
    first.claim.release()
    first.claim.release()
    model.run_for(1)
    assert (third.got, fourth.got, beds.in_use) == ([0], [], 2)


def test_everything_at_once_or_nothing():
    model = Model()
    queue, doctor, room = Queue(model), Resource(1), Resource(2)
    first, second = visitor(queue, doctor, room), visitor(queue, doctor, room)
    assert (doctor.in_use, room.in_use) == (1, 1)  # the second doesn't hold a room
    assert first.claim.granted and not second.claim.granted
    first.claim.release()
    assert second.claim.granted


def test_two_queues_can_share_a_resource():
    model = Model()
    bed = Resource(1)
    first, second = visitor(Queue(model), bed), visitor(Queue(model), bed)
    model.run_for(1)
    first.remove()
    model.run_for(1)
    assert (first.got, second.got) == ([0], [1])


def test_who_goes_first():
    model = Model()
    queue = Queue(model)
    names = {}
    for name, priority in zip("abcd", (0, 1, 0, 1), strict=True):
        names[queue.join(Agent(model), priority=priority)] = name
    first = queue.next()
    queue.put_back(first)  # goes back to its old place, not to the end
    assert "".join(names[claim] for claim in queue) == "bdac"


def test_changed_is_called_for_every_change():
    model = Model()
    lengths = []
    queue = Queue(model, changed=lambda: lengths.append(len(queue)))
    agents = [Agent(model) for _ in range(3)]
    for agent in agents:
        queue.join(agent)
    agents[1].remove()
    queue.next()
    assert lengths == [1, 2, 3, 2, 1]


@pytest.mark.parametrize(
    "kind, urgent, passes",
    [
        (waiting.StrictQueue, 0, False),
        (waiting.PassingQueue, 0, True),
        (waiting.PassingQueue, 1, True),
        (Queue, 0, True),
        (Queue, 1, False),
    ],
)
def test_who_may_pass(kind, urgent, passes):
    model = Model()
    queue, doctor, room = kind(model), Resource(1), Resource(1)
    here = visitor(queue, doctor)
    needs_both = visitor(queue, doctor, room, priority=urgent)
    only_room = visitor(queue, room)
    model.run_for(1)
    assert (needs_both.got, only_room.got) == ([], [0] if passes else [])
    here.remove()
    model.run_for(1)
    assert needs_both.got == ([] if passes else [1])


class TwoGroups(waiting.Hospital):
    """Nobody needs both, so the two groups shouldn't notice each other."""

    def arrive(self):
        doctor = self.random.random() < 0.5
        waiting.Patient(self, [self.doctors if doctor else self.rooms])


def test_groups_that_need_other_things_dont_hinder_each_other():
    means = {}
    for queue in (Queue, waiting.StrictQueue):
        runs = []
        for seed in range(8):
            model = TwoGroups(busy=0.66, queue=queue, rng=seed)  # 2.4 arrivals
            model.run_until(1500)
            runs.append(study.mean(model.visits[0, 1]))
        means[queue] = study.with_error(runs)
    mean, error = means[Queue]
    assert abs(mean - exact.beds(1.2, 2)) < 4 * error  # like two lines of their own
    assert means[waiting.StrictQueue][0] > 2 * mean


def test_an_interrupted_treatment_goes_on_where_it_stopped():
    model = waiting.Emergencies(rng=1)
    model.run_until(300)
    assert model.visits[1] and model.visits[0]
    done = len(model.visits[1]) + len(model.visits[0])
    waiting_now = {claim.agent for claim in model.queue}
    now = model.worker.current_action
    busy = {now.claims[0].agent} if now else set()
    assert set(model.agents) == waiting_now | busy | {model.worker}
    assert done > 150


def test_one_by_one_gets_stuck():
    for seed in range(3):
        treated = study.stuck(False, seed, until=600)
        assert max(treated) < 400
        assert max(study.stuck(True, seed, until=600)) > 590
