# Chat History: Phase 5 (SUMO Robotaxi Simulation and Dispatch)

A chronological record of the Phase 5 working session: what was asked, what was done, the problems found, and the decisions made. Tool output is summarized; key numbers are exact.

Previous phases: `plan/history.md`, `plan/chat-history-p3.md`, `plan/chat-history-p4.md`.

---

## Request: "now work on phase 5"

### 1. Simulation days (fixed before any simulation)

- **Selection rule:** with seed 42, one random Monday–Friday each, one extra random weekday, one Saturday, and one Sunday, from 8–30 March. 31 March is excluded because its service day runs past midnight into 1 April, which is outside the data.
- **Days:** **8 (Sat), 10 (Mon), 19 (Wed), 20 (Thu), 21 (Fri), 23 (Sun), 25 (Tue), and 27 (Thu) March 2025**. The pilot day is **19 March**.
- Recorded in the config (`split.sim_days`, `pilot_day`) and in protocol §3.3.

### 2. Building blocks

| File | What it does |
|---|---|
| `zone_edges.py` (extended) | Also writes `edge_zone.json`: the zone of all 11,575 edges (nearest zone for edges outside every polygon) |
| `demand_generator.py` | Seeded 10% sample of a service day (04:00–04:00), with length-weighted pickup and drop-off edges. **Pilot day: 10,314 requests** |
| `fleet_generator.py` | Taxis placed by train-period zone shares; EV or ICE vType; run `.sumocfg` |
| `dispatch/reactive.py` | Pure function (details in §4) |
| `sumo_controller.py` | The TraCI loop (details in §3) |
| `metrics/performance.py` | All run metrics |
| `dispatch/predictive.py` | Pure function (details in §6) |
| `simulation/reposition.py` | Forecasts, supply counting, and the decision clock for repositioning |
| `run_experiments.py` | Parallel batches, cached results, failure log |
| `dispatch/fleet_optimizer.py` | F_min search |
| `calibrate_speed.py`, `fit_eta.py`, `validate_dispatch.py`, `pilot_report.py` | Calibration, ETA fitting, validation, and the pilot chart |

- Taxi and car permissions are identical on every edge, so the strongly-connected guarantees carry over to `vClass="taxi"`.
- The config now has `scenarios` S0–S4, `fleet_sizes`, `speed_calibration`, `eta_correction`, `charging: off`, and `max_parallel: 6`.

### 3. First runs and fixes

**Smoke run** (1 h, 20 taxis, 08–09):
- Service 13.5% (expected for 20 taxis); runtime 23 s.
- Ledger total = odometer total exactly (419.2 km). Occupied distance matches SUMO's count within 3% (285 vs 293 km).

**Problems found and fixed:**

| Problem | Fix |
|---|---|
| TraCI warnings: step time must be a float | Pass `float(t)` |
| **Energy too high** (0.63 kWh/mile): `totalEnergyConsumed` ignores regenerative braking (163.3 kWh consumed vs 115.4 kWh recovered) | Report **net** battery energy from tripinfo. About 0.16–0.17 kWh/mile; SUMO's default EV model has no HVAC load, so it is below the baseline's 0.30 assumption (for Experiment E) |
| Waits above the 10-minute limit: router ETAs are too optimistic (actual ÷ predicted median 2.0) | ETA correction (§5) |

### 4. Reactive dispatcher (T5.3)

