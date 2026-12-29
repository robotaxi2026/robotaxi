# Phase 5 Tutorial: Simulating Robotaxis in SUMO

This is where the project comes alive. You turn real taxi trips into simulated passengers, put a fleet of robotaxis on the Manhattan road network, and write the two "brains" that decide which taxi goes where:
- a **reactive** dispatcher;
- a **predictive** dispatcher that uses your Phase 4 forecasts.

By the end, you have your first real answer: **how many robotaxis are needed**, with and without forecasting.

> **Time needed:** a weekend. The code steps are quick, but full-day simulations take 20–50 minutes each, so plan to run batches in the background or overnight.

---

## Before you start

- Phases 2–4 are complete, and `pytest` passes.
- The SUMO container is running, and the environment is active:

```bash
cd /mnt/c/github/robotaxi
source .venv/bin/activate
docker compose up -d
```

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

### Words you'll need

| Term | Meaning |
|---|---|
| **Request** | A passenger appearing at the historical pickup time and asking for a taxi |
| **Dispatch** | Sending a specific idle taxi to a specific request |
| **Reposition** | Moving an idle taxi to another zone *before* passengers appear there |
| **Service rate** | Share of requests that got a taxi |
| **Wait** | Minutes from request to pickup |
| **F_min** | The smallest fleet that meets all three service targets (≥95% served, mean wait ≤5 min, 90th-percentile wait ≤10 min) |

---

## Step 1: Fix the simulation days before simulating (protocol)

Open `config/experiment_config.yaml` and find `split.sim_days`:

```yaml
sim_days: ["2025-03-08", "2025-03-10", "2025-03-19", "2025-03-20",
           "2025-03-21", "2025-03-23", "2025-03-25", "2025-03-27"]
pilot_day: "2025-03-19"
```

These were chosen **by a random rule, before running any simulation**: one random Monday, Tuesday, Wednesday, Thursday and Friday, one extra weekday, one Saturday and one Sunday, using the project seed. 31 March is excluded because its service day (04:00 → 04:00) would need 1 April data.

> 🔬 **Why it matters:** if you picked days *after* seeing results, you could accidentally choose days that favour your hypothesis. Fixing them first keeps the experiment honest.

- [ ] You can explain why the days are chosen in advance and why 31 March is excluded.

---

## Step 2: Turn trips into passengers and taxis (T5.1)

```bash
python -m src.simulation.demand_generator
```

### What happens

- Take every trip with a pickup between **04:00 on the day and 04:00 the next morning**.
- Keep a random **10%** of them, with a fixed seed. Simulating all ~100,000 trips a day would be far too slow; 10% gives about 10,000 passengers.
- For each passenger, choose a random street in the pickup zone and in the drop-off zone. Longer streets are more likely to be chosen.

The taxis (`fleet_generator.py`) start spread over the zones in proportion to how busy each zone was **in the training period**. Using the simulated day's own demand would be peeking.

### What to check

- [ ] The output says **10,314 requests** on 2025-03-19.
- [ ] `pytest -q tests/test_simulation.py` passes. It checks:
  - the 10% count is right;
  - every street exists in the network;
  - the same seed gives identical passengers.

> 💡 **Paired design:** every scenario on the same day gets *exactly the same passengers*. Differences between scenarios then come from the dispatching, not from luck.

---

## Step 3: Understand the controller and the reactive dispatcher (T5.2, T5.3)

Open `src/dispatch/reactive.py`. The whole reactive strategy is one function:

1. Take waiting requests **oldest first**.
2. Find the **6 nearest idle taxis** (straight-line distance).
3. Ask SUMO's router how long each would take to reach the passenger.
4. Pick the fastest, **but only if it can arrive before the passenger has waited 10 minutes**.
5. Never use the same taxi twice in one round.

It contains **no SUMO code**, so it can be tested with made-up taxis and passengers:

```bash
pytest -q tests/test_dispatch.py
```

- [ ] **17 passed**.

Then open `src/simulation/sumo_controller.py` and find the main `while t < stop_s:` loop. Every 30 simulated seconds it does the six things listed in the big picture. It also keeps a **mileage ledger**, splitting every kilometre each taxi drives into:

| Category | Meaning |
|---|---|
| `occupied` | Carrying a passenger |
| `empty_pickup` | Driving to a passenger |
| `reposition` | Sent by the predictive dispatcher |
| `cruise` | Circling while idle (human taxis, S0/S1) |
| `idle_other` | Brief movement before parking |

---

## Step 4: Calibrate the simulation against reality (T5.4)

An empty SUMO network is not real Manhattan traffic. Without calibration, simulated taxis would be unrealistically fast or slow, and every result would be wrong.

### 4a. Speed factors

