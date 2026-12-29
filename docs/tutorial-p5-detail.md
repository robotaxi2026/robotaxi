> This is the **detailed companion** to [`tutorial-p5.md`](tutorial-p5.md): same steps, same commands, same expected numbers, but with every idea explained from the ground up.

# Phase 5 Tutorial (Detailed): Simulating Robotaxis in SUMO

This is where the project comes alive. Up to now you have worked with *records of the past*: taxi trips that already happened (Phases 2–3) and a model that predicts how many pickups will happen next (Phase 4). In Phase 5 you build a **virtual Manhattan** in which a fleet of self-driving taxis ("robotaxis") picks up virtual passengers. Then you ask the computer: *how many robotaxis do we need?*

You will:
- turn real taxi trips into simulated passengers;
- put a fleet of robotaxis on the Manhattan road network;
- write the two "brains" that decide which taxi goes where:
  - a **reactive** dispatcher, which only reacts to passengers who are already waiting;
  - a **predictive** dispatcher, which also uses your Phase 4 forecasts to move empty taxis *before* passengers appear.

By the end, you have your first real answer: **how many robotaxis are needed**, with and without forecasting, on one test day.

> **Time needed:** a weekend. The code steps are quick, but full-day simulations take 20–50 minutes each, so plan to run batches in the background or overnight. Reading this detailed version carefully takes another 2–3 hours.

> 🧭 **How to use this document.** Each step has the same parts:
> 1. **What to do:** the exact command.
> 2. **What happens inside:** the code logic in plain words, with the file and function name (`file.py:function`) so you can open it and follow along.
> 3. **Why it matters:** how the step connects to the research question.
> 4. **A toy example**, always labelled *illustrative, not a real result*. Toy numbers are invented to make the idea clear. Never copy them into your paper.
> 5. **What can go wrong:** symptoms and fixes.
> 6. **What to check:** a checklist with the real numbers from the project's actual runs.

---

## Contents

