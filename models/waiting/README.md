# Waiting: which building blocks do queue models need?

In many models, agents wait for a bed, a charger or a doctor. Mesa has no building block for
that, so every model writes its own queue. The Mesa developers are discussing
[what they could add](https://github.com/mesa/mesa/pull/5437). I tried to find out what queue
models need, and how little is enough.

**Two small blocks were enough for eight kinds of waiting and three existing models:** a `Queue`
that knows who waits and for how long, and a `Resource` that only counts places. Together they
are 132 lines, in [blocks.py](blocks.py). This is a try-out, not a part of Mesa.

## Eight kinds of waiting

The mean wait of each model can be calculated, with a formula or a Markov chain
([exact.py](exact.py)), so I could check whether the blocks do the right thing:

| Model | What it needs | Exact | 60 runs |
| --- | --- | --- | --- |
| Three beds | places | 1.079 | 1.056 ± 0.017 |
| Triage: urgent, less urgent, normal | priority | 0.257 / 0.428 / 1.798 | 0.258 ± 0.002 / 0.430 ± 0.004 / 1.877 ± 0.040 |
| Patients who give up | leaving the queue | 0.240 | 0.237 ± 0.001 |
| Two wards, and patients keep their bed until the next one has a place | two places after each other | 0.520 | 0.507 ± 0.012 |
| Clinic, half of the patients need a doctor and a room | two places at once | 0.134 | 0.133 ± 0.002 |
| Somebody who takes breaks | a person who chooses | 3.000 | 3.037 ± 0.026 |
| A lab that tests up to four samples at once | taking several | 1.600 | 1.603 ± 0.014 |
| A doctor who leaves for an emergency: urgent, normal | going back to the old place in line | 1.429 / 4.762 | 1.421 ± 0.009 / 4.726 ± 0.079 |

For the emergencies it's the time until the patient leaves, since the treatment can stop halfway.
The last column has the standard error. No mean is more than about two standard errors off.

The first five wait for **places**. They ask for them, and the queue hands them out:

```python
def arrive(self):
    self.claim = queue.join(self, self.start, [doctors, rooms])  # both, or none yet


self.claim.release()  # leave the queue, or give the places back
self.remove()  # does the same
```

The last three wait for **a person**. That person is an agent, who chooses the next job:

```python
def look(self):
    if claim := queue.next():
        self.start_action(Serve(self, [claim]))
    else:
        self.start_action(Break(self))
```

## Three existing models

I also put the queue into models that others wrote, in place of their own:

| Model | Lines changed | Runs with the same result |
| --- | --- | --- |
| [mmc_queue](https://github.com/mesa/mesa-examples/tree/main/examples/mmc_queue) | 5 removed, 5 added | 12 of 12 (43,479 customers) |
| [Campus queue](https://github.com/mesa/mesa-examples/pull/622), where patience depends on the place in line | 9 removed, 6 added | 48 of 48 (3,840 students) |
| [EV charging](https://github.com/mesa/mesa-examples/pull/607), after rewriting it with the `Resource` of mesa/mesa#5437 | 7 removed, 8 added | 6 of 6 (3,034 waits) |

The first two have the same times for every customer. For EV charging I compared the collected
data and the total waiting time with the original.

## Why the queue comes first

A patient may need a doctor and a room at the same time. If both have their own queue, patients
get one of the two, and keep it while they wait for the other. That can go wrong for good. Here
half of the patients ask for the doctor first, and the others for the room:

![Patients treated over time: with two queues and a mixed order, all runs stop](stuck.png)

In all 20 runs, a moment came when two patients had a room, two others had a doctor, and nobody
could start. There was no error, the clinic just stopped. It doesn't happen if everybody asks in
the same order, but then you have to know that.

If the queue is separate from the resources, patients wait in one line for everything they need,
and get it all at once or not at all. AshNicolus found the same
[in another clinic](https://github.com/mesa/mesa/pull/5437).

The same queue also works for people who serve others. A doctor isn't a number of places: doctors
take breaks, help several patients at once, or leave one for an emergency. They only need to know
who is next.

## Who may pass whom?

With one line, a free room can stay empty because the first patient still waits for a doctor. May
the next one, who only needs a room, go first? I tried three rules in a hospital with two doctors
and two rooms, where 80% of the places are needed on average. 10% of the patients are urgent and
need both, the others need a doctor or a room. These are the mean waits in 60
runs of 4,000 units of time:

| Rule | Urgent, needs both | The others | Still waiting at the end |
| --- | --- | --- | --- |
| Nobody may pass | 0.66 ± 0.00 | 154.6 ± 4.4 | 726 |
| Everybody may pass | 2.08 ± 0.04 | 1.93 ± 0.03 | 7 |
| Only past the same priority | 0.66 ± 0.00 | 2.74 ± 0.05 | 7 |

If nobody may pass, the places stand empty so often that the line never stops growing. If everybody
may pass, the urgent patients pay for it: others keep taking the room or the doctor they wait for.
So the queue in `blocks.py` uses the third rule: **you can pass others with the same priority, but
nobody more urgent.** The others wait longer then, and the difference grows when
it gets busier.

## The same with the design from Mesa's discussion

quaquel described [a design with queues, requests, resources and employees](https://github.com/mesa/mesa/discussions/5449)
for Mesa 4.1 or later. [design.py](design.py) is how I understand it, and
[waiting_design.py](waiting_design.py) builds the eight models with it. In 48 runs with 114,200
waits, every agent waits exactly as long as with my two blocks.

Two other clinics were harder.

**The doctors are people.** Half of the patients need a doctor and a room, the others only a room.
A request can ask for several resources at once, but people aren't resources. If patients take a
room first and wait there for a doctor, they keep others out of the room. So I tried a request that
can also ask for somebody from the queue of idle employees (`Staff` in `design.py`). These are the
mean waits in 60 runs, with two doctors, three rooms and two patients per unit of time:

| | Needs both | Only a room |
| --- | --- | --- |
| Doctors are places, not people | 0.62 ± 0.01 | 0.42 ± 0.01 |
| First a room, then a doctor | 0.71 ± 0.01 | 0.62 ± 0.01 |
| First a doctor, then a room | 0.62 ± 0.01 | 0.42 ± 0.01 |
| A room and an idle doctor at once | 0.62 ± 0.01 | 0.42 ± 0.01 |
| The same, but places are handed out immediately | 0.71 ± 0.01 | 0.36 ± 0.01 |

In the last row, the room is free just before the doctor is idle, although it's the same time. So
the next patient who only needs a room gets it first. It works if places are handed out in an
event after `on_idle`.

If two doctors become idle at the same time, one event after the first `on_idle` is too early. Then
a patient who only needs a room can get the last one, just before the second doctor picks somebody
who came earlier. So places are handed out when everybody at that time is idle.

**First a doctor, then a room, doesn't need `Staff`.** The doctor picks a patient, and then asks for
a room (`ClinicDoctorFirst` in `waiting_design.py`). Nobody else waits longer because of that,
because these doctors can't do anything else without a room. Every patient waits exactly as long as
with `Staff`, if the queue for the rooms goes by who came to the clinic first. Two things to know:

- If a patient leaves while the doctor waits for a room, the model has to send the doctor on.
  Otherwise the doctor waits forever, without an error.
- If doctors can also do something without a room, asking for both at once is better.

**The queues have other rules.** Here a request stands in the queue of each resource, and starts
when it's first in all of them. If the doctor's queue goes by urgency and the room's queue by
arrival, two patients can each be first in one queue. Then nobody starts anymore, although the
doctor and the room are free. It can't happen if both resources share a queue.

A third case came from
[a question in the discussion](https://github.com/mesa/mesa/discussions/5449#discussioncomment-20957375).

**One of two is enough.** A third of the jobs needs the first GPU, a third the second, and a third
takes either one. A request can stand in several queues, so such a job makes one request for both
GPUs, and leaves the queues when it gets one of them (`one_of` in `design.py`). These are the mean
waits in 60 runs, with 0.8 jobs per unit of time:

| | Takes either | Needs a certain GPU |
| --- | --- | --- |
| Exact, with a Markov chain | 0.16 | 0.57 |
| One request | 0.16 ± 0.00 | 0.58 ± 0.01 |
| Two requests, and the job cancels the other one | 0.16 ± 0.00 | 0.58 ± 0.01 |
| Two requests, and nothing is cancelled | 0.49 ± 0.01 | 0.86 ± 0.01 |

**Two places of the same resource.** Half of the jobs needs two of the three GPUs, and asks for
`[gpus, gpus]`. That didn't work at first, because I only checked whether there was a free place, and
not how many. With 0.8 jobs per unit of time:

| | Needs two | Needs one |
| --- | --- | --- |
| In order of arrival: exact | 0.75 | 0.40 |
| 60 runs | 0.75 ± 0.01 | 0.40 ± 0.01 |
| Small jobs may pass large ones that can't start yet: exact | 0.74 | 0.11 |
| 60 runs | 0.76 ± 0.01 | 0.11 ± 0.00 |

**An amount.** Four of the 43 models below need an amount, such as 7.4 of the 50 kW at a station, and
so does [a model with GPU memory](https://github.com/mesa/mesa/discussions/5449#discussioncomment-21011775).
A request can ask for `{station: 7400}`, or for `{memory: 6, gpus: 1}`, and gets all or nothing.

Amounts should be **whole numbers**, so watts and not kilowatts. In kW, three cars of 3.7 don't fit in
11.1, because `fsum([3.7, 3.7, 3.7])` is 11.100000000000001. Nothing raises an error, but the lines get
longer. Here are cars that take 3.7 or 7.4 of the 11.1 kW, with 0.8 cars per unit of time, and a mean
charging time of 1:

| | Takes 7.4 kW | Takes 3.7 kW |
| --- | --- | --- |
| Exact | 0.75 | 0.40 |
| 60 runs, in W | 0.75 ± 0.01 | 0.40 ± 0.01 |
| 60 runs, in kW | 2.31 ± 0.04 | 1.95 ± 0.04 |

**Places that come and go.** To find more cases, I read the queues of [43 public Mesa
models](models.md). In 9 of them the number of places changes during the run, because something
breaks down, or because more people come to work. I built three examples:

- **Bikes.** You take a bike at one station, and leave it at another. Here 75% of the riders start at
  the first of two stations, so that one runs out of bikes, and the other runs out of docks.
- **Breakdowns.** All three chargers stop now and then, also for the cars that are charging. Those
  cars go first after the repair, and only need the rest of their time.
- **Batches.** A machine starts when four samples wait, or when the first one has waited for 2.

| | Exact | 60 runs |
| --- | --- | --- |
| Waiting for a bike at the first station | 1.334 | 1.336 ± 0.004 |
| Waiting for a dock at the second | 2.089 | 2.096 ± 0.013 |
| Breakdowns, until the car leaves | 2.344 | 2.362 ± 0.027 |
| Breakdowns, if cars that are charging may finish | | 1.810 ± 0.013 |
| Batches | 1.086 | 1.087 ± 0.002 |

The batches worked right away. The other two needed something new in `Resource`:

- **Its capacity can change.** That's also enough for the bikes: the rider gives the place back, and
  then there's one bike fewer here, and one more at the other station.
- **It knows who has a place** (`users`). When the chargers break down, those cars have to stop.

Resources still don't know about actions. A car that has to stop gives its place back in
`on_interrupt`, and asks for a new one to go on:

```python
def on_interrupt(self):
    self.agent.request.release()
    self.agent.request = request(self.agent, self.resume, [chargers], priority=1)
```

## What Mesa already has

Simulation software such as Arena has blocks for all of this. I compared them with Mesa, using
the [list in Rossetti's book](https://rossetti.github.io/RossettiArenaBook/13-FunctionsAndModulesInArena.html):

| Arena | In Mesa |
| --- | --- |
| Create, Schedule | `schedule_recurring` with a `Schedule` |
| Delay | `schedule_event`, or an `Action` |
| Dispose | `agent.remove()` |
| Decide, Assign, Variable | plain Python |
| Separate | create agents |
| Record | the data recorders, but not how long each agent waited |
| Batch | call `queue.next()` a few times |
| Queue | **missing** |
| Resource, Seize, Release | **missing** |

So a model doesn't need a set of flow blocks like Arena's. Most of it is ordinary Mesa code.

## Open questions

- **Who tells a person that somebody is waiting?** Here the client does. A queue could do it.
- **Not tried:** taking a place away for somebody more urgent, and speed.

## Run it

```bash
python study.py   # about two minutes, writes results.json
python study_design.py   # everything that I built with the design from the discussion
python figure.py
python -m pytest
```