```bash
python -m src.simulation.calibrate_speed      # ~5 minutes
```

This drives **500 real trips per time-of-day bucket** (from training days only) through SUMO and compares each simulated time with the real median time from your Phase 2 travel matrix. It adjusts one speed factor per bucket until they match.

| Bucket | Speed factor | SUMO ÷ real (median) |
|---|---:|---:|
| Night | 1.526 | 1.033 |
| Weekday AM peak | 0.762 | 0.987 |
| Weekday PM peak | 0.731 | 0.995 |
| Weekday off-peak | 0.809 | 0.986 |
| Weekend | 0.902 | 0.998 |

- [ ] Every ratio is within **±10%** of 1. They're actually within 3.3%.

> 🤔 **Why is the night factor above 1?** At night, SUMO taxis were *slower* than real ones. SUMO guesses traffic-light timings without the coordinated "green waves" of Manhattan avenues, and real night-time taxis often drive above the speed limit. The factor corrects for both. Mention this honestly as a limitation.

### 4b. ETA correction

The dispatcher estimates arrival times with SUMO's router, which ignores much of the waiting at lights and turns. Real pickups took about **1.8× longer** than predicted by day, and **2.7×** at night.

```bash
python -m src.simulation.fit_eta              # one full simulated day, ~12 minutes
```

This runs one full day on **5 March, a validation day, never a test day**, and measures how wrong the estimates were. The correction goes into the config.