- [Before you start](#before-you-start)
- [Background: the building blocks](#background-the-building-blocks)
- [Glossary](#glossary)
- [Step 1: Fix the simulation days before simulating](#step-1-fix-the-simulation-days-before-simulating-protocol)
- [Step 2: Turn trips into passengers and taxis (T5.1)](#step-2-turn-trips-into-passengers-and-taxis-t51)
- [Step 3: The controller and the reactive dispatcher (T5.2, T5.3)](#step-3-understand-the-controller-and-the-reactive-dispatcher-t52-t53)
- [Step 4: Calibrate the simulation against reality (T5.4)](#step-4-calibrate-the-simulation-against-reality-t54)
- [Step 5: Run a short simulation and read the results (T5.5)](#step-5-run-a-short-simulation-and-read-the-results-t55)
- [Step 6: The pilot: how big must the fleet be? (T5.6)](#step-6-the-pilot-how-big-must-the-fleet-be-t56)
- [Step 7: Predictive repositioning (T5.7)](#step-7-predictive-repositioning-t57)
- [Step 8: Find F_min for both strategies (T5.8)](#step-8-find-f_min-for-both-strategies-t58)
- [Lessons learned, in depth](#lessons-learned-in-depth)
- [Summary checklist, write-it-down list, review questions, hints](#phase-5-summary-checklist)

---

## Before you start

- Phases 2–4 are complete, and `pytest` passes.
- The SUMO container is running, and the environment is active:

```bash
cd /mnt/c/github/robotaxi
source .venv/bin/activate
docker compose up -d
```

What these three lines do:

| Command | Plain meaning |
|---|---|
| `cd /mnt/c/github/robotaxi` | Go to the project folder. All commands assume you are here (the "repo root"). |
| `source .venv/bin/activate` | Switch on the project's own Python, with the right library versions. After this, `python` means `.venv/bin/python`. |
| `docker compose up -d` | Start the **SUMO container** in the background (`-d` = "detached"). SUMO itself is never installed on your computer; it lives inside this container. |

> 💡 If you open a new terminal later, you must run `source .venv/bin/activate` again. If you see `ModuleNotFoundError: No module named 'traci'`, you forgot this.

### The big picture

```
 trips_clean (one day) ──► demand_generator ──► persons.rou.xml  (passengers asking for a taxi)
                           fleet_generator  ──► fleet.rou.xml    (N robotaxis)
                                                     │
 sumo_controller (Python, host) ◄──── TraCI ────► SUMO (Docker)
   every 30 simulated seconds:
     · read every taxi's position, state, and odometer
     · cancel requests that waited 10 minutes
     · park idle robotaxis
     · (predictive) move idle taxis toward forecast demand
     · send the best idle taxi to each waiting passenger
                                                     │
 performance.py ──► results/experiments/<run>.json  (service, waits, km, energy, CO₂)
```

Read it from top to bottom:
1. **Inputs.** Real trips from one day become a list of passengers. A separate file describes the taxis.
2. **The simulation.** SUMO moves every car along real Manhattan streets, second by second. A Python program (the "controller") watches and gives orders every 30 simulated seconds.
3. **Outputs.** When the day is over, a metrics script counts how many passengers were served, how long they waited, how far the taxis drove, and how much energy and CO₂ that cost. It saves everything in one JSON file per run.

---

## Background: the building blocks

> 📦 **Background: what is a traffic simulation?**
> A traffic simulator is a program that moves virtual vehicles along a virtual road network, following rules like speed limits, traffic lights, and "don't drive into the car in front". It does not draw a pretty 3D city; it keeps a list of every vehicle with its position and speed, and updates that list over and over. **SUMO** (Simulation of Urban MObility) is a free, open-source simulator widely used in transport research. It knows about taxis: it can hold "persons" who request a ride and "taxi" vehicles that can carry them.

> 📦 **Background: Docker and containers.**
> A **container** is like a sealed lunchbox for software: it contains a program plus everything it needs (the right libraries, the right versions), and it runs the same way on any computer. This project runs SUMO 1.29 in a container called `sumo` (defined in `docker-compose.yml`). Your Python code runs *outside* the container, on the "host" (your own computer). The folder `sumo_projects/` on the host is shared with the container, where it appears as `/projects`. That is why SUMO paths must be "container paths"; `src/simulation/sumo_server.py:to_container_path` translates them for you.

> 📦 **Background: client and server, and TraCI.**
> A **server** is a program that waits for instructions; a **client** is a program that sends them. Here SUMO is the server and your Python controller is the client. They talk over a network connection on a numbered **port** (8813, 8814, …), like two phones on numbered lines. The language they speak is **TraCI** (Traffic Control Interface). With TraCI, Python can ask "where is taxi7?" or say "taxi7, go pick up passenger p42", and tell SUMO "advance the clock by 30 seconds".

```
   HOST (your computer)                         DOCKER CONTAINER "sumo"
 ┌──────────────────────────┐   TraCI over   ┌───────────────────────────┐
 │ sumo_controller.py       │   port 8813    │ sumo -c run.sumocfg       │
 │  "advance to t=14,460 s" │ ─────────────► │  moves all vehicles       │
 │  "where are the taxis?"  │ ◄───────────── │  answers with positions   │
 │  "taxi7: fetch p42"      │ ─────────────► │  plans taxi7's route      │
 └──────────────────────────┘                └───────────────────────────┘
```

> 📦 **Background: the road network (edges and lanes).**
> SUMO stores a map as a **network file** (`manhattan.net.xml`, built in Phase 2 from OpenStreetMap). A road segment between two intersections is an **edge**: think "one block of one street, in one direction". Each edge has one or more **lanes**, numbered from the right starting at 0. The Manhattan network has 11,575 edges. Intersections are **junctions**; the short pieces of road *inside* a junction have IDs starting with `:` and you can't park on them. The network was trimmed to one **strongly connected component**, which means every edge can be reached from every other edge, so no taxi gets trapped on a dead-end one-way street.

> 📦 **Background: route files and vTypes.**
> SUMO reads its vehicles and persons from XML **route files** (`.rou.xml`). A **vType** (vehicle type) is a template that says what kind of vehicle something is: its class (`taxi`), how many people fit, its emissions or energy model, and extra devices (a taxi device, a battery device). Every taxi in a run is created from one vType, so changing the vType (EV vs gasoline) changes all of them at once.

> 📦 **Background: simulation time and steps.**
> SUMO has its own clock, in seconds. A **simulation step** is one tick of that clock; here a step is 1 second (`sumo.step_length_s: 1.0`). Simulation time is counted in seconds since midnight of the simulated day, so 04:00 is 14,400 s and 04:00 the next morning is 28 h × 3,600 = 100,800 s. The controller does not intervene every second. It tells SUMO "run until 30 seconds later" (`dispatch_period_s: 30`), then looks around and gives orders. A full day is about 2,900 of these 30-second rounds.

---

## Glossary

Terms from the short tutorial, plus everything else you will meet in this phase.

| Term | Plain meaning |
|---|---|
| **Request** | A passenger appearing at the historical pickup time and asking for a taxi. SUMO calls it a *reservation*. |
| **Dispatch** | Sending a specific idle taxi to a specific waiting request. |
| **Reposition** | Moving an idle (empty) taxi to another zone *before* passengers appear there, because the forecast says they will. |
| **Idle taxi** | A taxi with no passenger and no pickup job. It may be parked, or (for human taxis) circling. |
| **Service rate** | Share of requests that got picked up. 0.95 = 95%. |
| **Wait** | Minutes from request to pickup, for passengers who were picked up. |
| **Mean wait** | The ordinary average of all waits. |
| **Median (P50)** | The middle value: half the passengers waited less, half more. |
| **P90 (90th percentile) wait** | The wait that 90% of passengers beat. It describes the *unlucky* passengers. |
| **Cancellation** | A request with no taxi assigned after 10 minutes is removed and counted as unserved. |
| **F_min** | The smallest fleet that meets all three service targets (≥95% served, mean wait ≤5 min, 90th-percentile wait ≤10 min). |
| **Feasible fleet** | A fleet size that meets all three targets. |
| **Scenario (S0–S4)** | A combination of vehicle type, idle behaviour and dispatch rule (see table in Step 5). |
| **SUMO** | The traffic simulator. Runs in Docker. |
| **TraCI** | The remote-control language Python uses to talk to SUMO. |
| **Client / server** | Client sends orders (Python controller); server carries them out (SUMO). |
| **Port** | A numbered "line" for a network connection. One per parallel run (8813–8836). |
| **Container** | A sealed, portable box holding a program and its dependencies (here, SUMO). |
| **Edge / lane** | One directed road segment / one lane on it (lane 0 = rightmost). |
| **Junction** | An intersection. Internal junction edges start with `:`. |
| **Route file** | XML list of vehicles or persons for SUMO. |
| **vType** | Vehicle template: class, capacity, energy model, devices. |
| **Simulation step** | One tick of SUMO's clock (1 s here). |
| **Controller** | `sumo_controller.py`: the Python program that runs the 30-second loop. |
| **Subscription** | Asking SUMO to send certain values (position, street, odometer) for each taxi automatically every round, which is faster than asking one by one. |
| **Odometer** | Total distance a vehicle has driven (`getDistance`). |
| **Mileage ledger** | The controller's bookkeeping that splits every kilometre into categories (occupied, empty pickup, reposition, …). |
| **Routing / `findRoute`** | Asking SUMO for the quickest path between two edges and its estimated travel time. |
| **ETA** | Estimated time of arrival: how long a taxi needs to reach the passenger. |
| **ETA correction** | A multiplier that fixes the router's systematically too-optimistic ETAs. |
| **Calibration** | Tuning a model so its output matches real measurements. |
| **Speed factor** | A multiplier on every taxi's speed (1.0 = drive at the speed limit; 0.8 = 80% of it). |
| **Time bucket** | One of five time-of-day groups: night (00–06), weekday AM peak (07–10), weekday PM peak (16–20), weekday off-peak (other weekday hours), weekend (06–24 Sat/Sun/holidays). Defined in `src/data/travel_matrix.py:time_bucket`. |
| **Median ratio** | The middle value of many "SUMO time ÷ real time" ratios. 1.0 = SUMO matches reality on a typical trip. |
| **Train / validation / test day** | Chronological data split. Train ≤ 28 Feb, validation 1–7 Mar, test 8–31 Mar. Simulations run **only** on test days. Tuning (like the ETA correction) uses validation days. |
| **Paired design** | Every scenario on the same day gets exactly the same passengers, so differences come from the strategy, not from luck. |
| **Random seed** | A starting number for the random number generator. Same seed → same "random" choices every time. The project seed is 42. |
| **Teleport** | SUMO's emergency rule: a vehicle stuck for 300 s is jumped forward along its route. Counted in `teleports`. |
| **Regenerative braking** | An EV's motor works as a generator when slowing down, putting energy back into the battery. |
| **kWh / kWh per mile** | Kilowatt-hour: a unit of energy (1 kW for 1 hour). kWh per mile = energy efficiency. |
| **Net battery energy** | Energy consumed minus energy regenerated. |
| **SOC (state of charge)** | Battery fullness, 0–100%. Runs start at 90%; below 15% counts as "needs charging". |
| **CO₂ per trip** | Total kg CO₂ of the fleet ÷ number of served passengers. |
| **HBEFA4** | The gasoline-car emissions model SUMO uses for the conventional taxi (S0). |
| **Grid emission factor** | kg CO₂ per kWh of electricity generated in NYC (EPA eGRID, NYCW subregion): 0.39212. |
| **Empty share (empty ratio)** | Fraction of all distance driven with no passenger aboard. |
| **Utilization** | Fraction of fleet time spent carrying passengers. |
| **Bisection / k-section search** | Finding a boundary by repeatedly testing points between a "fail" and a "pass" value and shrinking the gap. |
| **Parallel runs** | Several simulations at the same time, each with its own SUMO server and port. |
| **Caching by `run_id`** | A run whose result JSON already exists is not re-run; the saved result is reused. |
| **Run ID** | A name that encodes a run's settings, e.g. `2025-03-19_S3_F265_f0.1_s42`. |
| **Gate (G4)** | A go/no-go checkpoint in the project plan. |
| **Observed / Estimated / Simulated** | Evidence labels: taken directly from TLC data / calculated from data plus assumptions / produced by SUMO. |

---

## Step 1: Fix the simulation days before simulating (protocol)

### What to do

Open `config/experiment_config.yaml` and find `split.sim_days`:

```yaml
sim_days: ["2025-03-08", "2025-03-10", "2025-03-19", "2025-03-20",
           "2025-03-21", "2025-03-23", "2025-03-25", "2025-03-27"]
pilot_day: "2025-03-19"
```

There is no command to run in this step; you only read and understand.

### What happened (and when)

These were chosen **by a random rule, before running any simulation**: one random Monday, Tuesday, Wednesday, Thursday and Friday, one extra weekday, one Saturday and one Sunday, using the project seed (42). The result is **8 (Sat), 10 (Mon), 19 (Wed), 20 (Thu), 21 (Fri), 23 (Sun), 25 (Tue) and 27 (Thu) March 2025**. The **pilot day** (the one day used for all of Phase 5's tests) is **Wednesday 19 March**.

31 March is excluded because its **service day** (04:00 → 04:00) would need 1 April data. Why 04:00? Taxi demand is lowest in the early morning, so starting the "day" at 04:00 means the simulation starts in the quietest period instead of cutting through the busy midnight hours. But it also means the 31 March service day ends at 04:00 on 1 April, and you never downloaded April data.

The rule was recorded in two places: the config (`split.sim_days`, `pilot_day`) and the research protocol (§3.3).

> 📦 **Background: why pre-register anything?**
> Imagine you ran simulations on all 24 test days and then reported the 8 days where predictive dispatch looked best. Your result would be biased, even if you didn't mean it. This is called **cherry-picking**. Writing down the rule (and the resulting days) *before* any simulation removes that temptation, and anyone can check that you followed it. Scientists call this **pre-registration**.

### Why the mix of weekdays and weekends?

Demand patterns differ: weekdays have morning and evening commute peaks; weekends have a later, flatter pattern and late-night activity. A fair test should cover both. Six weekdays and two weekend days roughly mirror the 5:2 ratio of a normal week.

> 🔬 **Why it matters:** if you picked days *after* seeing results, you could accidentally choose days that favour your hypothesis. Fixing them first keeps the experiment honest.

### What to check

- [ ] You can explain why the days are chosen in advance and why 31 March is excluded.
- [ ] All 8 days are in the **test** period (8–31 March), so the forecasting model never saw them.

---

## Step 2: Turn trips into passengers and taxis (T5.1)

### What to do

```bash
python -m src.simulation.demand_generator
```

### What happens inside

**Demand** (`src/simulation/demand_generator.py:sample_requests`):

1. **Pick the day's trips.** Read `trips_clean.parquet` (the cleaned trips from Phase 2) and keep every trip with a pickup between **04:00 on the day and 04:00 the next morning** (`service_window`).
2. **Sort** them by pickup time.
3. **Keep a random 10%** of them (`simulation.demand_sample_frac: 0.10`), with a fixed seed. Simulating all ~100,000 trips a day would be far too slow; 10% gives about 10,000 passengers.
4. **Choose streets.** For each passenger, choose a random street (edge) in the pickup zone and one in the drop-off zone, from `zone_edges.json` (built in Phase 2). **Longer streets are more likely to be chosen**, because a long block has more doorways where people could hail a taxi. If the drop-off edge happens to equal the pickup edge, it tries again (up to 10 times), because a ride needs two different streets.
5. **Convert times.** The pickup time becomes `request_s`, seconds since midnight of the day.

`write_persons` then writes each passenger into `persons.rou.xml` as one line like this (the format is real; the specific values here are made up):

```xml
<person id="p0" depart="14412"><ride from="EDGE_A" to="EDGE_B" lines="taxi"/></person>
```

This says: "person p0 appears at 14,412 s (about 04:00:12) on street EDGE_A and wants a taxi (`lines="taxi"`) to street EDGE_B."

> 📦 **Background: random sampling with a seed.**
> Computers can't produce truly random numbers; they use a formula that produces numbers that *look* random, starting from a **seed**. Same seed → exactly the same sequence. The project uses `day_rng(seed, day, stream)`, which creates a separate random stream for each purpose:
>
> | Stream | Used for |
> |---:|---|
> | 1 | which 10% of trips to keep |
> | 2 | which pickup and drop-off streets |
> | 3 | where taxis start (fleet placement) |
> | 4 | which street a repositioned taxi drives to |
>
> Separate streams mean that, for example, changing the fleet size (stream 3) can never change which passengers exist (stream 1).

**Fleet** (`src/simulation/fleet_generator.py`):

- `zone_weights` computes each zone's share of all pickups **in the training period** (≤ 28 Feb). `place_fleet` then places each taxi in a zone drawn with those probabilities, and on a street within the zone (again weighted by length). Using the simulated day's *own* demand would be peeking: a real operator in the morning can't know that day's demand in advance.
- `write_fleet` writes `fleet.rou.xml`. Taxis depart spread over the first minute (`depart = begin + (i % 60)`) so SUMO isn't asked to insert hundreds of cars at the same instant.
- `vtype_xml` writes the vType. Two details matter a lot (see the lessons section): `device.taxi.end = 1e7` (disables SUMO's 8-hour taxi shift), and for EVs a huge battery capacity (1e9 Wh) so SUMO never strands a car. The *real* state of charge is calculated afterwards against a 60 kWh battery.
- `write_sumocfg` writes `run.sumocfg`, SUMO's settings file for this run: which network and route files, start and end time, `time-to-teleport 300`, the taxi dispatch algorithm (`traci`, meaning "Python decides"), and which output files to write.

All these files go to `sumo_projects/manhattan/runs/<run_id>/`. (The demand generator command above only *prints* the sample; the files are written when a real run starts, in `sumo_controller.py:prepare_run`.)

### Toy example (illustrative, not a real result)

Suppose a day had only 50 trips. With a 10% sample, `n = round(0.10 × 50) = 5` trips are drawn. If zone 161 has three streets of 100 m, 300 m and 600 m, a passenger in zone 161 is placed on them with probabilities 10%, 30% and 60%.

### Why it matters

> 💡 **Paired design:** every scenario on the same day gets *exactly the same passengers*. Differences between scenarios then come from the dispatching, not from luck.

Think of a fair race: every runner runs the same course on the same day. If reactive dispatch got an easier set of passengers than predictive, you couldn't tell whether the strategy or the passengers made the difference. Pairing also makes the statistics stronger in Phase 6 (paired tests compare day by day).

### What can go wrong

| Symptom | Likely cause | Fix |
|---|---|---|
| `FileNotFoundError ... trips_clean.parquet` | Phase 2 pipeline not run | `python -m src.data.pipeline` |
| `KeyError` for a zone number | `zone_edges.json` missing or out of date | `python -m src.simulation.zone_edges` |
| Request count different from 10,314 | Changed seed, sample fraction, or cleaning rules | Check `seed`, `demand_sample_frac`, and the cleaning log |

### What to check

- [ ] The output says **10,314 requests** on 2025-03-19.
- [ ] `pytest -q tests/test_simulation.py` passes (6 tests). It checks:
  - the 10% count is right;
  - every street exists in the network (and is in the right zone);
  - the same seed gives identical passengers (and different days differ);
  - fleet placement is valid;
  - every taxi-usable edge has a zone;
  - the calibration values are present in the config.

---

## Step 3: Understand the controller and the reactive dispatcher (T5.2, T5.3)

### Part A: the reactive dispatcher

Open `src/dispatch/reactive.py`. The whole reactive strategy is one function, `assign_reactive`:

1. Take waiting requests **oldest first** (sorted by how long they've waited).
2. Find the **6 nearest idle taxis** by straight-line distance (`shortlist`).
3. Ask SUMO's router how long each would take to reach the passenger (the ETA).
4. Pick the fastest, **but only if it can arrive before the passenger has waited 10 minutes**. The remaining time is the request's **budget**: `budget = 600 s − time already waited`.
5. Never use the same taxi twice in one round (the chosen taxi is removed from `available`).

A request with no feasible taxi stays **pending**; it gets another chance 30 seconds later, and is cancelled by the controller once it has waited 10 minutes.

**Why "6 nearest by straight line" first?** Asking the router for a travel time is slow (it searches the road network). Checking all idle taxis for every passenger would take far too long. Straight-line distance is instant and usually ranks taxis well, so it's used to make a short list; the router then gives the real road-based ETA for only those 6. (The plan originally said "top 5 by zone matrix"; straight-line distance between actual positions was used instead because it also ranks taxis *inside* the same zone. This is a recorded deviation.)

**The speed-up (lower bound).** A taxi can never arrive faster than "straight-line distance ÷ fastest speed on the network". If even that optimistic time exceeds the budget, the taxi (and every farther one in the sorted list) is hopeless, so the loop stops without calling the router. This changes *no decisions*, only saves time; a test (`test_lower_bound_skips_without_changing_decision`) proves it.

### Toy example: one dispatch round (illustrative, not a real result)

Two passengers are waiting; three taxis are idle.

| Passenger | Waited | Budget (600 s − waited) |
|---|---:|---:|
| P1 | 8 min = 480 s | 120 s |
| P2 | 1 min = 60 s | 540 s |

Router ETAs (seconds):

| | T1 | T2 | T3 |
|---|---:|---:|---:|
| to P1 | 150 | 100 | 400 |
| to P2 | 200 | 90 | 300 |

1. **P1 first** (oldest). Feasible taxis: only T2 (100 ≤ 120). Assign **T2 → P1**.
2. **P2.** T2 is taken. T1 (200) and T3 (300) are both within 540; T1 is faster. Assign **T1 → P2**.
3. T3 stays idle.

Notice: T2 was also the best taxi for P2 (90 s), but P1 got it because P1 had waited longer and had no other option. That's what "oldest first" buys you: fairness to passengers who are about to be cancelled. And if P1's budget had been only 60 s, *no* taxi would be feasible; P1 would stay pending and likely be cancelled, rather than being sent a taxi that arrives too late.

### Testing it without SUMO

`reactive.py` contains **no SUMO code**. It takes plain Python objects (`Request`, `Taxi`) and a function that returns ETAs. So it can be tested with made-up taxis and passengers, in milliseconds:

```bash
pytest -q tests/test_dispatch.py
```

- [ ] **17 passed**. They break down as: 7 reactive tests (nearest wins, oldest first and no double assignment, infeasible ETA skipped, unreachable taxi skipped, only idle taxis, shortlist sorting, empty inputs), 7 predictive tests (Step 7), 1 lower-bound test, and 2 fleet-optimizer tests (Step 8).

> 💡 **Design principle: keep the "brain" separate from the "body".** The decision logic (`src/dispatch/`) never touches TraCI; only `src/simulation/` does. That is why you can trust the logic: it is tested on its own, with situations you design.

### Part B: the controller

Open `src/simulation/sumo_controller.py` and find `run_simulation`, then the main `while t < stop_s:` loop.

**Before the loop:** `prepare_run` writes all input files; `start_sumo` (in `sumo_server.py`) starts SUMO in the container and connects. It retries until SUMO really answers a `getVersion()` "handshake" (see "What can go wrong").

**Each round (every 30 simulated seconds):**

```
            ┌───────────────────────────────────────────────────────────┐
            │  t = t + 30 s ;  SUMO simulates 30 one-second steps        │
            └───────────────────────────┬───────────────────────────────┘
                                        ▼
  1. READ      positions, street, odometer of every taxi (subscriptions)
               taxi states: idle / pickup / occupied (getTaxiFleet)
               all taxis still there? if not → stop with an error
                                        ▼
  2. LEDGER    distance since last round → booked to last round's state
                                        ▼
  3. SPEED     new time bucket? → set every taxi's speed factor
                                        ▼
  4. PARK      (robotaxis S2–S4) park each newly idle taxi
                                        ▼
  5. CANCEL    unassigned request waited ≥ 10 min → remove, log as dropped
                                        ▼
  6. REPOSITION (predictive S3/S4, only at :00 and :30) move idle taxis
                                        ▼
  7. DISPATCH  assign_reactive(...) → unpark the taxi → dispatchTaxi
                                        ▼
            stop when the last request time has passed and no persons remain
            (or after a 1-hour "drain" period at most)
```

(The short tutorial lists these as six things; reading and ledger are separated here.)

Some details worth knowing:

- **ETA formula.** In `eta_fn`, the ETA is `findRoute(...).travelTime ÷ speed factor × ETA correction`. Dividing by the speed factor converts "time at the speed limit" into "time at the calibrated speed"; multiplying by the ETA correction fixes the router's optimism (Step 4b).
- **Cancellation only applies to unassigned requests.** `getTaxiReservations(3)` returns reservations that are new or not yet assigned. Once a taxi has been dispatched to a passenger, that passenger is *not* cancelled, even if the taxi turns out to be slow. That's why `wait_max_min` in a result can be above 10 minutes (e.g. 22.62 min in the S2 400-taxi run).
- **Subscriptions start at begin + 60 s**, after every taxi has been inserted (they depart over the first minute).
- **Safety check.** If fewer taxis report than were created, the controller raises `RuntimeError: ... taxis left the simulation`. This was added after the 8-hour shift bug (see lessons).

### A passenger's life

```
 request_s            dispatch                     pickup                drop-off
    │  waiting, no taxi   │   taxi driving to you     │   riding (occupied)   │
────●─────────────────────●───────────────────────────●───────────────────────●──► time
    │◄──────────────── wait (wait_s, in personinfo) ─►│
    │                     │◄── taxi's empty_pickup km ►│◄── taxi's occupied km ►│
    │
    └── if NO taxi assigned by request_s + 10 min:
        ✖ cancelled at the next 30-s round  →  counted in n_dropped (unserved)
```

### The mileage ledger

The controller keeps a **mileage ledger**, splitting every kilometre each taxi drives into:

| Category | Meaning |
|---|---|
| `occupied` | Carrying a passenger |
| `empty_pickup` | Driving to a passenger |
| `reposition` | Sent by the predictive dispatcher |
| `cruise` | Circling while idle (human taxis, S0/S1) |
| `idle_other` | Brief movement before parking |

How a kilometre is booked (code block "2. mileage ledger"): each round, for each taxi, `delta = odometer now − odometer last round`. The delta goes to the category of the taxi's state **at the last round** (because that's what it was doing while it drove those metres), checked in this order:

```
 last state = pickup?            → empty_pickup
 last state = occupied?          → occupied
 taxi on a repositioning trip?   → reposition
 scenario cruises (S0/S1)?       → cruise
 otherwise                       → idle_other
```

Everything except `occupied` counts as **empty** distance. The ledger is checked against SUMO's own odometer total (`km_odometer` in the JSON): in the first smoke run they matched exactly (419.2 km).

### What can go wrong

| Symptom | Cause | Fix |
|---|---|---|
| `RuntimeError: SUMO did not answer on port 8813 within 60s` | Container not running | `docker compose up -d` |
| Connection accepted then dropped | Docker's port proxy accepts connections before SUMO is listening | Already handled: always connect through `start_sumo()`, which retries the handshake |
| Next run hangs on a port | An orphaned SUMO server from a crashed run (it ignores normal stop signals) | `python -c "from src.simulation.sumo_server import stop_all_sumo; stop_all_sumo()"` (only if you started those runs) |
| `traci` version error | Host `traci`/`sumolib` don't match the container's SUMO 1.29.0 | Re-pin them |

### What to check

- [ ] 17 dispatch tests pass.
- [ ] You can trace one round of the loop in the code and name the function for each box in the diagram.
- [ ] You can explain why a passenger can wait longer than 10 minutes and still count as served.

---

## Step 4: Calibrate the simulation against reality (T5.4)

An empty SUMO network is not real Manhattan traffic. There are no delivery trucks, no double-parked cars, no jaywalkers, and the traffic-light timings are SUMO's guesses. Without calibration, simulated taxis would be unrealistically fast or slow, and every result (waits, fleet size) would be wrong.

> 📦 **Background: what is calibration?**
> Calibration means adjusting a model's settings until its output matches real measurements. A bathroom scale that always reads 2 kg too high can be calibrated by subtracting 2 kg. Here the "real measurement" is how long real taxi trips took (**Observed**, from TLC records), and the "setting" is how fast simulated taxis drive.

Phase 5 calibrates two separate things:

| What | Fixes | Script | Fitted on |
|---|---|---|---|
| **Speed factor** | How fast taxis *drive* in SUMO | `calibrate_speed.py` | 500 probe trips per bucket from train + validation days |
| **ETA correction** | How wrong the dispatcher's *estimates* are | `fit_eta.py` | One full simulated validation day (5 March) |

### 4a. Speed factors

```bash
python -m src.simulation.calibrate_speed      # ~5 minutes
```

**What happens inside** (`calibrate_speed.py:main`):

1. **`sample_probes`:** draws **500 real trips per time bucket** from the train and validation period (never test days). For each trip it looks up the real median travel time for that zone pair and bucket from the Phase 2 **travel matrix** (only cells marked `observed`, not estimated ones). Pickup and drop-off streets are chosen inside the zones exactly as in the simulation.
2. **`run_probe`:** writes all ~2,500 probe trips as ordinary cars into one SUMO run (no controller needed), one departure every 3 seconds so they hardly get in each other's way. Each bucket's cars use that bucket's current speed factor. SUMO reports each car's travel time.
3. **Compare:** for each probe, `ratio = SUMO time ÷ real median time`. For each bucket, take the **median ratio**.
4. **Adjust:** `new factor = old factor × median ratio`. If SUMO is too slow (ratio > 1), the factor goes up; if too fast, it goes down.
5. **Repeat** until every bucket is within ±5% (an inner target, leaving margin for the ±10% acceptance), up to 6 iterations. It converged in 5 (iterations 0–4).
6. Save the history to `results/tables/sumo_calibration.csv` and the factors into the config (`sumo.speed_calibration`).

During a real run, the controller applies the right factor with `vehicle.setSpeedFactor` whenever the time bucket changes.

> 📦 **Background: why the median, not the mean?**
> Some real trips are extreme: a taxi stuck behind an accident for 40 minutes. One such trip can drag the mean a lot. The median only cares about the middle value, so a few weird trips can't distort it. Statisticians call it **robust**.

**Toy example (illustrative, not a real result).** Start with factor 1.0 for some bucket. Five probes give ratios 0.7, 0.8, 0.8, 0.9, 1.6. The median is 0.8 (SUMO is 20% faster than reality on a typical trip). New factor = 1.0 × 0.8 = 0.8: taxis now drive at 80% of the speed limit. Re-run; suppose the new median ratio is 0.98: within ±5%, stop.

**Real result:**

| Bucket | Speed factor | SUMO ÷ real (median) |
|---|---:|---:|
| Night | 1.526 | 1.033 |
| Weekday AM peak | 0.762 | 0.987 |
| Weekday PM peak | 0.731 | 0.995 |
| Weekday off-peak | 0.809 | 0.986 |
| Weekend | 0.902 | 0.998 |

The correlation between SUMO and real times across individual probes is r = 0.74–0.79. A median ratio near 1 means "right on a typical trip"; the correlation tells you how well SUMO also gets the *differences* between trips (short vs long, easy vs hard routes). 0.74–0.79 is a reasonably strong, not perfect, agreement; individual trips still vary.

Evidence labels: the TLC medians are **Observed**; the SUMO probe times are **Simulated**; the factors are fitted parameters derived from both.

> 🤔 **Why is the night factor above 1?** At night, SUMO taxis were *slower* than real ones, so the factor *speeds them up* above the speed limit. SUMO guesses traffic-light timings without the coordinated "green waves" of Manhattan avenues (a green wave lets a car hit green after green; *needs verification* as a cited fact for your paper), and real night-time taxis often drive above the speed limit. The factor corrects for both. It means the factors absorb **signal artefacts** as well as congestion. Mention this honestly as a limitation.

**What can go wrong**

| Symptom | Cause | Fix |
|---|---|---|
| `SystemExit: calibration did not converge within tolerance` | A bucket still outside ±10% after 6 iterations | Check the probes (are many dropped?) and the travel matrix |
| Factors changed after a re-run | Config values are rewritten every time | Re-running calibration changes every later result. Archive stale `results/experiments/*.json`, or the cache will mix old and new |

**What to check**

- [ ] Every ratio is within **±10%** of 1. They're actually within 3.3%.
- [ ] `sumo.speed_calibration` in the config contains the five factors.

### 4b. ETA correction

The dispatcher estimates arrival times with SUMO's router, which ignores much of the waiting at lights and turns. Real pickups (in the simulation) took about **1.8× longer** than predicted by day, and **2.7×** at night.

Why does this matter? The reactive rule only assigns a taxi if its ETA fits in the 10-minute budget. If ETAs are too optimistic, the dispatcher sends taxis that *look* like they'll make it but don't, so passengers wait more than 10 minutes. Before this correction, the first runs showed exactly that: waits above the 10-minute limit, with actual ÷ predicted at a median of 2.0.

```bash
python -m src.simulation.fit_eta              # one full simulated day, ~12 minutes
```

**What happens inside** (`fit_eta.py:main`):

1. **Safety check:** `assert day <= val_end, "must not use a test day"`. The script refuses to run on a test day.
2. Run one full day of S2 with 450 taxis on **5 March, a validation day, never a test day**, with the ETA correction **switched off** (`no_eta_correction`).
3. Every dispatch is logged in `dispatch_log.csv`: the time `t`, the taxi, the passenger, the predicted `eta_s`, and the bucket.
4. Join with `personinfo.xml` (SUMO's per-passenger output) to get the actual pickup time. For each dispatch: `ratio = (actual pickup time − dispatch time) ÷ predicted ETA`.
5. The **median ratio per bucket** becomes `sumo.eta_correction` in the config. 5 March is a Wednesday, so it has no weekend hours; the weekend value is the median of the other four.

**Real result** (`results/tables/sumo_eta_correction.csv`, config):

| Bucket | Dispatches | Median ratio = correction |
|---|---:|---:|
| Night | 285 | 2.721 |
| Weekday AM peak | 1,454 | 1.746 |
| Weekday PM peak | 3,517 | 1.788 |
| Weekday off-peak | 6,413 | 1.829 |
| Weekend | (none) | 1.809 (median of the others) |

That fitting run itself: 450 taxis, 11,669 requests, 100% served, mean wait 4.38 min, 12.1 min wall time (Simulated).

> 📦 **Background: why a validation day?**
> The test days are your "final exam". If you tune anything on them, the exam is no longer fair: the model has seen the questions. The ETA correction is a tuned number, so it must be fitted on data the final results don't use. Validation days (1–7 March) exist exactly for this.

**How to see that it works.** Every result JSON has `eta_ratio_median`: actual ÷ predicted pickup time *after* correction. In the fitting run (correction off) it is 1.82; in the corrected pilot runs it is close to 1 (for example 1.05 in the S2 400-taxi run, 1.02 in the S3 265-taxi run). The estimates are now right on a typical dispatch.

> 📖 **Lesson:** the first attempt estimated this correction a different way and got 2.5–3.9×, which would have over-corrected. Measuring the *exact* thing you want to correct (the dispatcher's own estimates) beats a clever shortcut. (Full story in the lessons section.)

**What to check**

- [ ] `sumo.eta_correction` in the config says "fit on 2025-03-05".
- [ ] Day-time corrections are about 1.75–1.83; night is about 2.72.

---

## Step 5: Run a short simulation and read the results (T5.5)

### What to do

The quickest way to see the system work is the 4-run smoke batch: 1 hour (08:00–09:00), 60 taxis, scenarios S0–S3, run in parallel:

```bash
python -m src.run_experiments smoke4
```

> ℹ️ **Note on caching:** the S2 and S3 smoke results from before the parking fix were moved to `results/experiments/archive_v1_sumo_parking/`. The S0 and S1 smoke results were unaffected and are still in `results/experiments/`, so running `smoke4` now reuses S0/S1 from the cache and only simulates S2 and S3. The original batch did all 4 in under 2 minutes.

### The scenarios

| Scenario | Vehicle | Idle behaviour | Dispatch | Represents |
|---|---|---|---|---|
| **S0** | Gasoline (HBEFA4) | Circles (`randomCircling`) | Reactive | Today's human taxi |
| **S1** | Electric | Circles | Reactive | Electric human taxi |
| **S2** | Electric | Parks | Reactive | Electric robotaxi |
| **S3** | Electric | Parks + repositioning | Predictive | Predictive robotaxi |
| **S4** | Electric | Parks + repositioning | Predictive | S3 at its own F_min (Phase 6) |

Each step from one scenario to the next changes exactly one thing (S0→S1 electrification; S1→S2 parking instead of circling; S2→S3 predictive dispatch; S3→S4 fleet reduction), so each effect can be measured on its own.

### How a result is computed

`src/metrics/performance.py:compute_metrics` reads four sources after the run:

| Source | Gives |
|---|---|
| `personinfo.xml` (SUMO) | each passenger's waiting time and whether they were picked up |
| `tripinfo.xml` (SUMO) | per taxi: occupied distance and time, battery energy (EV) or CO₂ (gasoline) |
| the controller's ledger | km per category |
| the controller's dropped list | cancelled requests |

### Reading a result JSON, field by field

Open one result file in `results/experiments/` (they're JSON, readable in any text editor). The numbers below are real, from the predictive F_min run `2025-03-19_S3_F265_f0.1_s42.json` (all **Simulated**, except where marked).

**Identity of the run**

| Field | Value | Meaning |
|---|---|---|
| `run_id` | `2025-03-19_S3_F265_f0.1_s42` | day _ scenario _ fleet _ demand fraction _ seed |
| `scenario`, `fleet` | S3, 265 | |
| `dispatcher` | traci | our Python dispatcher (`greedy` = SUMO's built-in) |
| `forecast`, `forecast_scale` | xgboost, 1.0 | which forecast the repositioner used, and any scaling |
| `vehicle`, `idle`, `dispatch` | ev, stop, predictive | from the scenario definition |
| `parking` | controller | who parks idle taxis (see lessons) |
| `evidence` | Simulated | evidence label |

**Service** (the three targets are here)

| Field | Value | Meaning |
|---|---|---|
| `n_requests` | 10,314 | passengers in the sample |
| `n_served` | 10,000 | picked up |
| `n_dropped` | 314 | cancelled after 10 min with no taxi |
| `n_unresolved` | 0 | neither (e.g. still waiting when the run ended) |
| `service_rate` | 0.9696 | 10,000 ÷ 10,314 |
| `wait_mean_min` | 4.59 | mean wait of served passengers |
| `wait_p50_min` | 3.42 | median wait |
| `wait_p90_min` | 9.82 | 90th-percentile wait |
| `wait_max_min` | 23.35 | longest wait (assigned taxi was slow; not cancelled) |

**Mileage** (the ledger, in km)

| Field | Value | Meaning |
|---|---|---|
| `km_total` | 61,674 | all driving |
| `km_occupied` | 36,864 | with a passenger |
| `km_occupied_tripinfo` | 37,334 | SUMO's own count of occupied km, as a cross-check (within about 1.3%) |
| `km_empty_pickup` | 9,255 | driving to passengers |
| `km_reposition` | 13,614 | predictive moves |
| `km_cruise` | 0 | (only S0/S1 cruise) |
| `km_idle_other` | 1,941 | short moves before parking |
| `km_empty` | 24,810 | everything except occupied |
| `empty_ratio` | 0.402 | 24,810 ÷ 61,674 |
| `km_odometer` | 61,721 | SUMO's odometer total, check against `km_total` |

Check the arithmetic yourself: 36,864 + 9,255 + 13,614 + 0 + 1,941 = 61,674. ✔

> ⚠️ A small definitional point: the code computes `km_empty = km_total − km_occupied`, so `idle_other` is counted as empty. The protocol's wording lists pickup + repositioning + cruising. The difference is the `idle_other` km (1,941 km here). Mention the exact definition you use in your paper.

**Time and operations**

| Field | Value | Meaning |
|---|---|---|
| `sim_hours` | 24.19 | simulated hours (until the last passenger was done) |
| `utilization` | 0.354 | occupied taxi-time ÷ (fleet × simulated time) |
| `n_dispatched`, `n_repositioned` | 10,000, 1,678 | dispatch and reposition orders |
| `teleports` | 42 | vehicles SUMO had to jump forward when stuck |
| `wall_s` | 2,195 | real-world seconds the run took (about 37 min) |
| `eta_ratio_median`, `eta_ratio_p90` | 1.02, 1.66 | how accurate the corrected ETAs were |
| `park_attempts`, `park_failures` | 11,952, 1,221 | failed parks are retried in the next round |

**Energy and emissions**

| Field | Value | Meaning |
|---|---|---|
| `energy_kwh_consumed` | 21,868 | energy the motors drew |
| `energy_kwh_regenerated` | 15,395 | energy recovered by regenerative braking |
| `energy_kwh` | 6,472 | **net** = consumed − regenerated |
| `kwh_per_mile` | 0.169 | 6,472 ÷ 38,322 miles |
| `kwh_per_trip` | 0.647 | 6,472 ÷ 10,000 |
| `co2_kg` | 2,944 | grid CO₂ for that energy (see below) |
| `co2_kg_per_trip` | 0.294 | 2,944 ÷ 10,000 |
| `co2_kg_hybrid_estimated` | 7,568 | **Estimated**: the same miles driven by a 45-mpg hybrid |
| `co2_kg_per_trip_hybrid_estimated` | 0.757 | 7,568 ÷ 10,000 |
| `soc_end_min` | 0.124 | lowest end-of-day battery level in the fleet (12.4%) |
| `n_taxis_below_soc_min` | 1 | taxis that ended below 15% |

**How grid CO₂ is calculated** (`src/metrics/emissions.py:ev_co2_kg`):

```
 battery kWh ÷ charging efficiency (0.90) ÷ (1 − grid loss 0.042) × 0.39212 kg/kWh
   6,472     ÷        0.90              ÷        0.958             × 0.39212   ≈ 2,944 kg
```

Electricity is lost while charging and in the power lines, so more must be *generated* than ends up in the battery. All three factors are in the config's `energy` section.

**Hybrid estimate:** `miles ÷ 45 mpg × 8.887 kg CO₂ per gallon`. For S3 at 265 taxis: 38,322 ÷ 45 × 8.887 ≈ 7,568 kg. It is **Estimated**, not Simulated, because it's a calculation on simulated miles with an assumed fuel economy.

### Toy example: mean vs P90 (illustrative, not a real result)

Ten served passengers waited 1, 2, 2, 3, 3, 3, 4, 5, 11, 14 minutes.
- Mean = 48 ÷ 10 = **4.8 min** (passes the 5-minute target).
- P90 = the value 90% of passengers beat. With pandas' default rule (`quantile(0.9)`, which interpolates between the 9th and 10th sorted values) it is 11 + 0.1 × (14 − 11) = **11.3 min** (fails the 10-minute target).

The mean says "typical experience is fine"; the P90 says "but one in ten passengers has a bad time". That's why the protocol has *both* targets.

### What to check

- [ ] S0 and S1 have **identical** service numbers. They differ only in fuel type, which doesn't change how cars move. (Real smoke values: both 557 requests, 212 served = 38.1%, mean wait 8.89 min, with only 60 taxis in the busy morning hour.)
- [ ] You can find `service_rate`, `wait_mean_min`, `wait_p90_min` (service quality); `km_total`, `km_occupied`, `km_empty_pickup`, `km_reposition`, `empty_ratio` (the mileage ledger); and `energy_kwh`, `kwh_per_mile`, `co2_kg_per_trip` (energy and emissions).
- [ ] The ledger categories add up to `km_total`, and `km_total` is close to `km_odometer`.

> 🔋 **Energy lesson:** the first result showed 0.63 kWh per mile, about double a real EV. SUMO's "energy consumed" ignores **regenerative braking**, which recovers a lot in stop-and-go traffic (115 of 163 kWh in the smoke run!). The correct figure is consumed − regenerated, about 0.16–0.17 kWh/mile. That's lower than real EVs because SUMO's model has no heating or air-conditioning load. Note it as a limitation. (Full story in the lessons section.)

> ⛽ **Gasoline check:** in the smoke batch, S0's HBEFA4 model gave 445 kg CO₂ for 699 miles (about 14 mpg in stop-and-go traffic), while the simple "25 mpg" assumption gives 249 kg for the same miles. Both will be reported, so readers can see how much the choice of model matters.

---

## Step 6: The pilot: how big must the fleet be? (T5.6)

### What to do

```bash
python -m src.run_experiments pilot        # 8 full-day runs in parallel, ~1.5 h
python -m src.simulation.pilot_report      # table + chart
```

### What happens inside

- `run_experiments.py:pilot_specs` creates 8 run specifications: scenario S2 (reactive robotaxi), pilot day, fleets 100, 200, …, 800.
- `run_batch` runs them in parallel (see the box below).
- `pilot_report.py:main` reads the results, writes `results/tables/pilot_runs.csv`, and draws `results/charts/pilot_service_curve.png`. It also draws the S2-vs-S3 chart used in Step 8.

> 📦 **Background: parallel runs and caching by `run_id`.**
> Your computer can run several simulations at once. Each **worker** process gets its own TraCI port (8813, 8814, …) for its whole life, so two runs never talk to the same SUMO server. The limit is memory (RAM), not processor speed: each run uses about 1–1.5 GB, and other containers share the 24 GB, so `max_parallel: 6`.
>
> Every run has a **`run_id`** that encodes its settings, for example `2025-03-19_S2_F400_f0.1_s42`. Extra suffixes appear for non-default settings: `_h8-9` (only 08–09), `_greedy` (SUMO's dispatcher), `_fc-perfectx1` (perfect forecast), `_ri15` (15-minute repositioning), or a tag like `_etafit`. When a run finishes, its metrics are saved as `results/experiments/<run_id>.json`. Before running anything, `run_batch` checks whether that file exists; if it does, it **reuses** it (the "cache"). This means an interrupted batch can simply be restarted, and the F_min search in Step 8 doesn't redo runs.
>
> ⚠️ **The danger:** the cache only looks at the *name*. If you change code that affects results, old JSONs with the same name are silently reused. Archive or delete them (this happened in Phase 5; see the parking lesson). Failures don't stop the batch; they are logged to `results/experiments/failures.csv`.
>
> Any script that calls `run_batch` must have an `if __name__ == "__main__":` guard, because each worker re-imports the main script when it starts. Without the guard, every worker would try to start its own batch (this crashed one Phase 5 batch).

### Real results

| Fleet | Served | Mean wait | P90 wait | Empty share | Runtime |
|---:|---:|---:|---:|---:|---:|
| 100 | 52.3% | 8.68 | 11.93 | 27.5% | 40 min |
| 200 | 86.8% | 8.06 | 12.30 | 30.6% | 48 min |
| 300 | 97.8% | **6.12** | **11.37** | 28.9% | 39 min |
| 400 | 99.8% | 4.76 | 9.85 | 25.4% | 25 min |
| 500 | 99.9% | 4.11 | 8.70 | 23.5% | 22 min |
| 600 | 100% | 3.69 | 7.80 | 21.6% | 24 min |
| 700 | 100% | 3.29 | 6.97 | 19.9% | 24 min |
| 800 | 100% | 2.99 | 6.16 | 18.5% | 23 min |

(Simulated; S2, 19 March, 10% demand. Waits in minutes. Bold = fails the target.)

From this, the **fleet grid for Phase 6** was set to **200, 250, 300, 350, 400, 450, 500, 600** (`simulation.fleet_sizes`), which brackets F_min for reactive dispatch with room on both sides.

### How to read the pilot chart

Open `results/charts/pilot_service_curve.png`.

- **Left panel:** fleet size (x) vs % of requests served (y). The dashed line is the 95% target. The curve shoots up from 52% at 100 taxis, crosses 95% between 200 and 300, and flattens near 100%. That shape (fast gains, then diminishing returns) is typical: once almost everyone is served, more taxis can't serve more.
- **Right panel:** fleet size vs waiting time. Blue = mean wait, orange = P90 wait. Dashed lines are the targets (5 and 10 min). Both curves fall as the fleet grows. The mean crosses 5 min and the P90 crosses 10 min between 300 and 400 taxis.

> 💡 **Why is the P90 at 200 taxis (12.30) *higher* than at 100 (11.93)?** A likely reason (an interpretation, not something measured): waits are only measured for *served* passengers. With 100 taxis, almost half the passengers are cancelled, and the ones who would have waited longest are exactly the ones cancelled, so they don't appear in the wait statistics. Always read service rate and waits *together*.

- [ ] 300 taxis serve 97.8%, above the 95% target, but **fail both wait targets**. 400 taxis pass everything. **The wait targets decide the fleet size, not the service rate.**

> 🤔 **Why do waits stay around 3–4 minutes even with 800 taxis?** Manhattan driving is slow (about 8–10 mph), so even the nearest taxi takes a few minutes to arrive. There is a floor to how short waits can get.

> ⏱️ **Runtime:** small fleets were the *slowest* (48 min at 200 taxis): many passengers waiting means many dispatch attempts and router calls every round. This is why the lower-bound speed-up in Step 3 was added.

### What can go wrong

| Symptom | Cause | Fix |
|---|---|---|
| `batch: 8 runs, 8 cached, 0 to run` but you changed code | The cache reuses old JSONs | Archive the stale JSONs and re-run |
| Computer freezes / runs killed | Too many parallel runs for available RAM | `--parallel 3` |
| A traceback disappears when you pipe output through `tail` | `tail` hides the exit code | Check `echo $?` or look at `failures.csv` |

---

## Step 7: Predictive repositioning (T5.7)

### The idea

Reactive dispatch waits for passengers to appear, then sends the nearest idle taxi, which might be far away. Predictive repositioning uses the Phase 4 forecast to move idle taxis *in advance* to where passengers are expected. It's like a pizza chain sending delivery drivers to the neighbourhood that usually orders on Friday evenings before the orders arrive.

### What happens inside

Open `src/dispatch/predictive.py` (`plan_repositioning`, pure Python) and `src/simulation/reposition.py` (`Repositioner`, the simulation side). Every 30 minutes (at :00 and :30):

1. **Count supply** per zone: idle taxis in each zone, plus taxis about to free up there: occupied taxis at their passenger's drop-off zone, and taxis already repositioning, counted at their target zone. Only the idle, not-already-moving taxis can be moved.
2. **Get the forecast** (`Repositioner.forecast_at`): the XGBoost forecast for the *current* 30-minute window, multiplied by 0.10 because the simulation has only 10% of the demand (the forecasts are for full demand).
3. **Share supply in proportion to forecast demand.** A zone expecting 10% of requests should hold about 10% of available taxis: `target_z = forecast_z ÷ total forecast × total supply`.
4. **Surplus and deficit.** Surplus = `min(idle taxis, floor(supply − target))`: a zone can give away only idle taxis, and only whole ones. Need = `floor(target − supply)`.
5. **Move.** List all (surplus zone, deficit zone) pairs sorted by travel time, using the Phase 2 **travel matrix** (median real TLC zone-to-zone times for the current bucket). Zones with too many idle taxis send some to zones with too few, **shortest trips first**, never on a trip longer than 30 minutes (the taxi would arrive after the demand it's meant to serve).
6. **Execute** (in the controller): for each move, pick a street in the target zone (weighted by length, random stream 4), unpark the taxi, and send it there with `changeTarget`. The taxi is flagged as repositioning until it arrives or is dispatched to a passenger, so its kilometres go to `km_reposition`. A repositioning taxi can still be dispatched at any time.

> 🔒 **Leakage rule.** The repositioner only uses the forecast for the window that *contains* the decision time. The forecast for the *next* window depends on demand that hasn't happened yet (the lag features), so using it would be peeking. If the interval were longer than 30 minutes (Experiment C), the current window's forecast is scaled up, not replaced by future ones.

### Toy example: proportional allocation (illustrative, not a real result)

Three zones, 10 available taxis in total, forecast of 10 requests in the next half-hour:

| Zone | Forecast | Share | Target taxis | Supply now (idle + incoming) | Idle | Surplus | Need |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 6 | 60% | 6 | 2 | 2 | – | 4 |
| B | 3 | 30% | 3 | 5 | 4 | 2 | – |
| C | 1 | 10% | 1 | 3 | 3 | 2 | – |

Travel times: B→A 8 min, C→A 12 min.

1. Shortest pair first: **B→A** (8 min). Move min(2, 4) = 2 taxis. A still needs 2.
2. Next: **C→A** (12 min). Move min(2, 2) = 2 taxis. A's need is met; stop.

Result: 4 moves. If C→A had taken 35 minutes, it would be skipped (longer than the 30-minute window), and A would remain 2 taxis short.

### The sanity test

If you give the predictive dispatcher a **perfect** forecast (the actual future demand), it must be no worse than reactive. If even perfect knowledge makes things worse, the code is wrong.

```bash
python -m src.simulation.validate_dispatch --fleet 350
```

**What happens inside** (`validate_dispatch.py:main`): four runs on the pilot day with 350 taxis, in parallel through `run_batch` (so cached runs are reused):

| Variant | Settings |
|---|---|
| Reactive (ours) | S2 |
| Greedy (SUMO) | S2 with SUMO's built-in dispatcher |
| Predictive, perfect forecast | S3 with the actual future counts from `zone_demand_30min.parquet` |
| Predictive, XGBoost | S3 (the real forecast) |

Then four automatic checks:
- cross-check: our service rate within 5% (relative) of greedy's;
- cross-check: our mean wait within 5% of greedy's;
- sanity: perfect-forecast service rate not more than 0.5 percentage points below reactive;
- sanity: perfect-forecast mean wait not more than 2% above reactive.

Outputs: `results/tables/dispatch_validation.csv` and `dispatch_validation_checks.csv`.

**Real results** (Simulated, 350 taxis, 19 March):

| Variant (350 taxis) | Served | Mean wait | P90 | Empty share | Repositioning km |
|---|---:|---:|---:|---:|---:|
| Reactive | 99.2% | 5.32 | 10.68 | 26.8% | 0 |
| Greedy (SUMO) | 99.6% | 6.83 | 16.45 | 30.3% | 0 |
| Predictive, perfect forecast | 100% | 3.03 | 6.14 | 49.1% | 27,934 |
| Predictive, XGBoost forecast | 99.9% | 3.07 | 6.42 | 44.1% | 21,223 |

- [ ] The two sanity checks print **PASS**. (The greedy mean-wait cross-check prints **FAIL**; see below.)
- [ ] Notice that the XGBoost forecast does almost as well as a perfect one (3.07 vs 3.03 min).
- [ ] Notice the price: repositioning adds over 21,000 km of empty driving with XGBoost at 350 taxis.

> 📖 **The biggest lesson of this phase:** the first predictive runs logged **1,845 repositioning moves but 0.0 km of repositioning driving**. The taxis never moved! SUMO's built-in "park when idle" mode re-parks a taxi *every single step*, so it ignores commands to drive somewhere else. An earlier test had passed only because it used a taxi that happened to be moving. The fix was for the controller to park taxis itself. Two more surprises followed:
> - parking failed on most streets because **lane 0 is the sidewalk**;
> - SUMO quietly **ends a taxi's shift after 8 hours**, so all taxis vanished at noon.
>
> **A test only proves what it actually tests.** Always check that the numbers make physical sense (0 km of driving can't produce 1,845 moves). Full stories in the lessons section.

### The cross-check that "failed"

The same command compares our reactive dispatcher with SUMO's built-in **greedy** dispatcher. Greedy served slightly more (99.6%), but its passengers waited much longer: 6.83 vs 5.32 minutes, about 28% longer (the short tutorial rounds this to 30%), and its P90 was 16.45 min. Greedy sends the nearest taxi *even if it can't arrive in time*; ours refuses infeasible assignments. The plan's "within 5%" criterion assumed both used the same rules, and they don't. We report it as is rather than changing the criterion afterwards.

### What can go wrong

| Symptom | Cause | Fix |
|---|---|---|
| `ValueError: no forecasts for <day>` | Predictive run on a non-test day | Forecasts exist only for test days |
| `km_reposition` ≈ 0 while `n_repositioned` is large | Taxis aren't really moving (the D14 bug) | Check parking mode; see lessons |
| Sanity test fails | Forecast misaligned in time, wrong ETA filter, or a bug | Check window alignment first (plan risk R4) |

---

## Step 8: Find F_min for both strategies (T5.8)

### What to do

```bash
python -m src.dispatch.fleet_optimizer S2 S3 --days pilot
```

### What happens inside

`fleet_optimizer.py:find_fmin`, for each scenario:

1. Run the whole **fleet grid** (200, 250, 300, 350, 400, 450, 500, 600) on the chosen day(s). With `--days pilot`, that's just 19 March; in Phase 6 it will be all 8 days, and each fleet's metrics are **averaged over the days** (`summarize`).
2. `feasible` checks all three targets: service ≥ 0.95 **and** mean wait ≤ 5.0 **and** P90 ≤ 10.0. (A test checks that failing any single one makes a fleet infeasible.)
3. `hi` = the smallest feasible grid size; `lo` = the largest infeasible size below it.
4. **Narrow the gap.** While `hi − lo > 10`, test several evenly spaced sizes between them, rounded to multiples of 5, *at the same time* in parallel. How many? As many as fit in one wave of 6 workers: `6 ÷ number of days` → 6 sizes with one day. Then update `hi` to the smallest new feasible size and `lo` to the largest infeasible size below it.
5. Save the result to `results/tables/fmin.csv`.

> 📦 **Background: bisection and k-section search.**
> **Bisection** finds a boundary by testing the middle: if it passes, the answer is in the lower half; if it fails, the upper half. Each test halves the range. Because each simulation takes ~30 minutes but you can run 6 at once, testing *6 points at once* (a "k-section" search) shrinks the gap 7× per wave instead of 2×. This assumes more taxis never make service worse. That's roughly true, but simulations have small random-looking wiggles (see the table below), which is one reason the answer is "to ±10 vehicles", not exact.

### The search, traced with real numbers

**S2 (reactive):** grid → 350 infeasible, 400 feasible. Gap 50. One wave tests 355, 365, 370, 380, 385, 395:

| Fleet | Served | Mean wait | P90 | Feasible? |
|---:|---:|---:|---:|---|
| 350 | 99.2% | 5.32 | 10.68 | no (mean, P90) |
| 355 | 99.3% | 5.23 | 10.48 | no |
| 365 | 99.5% | 5.15 | 10.52 | no |
| 370 | 99.5% | 5.15 | 10.50 | no |
| 380 | 99.6% | 5.05 | 10.22 | no |
| 385 | 99.7% | 4.91 | 10.08 | no (P90) |
| 395 | 99.9% | 4.91 | 10.05 | no (P90 by 0.05 min!) |
| 400 | 99.8% | 4.76 | 9.85 | **yes** |

New gap 395 → 400 = 5 ≤ 10. Stop. **F_min(S2) = 400.**

**S3 (predictive):** grid → 250 infeasible (mean wait 5.02), 300 feasible. One wave tests 255, 265, 270, 280, 285, 295. 255 fails (P90 10.15); 265 passes (service 97.0%, mean 4.59, P90 9.82). New gap 255 → 265 = 10. Stop. **F_min(S3) = 265.**

(All values Simulated, pilot day, from `results/experiments/` and `results/tables/fmin.csv`.)

| Strategy | F_min (pilot day) |
|---:|---:|
| Reactive (S2) | **400** (395 infeasible) |
| Predictive (S3) | **265** (255 infeasible): 34% fewer vehicles |

The 34%: (400 − 265) ÷ 400 = 0.3375 ≈ 34%. Remember the true boundary lies somewhere in 396–400 and 256–265, and this is for the **10% demand sample**: these are not fleet sizes for all of Manhattan's taxi demand.

### How to read the S2-vs-S3 chart

Open `results/charts/pilot_s2_vs_s3.png`.

- **Left panel:** mean wait vs fleet size. Blue = reactive (S2), orange = predictive (S3). Dashed line = 5-minute target. Dotted vertical lines = each strategy's F_min (265 and 400). The orange curve lies well below the blue one at every fleet size: predictive gives shorter waits with the same number of taxis (this is what H2 will test over 8 days).
- **Right panel:** empty share of distance (%) vs fleet size. Here the lines go in **opposite directions**. Reactive's empty share *falls* with more taxis (a nearby taxi is more likely, so pickup trips are shorter). Predictive's empty share *rises* with more taxis (more idle taxis to shuffle around): repositioning was 12,234 km at 250 taxis and 33,973 km at 500.

- [ ] **Left panel:** the predictive wait curve is far below the reactive one.
- [ ] **Right panel:** predictive drives much more **empty** (44% vs 27% at 350 taxis).

### The trade-off

> ⚖️ **The trade-off at the heart of your project:** predictive repositioning needs far fewer taxis, but those taxis drive many more empty miles. At each strategy's F_min, predictive emits **0.294 kg CO₂ per trip** vs reactive's **0.228**. Fewer vehicles doesn't automatically mean less CO₂. Both are still far below hybrid taxis (an estimated 0.757 kg per trip). Phase 6 tests this properly over 8 days.

Look at both the per-trip and the system totals (the protocol requires reporting both):

| At F_min (pilot day) | Reactive S2, 400 taxis | Predictive S3, 265 taxis |
|---|---:|---:|
| Total km | 51,122 | 61,674 |
| Repositioning km | 0 | 13,614 |
| Net energy (kWh) | 5,169 | 6,472 |
| kWh per trip | 0.502 | 0.647 |
| CO₂ total (kg) | 2,351 | 2,944 |
| CO₂ per trip (kg) | 0.228 | 0.294 |
| Hybrid estimate per trip, same miles (kg, Estimated) | 0.609 | 0.757 |

(Simulated unless marked; from the two result JSONs.) Note that the "0.757" hybrid figure in the short tutorial is calculated from the S3 265-taxi run's miles; the same calculation on the S2 400-taxi run's miles gives 0.609. Phase 6's formal hybrid baseline uses S0's mileage (protocol assumption 7), so treat these as preliminary.

Other things already visible (preliminary, one day):
- Teleports are about 40–80 per day with predictive, vs about 20 with reactive (more driving → more chances to get stuck).
- One predictive taxi would run its 60 kWh battery flat (lowest end-of-day charge −6.7% at 350 taxis). Charging matters for a few taxis.

🎉 **Gate G4 passed:** both strategies run on the full network, calibration passes, and F_min exists for both.

---

## Lessons learned, in depth

Each lesson follows the same pattern: **what happened → why → how it was found → the fix → the general takeaway.**

### 1. Repositioning moved 0 km (decision D14)

- **What happened.** The first predictive runs logged many repositioning orders (1,845 in the perfect-forecast run, 1,686 in the XGBoost run at 350 taxis) but `km_reposition = 0.0`. Their service and waits were almost identical to reactive (for example 5.29 min mean wait for the perfect-forecast run vs about 5.3 for reactive).
- **Why.** The scenarios S2–S4 originally used SUMO's own `stop` idle mode ("park when idle"). In that mode SUMO re-parks an idle taxi on its current street *every step*. So `changeTarget` ("drive there") was immediately overridden; `resume` and `replaceStop` failed too.
- **How it was found.** The numbers made no physical sense: moves without distance. A Phase 1 check had "proven" repositioning works, but that test used a taxi that was *already moving*, never a parked one.
- **The fix.** SUMO now runs in `randomCircling` mode, and **the controller parks robotaxis itself** (`sumo_controller.py:park`/`unpark`): a long parking stop on a newly idle taxi, removed before repositioning or dispatching, and re-added when a repositioned taxi reaches its target. All three operations were tested on a small grid, including 3 of 3 passengers delivered from parked taxis. The 14 affected S2/S3 results were moved to `results/experiments/archive_v1_sumo_parking/` so the cache couldn't reuse them. The greedy, S0/S1 and ETA-fit runs were unaffected and kept.
- **Takeaway.** *A test only proves what it actually tests.* Test the situation you will really meet (a parked taxi), and sanity-check outputs against physics: if 1,845 moves produce 0 km, something is wrong, however green the tests are.

### 2. Lane 0 is the sidewalk

- **What happened.** After the parking fix, most park attempts failed with "not allowed to stop on lane".
- **Why.** The network was built with `--sidewalks.guess`, which adds sidewalks as **lane 0** on many streets. A car can't park on a sidewalk.
- **How it was found.** The error messages, plus a lot of idle drift: unparked idle taxis kept circling, booking about 1,458 km per hour of `idle_other`.
- **The fix.** `network_data` finds, for each edge, the **rightmost lane that allows taxis** (`stop_lane`), and `park` uses it. Edges shorter than 10 m and junction-internal edges are skipped; if the current street doesn't work, the next two streets on the route are tried. Idle drift fell from 1,458 to 106 km per hour. Some failures remain (e.g. 1,221 of 11,952 attempts in the S3 265 run) and are simply retried next round.
- **Takeaway.** Don't assume what "lane 0" means. Check the data model of the tool you use.

### 3. The 8-hour taxi shift

- **What happened.** A batch of 20 full-day runs all failed with `Vehicle 'taxi0' is not known`. All 300 taxis left the simulation at about 12:00, 8 hours after the 04:00 start.
- **Why.** SUMO's taxi device has a default `device.taxi.end` of 8 hours, and a cruising (idle) taxi is removed when its shift ends. Since the controller-parking fix made SUMO run in circling mode, every idle taxi was hit.
- **How it was found.** The error, then confirmed on the small grid. (The failure log is archived as `failures_shift_end_bug.csv`.)
- **The fix.** The vType sets `device.taxi.end = 1e7` seconds (far beyond 24 h), and the controller now raises an error immediately if any taxi disappears, instead of failing later in a confusing way.
- **Takeaway.** Tools have defaults designed for someone else's use case. When something vanishes at a suspiciously round time (exactly 8 h), look for a default setting. And make your code **fail loudly** at the first sign of an impossible state.

### 4. The teleport odometer (−2³⁰)

- **What happened.** Six runs showed absurd mileage, up to 2.2 million km in a day.
- **Why.** While a vehicle is teleporting, `getDistance` returns SUMO's "invalid value", −2³⁰ (about −1.07 billion). When the next valid reading arrived, the ledger booked the jump.
- **How it was found.** Again, physics: 2.2 million km is far more than a few hundred taxis can drive in a day.
- **The fix.** The ledger skips negative readings and keeps the last valid odometer value (`n_invalid_distance_readings` counts them). The six runs were re-run: service and waits came out **identical**, which shows the simulation is deterministic, and the mileage is now correct.
- **Takeaway.** Software often uses special "magic numbers" for "no value". Always check for them before doing arithmetic.

### 5. Regenerative braking

- **What happened.** The first EV result showed 0.63 kWh per mile, about double a real EV.
- **Why.** SUMO's `totalEnergyConsumed` is the energy the motor *drew*. It ignores the energy *recovered* by regenerative braking, which is large in stop-and-go city traffic: 163.3 kWh consumed vs 115.4 kWh regenerated in the first smoke run.
- **How it was found.** Comparison with a known reference value (the config's 0.30 kWh/mile assumption for real EVs).
- **The fix.** Report **net** energy = consumed − regenerated. That gives about 0.16–0.17 kWh/mile (e.g. 0.163 for S2 at 400 taxis). This is *lower* than real EVs because SUMO's default energy model has no heating or air-conditioning load. It is recorded as a limitation and will be tested in Experiment E.
- **Takeaway.** Know exactly what a reported quantity measures. Ask "is this number plausible?" using an outside reference.

### 6. The ETA correction method

- **What happened.** The first attempt fitted the correction from the calibration probes against free-flow routes and got 2.5–3.9×.
- **Why it was wrong.** The controller's `findRoute` already uses partly learned edge travel times, so it's less optimistic than a pure free-flow estimate. Correcting it by 2.5–3.9× would have made the dispatcher far too pessimistic: it would refuse taxis that could actually arrive in time.
- **How it was found.** Reasoning about which estimate is actually being corrected.
- **The fix.** Measure the dispatcher's *own* predictions on a full validation day (5 March) and compare them with what really happened: 1.746–1.829 by day, 2.721 at night. After correction, `eta_ratio_median` in test runs is close to 1.
- **Takeaway.** Calibrate the exact quantity you use, in the exact setting you use it, and do it on validation data, never test data.

### 7. The greedy cross-check

- **What happened.** Our mean wait (5.32) was not within 5% of SUMO's greedy dispatcher (6.83); the check printed FAIL.
- **Why.** The two dispatchers follow different rules: greedy assigns the nearest taxi even if it can't arrive within the 10-minute limit; ours refuses infeasible assignments. The criterion assumed identical rules.
- **How it was found.** The automatic check in `validate_dispatch.py`.
- **The fix.** None to the code. The result is reported as is, with the explanation, rather than relaxing the criterion afterwards.
- **Takeaway.** Changing a pass/fail rule after seeing the result is a form of tuning the analysis to the answer. Report honestly and explain.

---

## Phase 5 summary checklist

| ✔ | Item | Expected result |
|---|---|---|
| ☐ | Simulation days | 8 days fixed in advance; pilot 19 March |
| ☐ | Demand | 10,314 requests on the pilot day |
| ☐ | Dispatch tests | 17 passed |
| ☐ | Speed calibration | All buckets within ±10% (actually ±3.3%) |
| ☐ | ETA correction | Fitted on validation day 5 March (1.75–1.83 day, 2.72 night) |
| ☐ | Smoke batch | S0 and S1 identical service |
| ☐ | Pilot | 300 fails waits; 400 passes |
| ☐ | Sanity test | Perfect forecast no worse than reactive |
| ☐ | F_min (pilot day) | Reactive 400, predictive 265 |
| ☐ | Tests | 64 passed |

## Write it down (for your paper)

These are notes for *you* to write up in your own words.

1. **How the simulation works:** passengers from real trips, 10% sample, paired design, the 30-second control loop, cancellation after 10 minutes.
2. **Calibration:** the speed-factor table, why the night factor is above 1, and the ETA correction method (validation day, the dispatcher's own estimates).
3. **The two dispatch rules**, in plain words (oldest first + feasibility; proportional repositioning every 30 minutes, shortest moves first, max 30 minutes).
4. **The pilot table** and the finding that the wait targets bind first.
5. **The preliminary F_min result and the empty-mile trade-off**, with CO₂ per trip *and* total. Say clearly that it's one day; Phase 6 gives the real answer.
6. **The bugs you found:** repositioning not moving, the sidewalk lane, the 8-hour shift, teleport odometer glitches, regenerative braking. Explain how each was caught.
7. **Limitations:** no background traffic (calibrated speeds instead), signal artefacts in the night factor, no HVAC load in the EV model, 10% demand scale, no charging simulated, request time = historical pickup time.
8. **Evidence labels** for every number: TLC travel times Observed; all SUMO outputs Simulated; hybrid CO₂ Estimated.

## Review questions

1. Why does every scenario use exactly the same passengers on a given day?
2. Why must the ETA correction be fitted on a validation day and not a test day?
3. 300 taxis serve 97.8% of requests but still fail. Why?
4. Predictive repositioning reduces fleet size but increases empty driving. Under what conditions would it reduce CO₂ per trip, and under what conditions increase it?
5. The greedy cross-check didn't meet its criterion. Why is it better to report that than to change the criterion?
6. A sanity test with a *perfect* forecast is a powerful check. What kind of bug would it catch that unit tests might miss?
7. *(Extra)* Why does the reactive dispatcher refuse a taxi that would arrive after 10 minutes, even though greedy would send it? What does each choice do to the service rate and to the waits?
8. *(Extra)* Why is the P90 wait at 200 taxis higher than at 100 taxis?
9. *(Extra)* The ledger books distance to the state at the *previous* round. Why not the current one?
10. *(Extra)* Why are the initial taxi positions based on training-period demand rather than the simulated day's demand?

### Hints (not answers: write your own)

1. Think about what else could cause a difference between two scenarios if the passengers were different. Keyword: *paired comparison*.
2. Which days are your "final exam"? What happens to a test's fairness if you tune on it?
3. Look at the three targets, not just one. Which ones does 300 miss, and by how much?
4. Compare two effects: fewer vehicles (less driving to pickups? similar occupied km) vs extra repositioning km. What happens to the balance as the fleet grows (12,234 km at 250 vs 33,973 km at 500)? What could a "damping" setting do? Does the electricity grid's emission factor change the *comparison* between S2 and S3, or only the levels?
5. Think about pre-registration and what "tuning the analysis to the result" means.
6. A unit test checks a function's logic with invented inputs. What about the connection between that logic and the simulator (e.g. the order is accepted but the taxi doesn't move)? Look at lesson 1.
7. Compare greedy's P90 (16.45) with ours (10.68).
8. Who is missing from the wait statistics?
9. During the 30 seconds since the last round, what was the taxi doing?
10. What would a real operator know at 04:00 in the morning?

## Next: Phase 6

Phase 6 runs the full experiment matrix over all 8 days: reactive vs predictive at every fleet size, the conventional and electric taxi scenarios, and the sensitivity experiments (forecast error, repositioning interval, energy assumptions, demand scale). Each fleet size's metrics will be averaged over the 8 days before the F_min search, and the paired comparisons will use the Wilcoxon signed-rank test. Expect about 30 minutes per run with 6 in parallel; the main grid alone is 128 runs, about 11 hours, so plan overnight batches. See `plan/robotaxi_project_plan.md` (Phase 6).