- **Rule:** oldest request first; shortlist the 6 nearest idle taxis by straight line (more precise than the plan's zone matrix, a recorded deviation); router ETA ÷ speed factor × ETA correction; assign only if the taxi can arrive within the remaining 10-minute budget.
- **Tests:** 7 unit tests (nearest wins, oldest first, no double assignment, infeasible or unreachable skipped, only idle taxis).
- **Speed-up added later:** a straight-line lower bound at top network speed prunes router calls. Decisions are identical (tested).

### 5. Calibration (T5.4)

**Speed factors.** Probes: 500 TLC trips per bucket from train and validation days, driven as cars in SUMO. Converged in 5 iterations:

| Bucket | Factor | SUMO ÷ TLC |
|---|---:|---:|
| Night | 1.526 | 1.033 |
| Weekday AM peak | 0.762 | 0.987 |
| Weekday PM peak | 0.731 | 0.995 |
| Weekday off-peak | 0.809 | 0.986 |
| Weekend | 0.902 | 0.998 |

- Correlation r = 0.74–0.79.
- **Surprise:** at night SUMO was *slower* than real taxis (factor above 1). SUMO's guessed signal timings are not coordinated like Manhattan's green waves, so the factors absorb signal artefacts as well as congestion. Recorded as a limitation.

**ETA correction:**
- **First attempt (dropped):** a fit from the probes against free-flow routes gave 2.5–3.9×. That would over-correct, because the controller's `findRoute` already uses partly learned edge times.
- **Final method:** a full-day run on **validation day 5 March** (never a test day), comparing the controller's own predicted ETAs with actual pickup times. Result: **1.746 / 1.788 / 1.829 by day, 2.721 at night**; weekend uses the median of the others because Wednesday has no weekend hours.
- That run: 450 taxis, 11,669 requests, 100% served, mean wait 4.38 min, 12.1 min wall time.

### 6. Predictive repositioning (T5.7)

- **Rule:** at each 30-minute boundary, share the supply (idle taxis, plus occupied taxis at their drop-off zone, plus taxis already repositioning at their target) in proportion to forecast demand. Then move surplus idle taxis to deficit zones, shortest first, never on a trip longer than the window.
- **Leakage rule:** longer intervals scale the *current* window's forecast; the next window's forecast depends on demand not yet seen.
- **Tests:** 7 unit tests.

### 7. Parallel runner (T5.11) and the 4-run smoke batch

- RAM is the limit, not CPU: about 9 GB free of 24 GB, because other containers are running. Set **`max_parallel: 6`**.
- **Smoke batch** (S0–S3, 60 taxis, 08–09): passed, 4 runs in under 2 minutes.
  - S0 and S1 gave identical movements, as designed.
  - The gasoline HBEFA4 model gave 445 kg CO₂ for 699 miles (about 14 mpg in stop-and-go), against 249 kg at the assumed 25 mpg. Both will be reported.

### 8. Pilot, first version (T5.6), later archived

S2 at 100–800 taxis showed F_min between 300 and 400, with the wait targets binding first. Small fleets were very slow (92 min at 100 taxis), so the lower-bound prune was added.

### 9. Validation, first version, which uncovered a major bug

**Cross-check at 350 taxis:**
- Ours: service 99.3%, mean wait 5.27 min.
- Greedy: service 99.6%, mean wait 6.83 min (P90 16.5).
- The 5% wait criterion fails because greedy assigns taxis without checking arrival feasibility. Reported as is.

**Bug: repositioning never happened.** The predictive runs had 1,845 moves but **0.0 km** of repositioning.
- **Cause:** SUMO's `stop` idle mode re-parks an idle taxi *every step*. `changeTarget`, `resume`, and `replaceStop` all fail to move it. The Phase 1 test had used a *moving* taxi.
- **Fix (decision D14):** SUMO runs `randomCircling`, and **the controller parks robotaxis itself** with a long parking stop, removing it before repositioning or dispatching. All three operations were tested on the small grid, including 3 of 3 passengers delivered from parked taxis.
- **Follow-up bug:** most park attempts failed with "not allowed to stop on lane". **Lane 0 is a sidewalk** (`--sidewalks.guess`). Fixed by using the rightmost lane that allows taxis and skipping edges under 10 m. Idle drift fell from 1,458 to 106 km per hour.
- The 14 affected S2/S3 results were moved to `results/experiments/archive_v1_sumo_parking/`. The greedy, S0/S1, and ETA-fit runs were unaffected and kept.

### 10. The big batch, three attempts

1. **Crashed at start:** the ad-hoc batch script had no `if __name__ == "__main__":` guard (spawned workers re-import the main module).
2. **All 20 runs failed** with "Vehicle 'taxi0' is not known". **All 300 taxis left the simulation at about 12:00**, 8 h after starting: SUMO's taxi device has a default `device.taxi.end` of 8 h, and a cruising taxi is removed at shift end. Confirmed on the small grid. Fixed with `device.taxi.end = 1e7`, and the controller now raises if any taxi disappears.
3. **Completed** (20 runs, then the F_min search, then validation). Six runs showed absurd mileage (up to 2.2 million km). While a vehicle teleports, `getDistance` returns SUMO's invalid value (−2³⁰), and the ledger booked the jump. Fixed by skipping negative readings. **The six runs were re-run.** Service and wait came out identical, so the simulation is deterministic, and the mileage is now correct.

### 11. Results (pilot day 19 March, 10% demand)

**Pilot (S2):**

| Fleet | Service | Mean wait | P90 wait | Empty share | Runtime |
|---:|---:|---:|---:|---:|---:|
| 100 | 52.3% | 8.68 | 11.93 | 27.5% | 40 min |
| 200 | 86.8% | 8.06 | 12.30 | 30.6% | 48 min |
| 300 | 97.8% | 6.12 | 11.37 | 28.9% | 39 min |
| 400 | 99.8% | 4.76 | 9.85 | 25.4% | 25 min |
| 500 | 99.9% | 4.11 | 8.70 | 23.5% | 22 min |
| 600 | 100% | 3.69 | 7.80 | 21.6% | 24 min |
| 700 | 100% | 3.29 | 6.97 | 19.9% | 24 min |
| 800 | 100% | 2.99 | 6.16 | 18.5% | 23 min |

The fleet grid for Phase 6 is **200, 250, 300, 350, 400, 450, 500, 600**.

**F_min (parallel k-section search to ±10):**
- **S2 (reactive): 400** (395 infeasible). Service 99.8%, mean wait 4.76, P90 9.85.
- **S3 (predictive, XGBoost): 265** (255 infeasible). Service 97.0%, mean wait 4.59, P90 9.82.
- That is **34% fewer vehicles.** It is preliminary: one day only. The 8-day result comes in Phase 6.

**Validation at 350 taxis** (`dispatch_validation.csv`):

| Variant | Service | Mean wait | P90 | Empty share | Repositioning km |
|---|---:|---:|---:|---:|---:|
| Reactive (ours) | 99.2% | 5.32 | 10.68 | 26.8% | 0 |
| Greedy (SUMO) | 99.6% | 6.83 | 16.45 | 30.3% | 0 |
| Predictive, perfect forecast | 100% | 3.03 | 6.14 | 49.1% | 27,934 |
| Predictive, XGBoost | 99.9% | 3.07 | 6.42 | 44.1% | 21,223 |

- **Cross-check:** service within 5% (pass); mean wait **fails** the 5% criterion. Greedy is worse because it ignores arrival feasibility.
- **Sanity test: passes.** Perfect forecast is no worse than reactive.

**Trade-offs visible already** (preliminary):
- At their F_min, predictive emits **0.294 kg CO₂ per trip** vs reactive's **0.228**, because of 13,614 km of repositioning. The EV fleet is still far below the hybrid estimate (0.757 kg per trip).
- Repositioning grows with fleet size: 12,234 km at 250 taxis, 33,973 km at 500.
- Teleports are about 40–80 per day with predictive, vs about 20 reactive.
- One predictive taxi would run its 60 kWh battery flat (minimum end SOC −6.7% at 350 taxis). Charging matters for a few taxis.

### 12. Tests and documentation

- **64 tests pass.** New ones:
  - `tests/test_dispatch.py`: 17 tests (reactive, predictive, lower-bound prune, fleet optimizer).
  - `tests/test_simulation.py`: 6 tests (request counts, edges valid, reproducibility, fleet placement, edge-zone coverage, calibration present).
- **Gate G4: passed.**
- **Documentation:**
  - Plan: T5.1–T5.11 "Done" notes, new decision D14, G4 marked passed.
  - Protocol: v1.2, the dispatch rules stated precisely.
  - README and CLAUDE.md: new commands and the SUMO taxi pitfalls.
  - `plan/history.md`, this file, and `docs/tutorial-p5.md`.

## State at end of Phase 5

- **Phases 1–5 are done.** Next is Phase 6: the 8-day experiments (Main grid S2/S3 × 8 sizes × 8 days, S0/S1/S4, Experiments A, C, E, F).
- **Runtime estimate for Phase 6:** about 30 min per run with 6 in parallel. The Main grid alone is 128 runs, about 11 hours; plan overnight batches.
- **Open items:**
  - **Repositioning damping:** an Experiment C variant to test whether it reduces empty miles without losing the fleet reduction.
  - **Charging:** report how many taxis would need charging.
  - The literature review still needs the student's verification and rewrite.