> 📖 **Lesson:** the first attempt estimated this correction a different way and got 2.5–3.9×, which would have over-corrected. Measuring the *exact* thing you want to correct (the dispatcher's own estimates) beats a clever shortcut.

---

## Step 5: Run a short simulation and read the results (T5.5)

The quickest way to see the system work is the 4-run smoke batch: 1 hour, 60 taxis, scenarios S0–S3, run in parallel:

```bash
python -m src.run_experiments smoke4
```

Open one result file in `results/experiments/` (they're JSON) and find:
- `service_rate`, `wait_mean_min`, `wait_p90_min`: service quality;
- `km_total`, `km_occupied`, `km_empty_pickup`, `km_reposition`, `empty_ratio`: the mileage ledger;
- `energy_kwh`, `kwh_per_mile`, `co2_kg_per_trip`: energy and emissions.

- [ ] S0 and S1 have **identical** service numbers. They differ only in fuel type, which doesn't change how cars move.

> 🔋 **Energy lesson:** the first result showed 0.63 kWh per mile, about double a real EV. SUMO's "energy consumed" ignores **regenerative braking**, which recovers a lot in stop-and-go traffic (115 of 163 kWh in the smoke run!). The correct figure is consumed − regenerated, about 0.16–0.17 kWh/mile. That's lower than real EVs because SUMO's model has no heating or air-conditioning load. Note it as a limitation.

---

## Step 6: The pilot: how big must the fleet be? (T5.6)

```bash
python -m src.run_experiments pilot        # 8 full-day runs in parallel, ~1.5 h
python -m src.simulation.pilot_report      # table + chart
```

| Fleet | Served | Mean wait | P90 wait |
|---:|---:|---:|---:|
| 200 | 86.8% | 8.06 | 12.30 |
| 300 | 97.8% | **6.12** | **11.37** |
| 400 | 99.8% | 4.76 | 9.85 |
| 500 | 99.9% | 4.11 | 8.70 |

Open `results/charts/pilot_service_curve.png`.

- [ ] 300 taxis serve 97.8%, above the 95% target, but **fail both wait targets**. 400 taxis pass everything. **The wait targets decide the fleet size, not the service rate.**

> 🤔 **Why do waits stay around 3–4 minutes even with 800 taxis?** Manhattan driving is slow (about 8–10 mph), so even the nearest taxi takes a few minutes to arrive. There is a floor to how short waits can get.

---

## Step 7: Predictive repositioning (T5.7)

Open `src/dispatch/predictive.py`. Every 30 minutes:

1. **Count supply:** idle taxis in each zone, plus taxis about to free up there (passengers being dropped off).
2. **Share supply in proportion to forecast demand.** A zone expecting 10% of requests should hold about 10% of available taxis.
3. Zones with too many idle taxis send some to zones with too few, **shortest trips first**, never on a trip longer than 30 minutes (the taxi would arrive after the demand it's meant to serve).

### The sanity test

If you give the predictive dispatcher a **perfect** forecast (the actual future demand), it must be no worse than reactive. If even perfect knowledge makes things worse, the code is wrong.

```bash
python -m src.simulation.validate_dispatch --fleet 350
```

| Variant (350 taxis) | Served | Mean wait | Empty share |
|---|---:|---:|---:|
| Reactive | 99.2% | 5.32 | 26.8% |
| Predictive, perfect forecast | 100% | 3.03 | 49.1% |
| Predictive, XGBoost forecast | 99.9% | 3.07 | 44.1% |

- [ ] The sanity checks print **PASS**.
- [ ] Notice that the XGBoost forecast does almost as well as a perfect one.

> 📖 **The biggest lesson of this phase:** the first predictive runs logged **1,845 repositioning moves but 0.0 km of repositioning driving**. The taxis never moved! SUMO's built-in "park when idle" mode re-parks a taxi *every single step*, so it ignores commands to drive somewhere else. An earlier test had passed only because it used a taxi that happened to be moving. The fix was for the controller to park taxis itself. Two more surprises followed:
> - parking failed on most streets because **lane 0 is the sidewalk**;
> - SUMO quietly **ends a taxi's shift after 8 hours**, so all taxis vanished at noon.
>
> **A test only proves what it actually tests.** Always check that the numbers make physical sense (0 km of driving can't produce 1,845 moves).

### The cross-check that "failed"

The same command compares our reactive dispatcher with SUMO's built-in **greedy** dispatcher. Greedy served slightly more (99.6%), but its passengers waited **30% longer** (6.83 vs 5.32 minutes). Greedy sends the nearest taxi *even if it can't arrive in time*. The plan's "within 5%" criterion assumed both used the same rules, and they don't. We report it as is rather than changing the criterion afterwards.

---

## Step 8: Find F_min for both strategies (T5.8)

```bash
python -m src.dispatch.fleet_optimizer S2 S3 --days pilot
```

It runs the fleet grid, then tests several sizes between the last failing and first passing size *in parallel*, until the gap is 10 vehicles or less.

| Strategy | F_min (pilot day) |
|---|---:|
| Reactive (S2) | **400** |
| Predictive (S3) | **265**: 34% fewer vehicles |

Open `results/charts/pilot_s2_vs_s3.png`.

- [ ] **Left panel:** the predictive wait curve is far below the reactive one.
- [ ] **Right panel:** predictive drives much more **empty** (44% vs 27% at 350 taxis).

> ⚖️ **The trade-off at the heart of your project:** predictive repositioning needs far fewer taxis, but those taxis drive many more empty miles. At each strategy's F_min, predictive emits **0.294 kg CO₂ per trip** vs reactive's **0.228**. Fewer vehicles doesn't automatically mean less CO₂. Both are still far below hybrid taxis (an estimated 0.757 kg per trip). Phase 6 tests this properly over 8 days.

🎉 **Gate G4 passed:** both strategies run on the full network, calibration passes, and F_min exists for both.

---

## Phase 5 summary checklist

| ✔ | Item | Expected result |
|---|---|---|
| ☐ | Simulation days | 8 days fixed in advance; pilot 19 March |
| ☐ | Demand | 10,314 requests on the pilot day |
| ☐ | Dispatch tests | 17 passed |
| ☐ | Speed calibration | All buckets within ±10% (actually ±3.3%) |
| ☐ | ETA correction | Fitted on validation day 5 March |
| ☐ | Pilot | 300 fails waits; 400 passes |
| ☐ | Sanity test | Perfect forecast no worse than reactive |
| ☐ | F_min (pilot day) | Reactive 400, predictive 265 |
| ☐ | Tests | 64 passed |

## Write it down (for your paper)

1. **How the simulation works:** passengers from real trips, 10% sample, paired design, the 30-second control loop.
2. **Calibration:** the speed-factor table, why the night factor is above 1, and the ETA correction method.
3. **The two dispatch rules**, in plain words.
4. **The pilot table** and the finding that the wait targets bind first.
5. **The preliminary F_min result and the empty-mile trade-off.** Say clearly that it's one day; Phase 6 gives the real answer.
6. **The bugs you found:** repositioning not moving, the sidewalk lane, the 8-hour shift, teleport odometer glitches. Explain how each was caught.

## Review questions

1. Why does every scenario use exactly the same passengers on a given day?
2. Why must the ETA correction be fitted on a validation day and not a test day?
3. 300 taxis serve 97.8% of requests but still fail. Why?
4. Predictive repositioning reduces fleet size but increases empty driving. Under what conditions would it reduce CO₂ per trip, and under what conditions increase it?
5. The greedy cross-check didn't meet its criterion. Why is it better to report that than to change the criterion?
6. A sanity test with a *perfect* forecast is a powerful check. What kind of bug would it catch that unit tests might miss?

## Next: Phase 6

Phase 6 runs the full experiment matrix over all 8 days: reactive vs predictive at every fleet size, the conventional and electric taxi scenarios, and the sensitivity experiments (forecast error, repositioning interval, energy assumptions, demand scale). See `plan/robotaxi_project_plan.md` (Phase 6).
