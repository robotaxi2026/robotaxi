# Project History: Planning and Build Sessions with Claude Code

This is a chronological record of the working session that produced the executable plan, Phase 1, and Phase 2. Each entry gives the request, what was done, and the decisions made with their reasons. Tool output is summarized; key numbers are recorded exactly.

---

## 1. Review the draft plan and write an executable plan

**Request:** Review `plan/robotaxi_project_plan.draft.md` and write an executable project plan in the same directory.

**Done:** I read the draft, `README.md`, `docs/sumo-setup.md`, `docker-compose.yml`, and `test_traci.py`, then wrote `plan/robotaxi_project_plan.md`: phases split into numbered tasks, each with outputs and an acceptance check, plus go/no-go gates, a config file, a risk register, and a definition of done.

**Problems found in the draft and the decisions taken:**

| # | Problem in the draft | Decision |
|---|---|---|
| D1 | SUMO is called optional in one place and is the main experiment engine in another | Initially: a Python simulator as the main engine. Revised in §2 |
| D2 | Example fleet sizes (100–400) are far too small for Manhattan, which has about 100k trips a day | Simulate a fixed 10% sample of trips; choose fleet sizes from a pilot run |
| D3 | S0, S1, and S2 use identical dispatch, so S1 and S2 would give the same result | Revised in §2 (idle behaviour) |
| D4 | S0 is called a "historical baseline", but vehicle movements are not observable | S0 is simulated, and its empty miles are labelled *simulated* |
| D5 | Assumes gasoline taxis, but most of the NYC fleet is hybrid | Report both a gasoline and a hybrid baseline |
| D6 | No data period chosen | Initially Jan–Mar 2024. Revised in §4 |
| D7 | No travel-time model | Zone-to-zone travel-time matrix built from TLC trips |
| D8 | Risk of evaluating the forecaster on days it trained on | Chronological split; simulate only on test days |
| D9 | "Multiple seeds" does not suit a mostly deterministic simulator | Use simulated days as paired replicates |
| D10 | Minor errors: "three charts" lists four; island and Unknown zones included | Fixed |
| D11 | Boundary-crossing trips left undecided | Manhattan→Manhattan trips as primary; pickup-in-Manhattan as a sensitivity check |

## 2. Make SUMO the simulation engine

**Request:** SUMO is already set up with Docker Compose, so use it for the simulation.

**Done:** I inspected the container: SUMO v1.29, 22 cores, TraCI tools under `$SUMO_HOME/tools`, taxi-device options (`--device.taxi.dispatch-algorithm traci`, `idle-algorithm stop|randomCircling|taxistand`), the battery device, and `--mesosim`. I also found that the container's Python has a numpy 2 / pandas incompatibility, and that this SUMO build has no hybrid emission class.

I then rewrote the plan around SUMO:
- **D1:** SUMO runs every experiment. Network building moves early, alongside the baseline analysis. Dispatch logic is pure Python so it can be unit-tested.
- **D3:** S0 and S1 (human taxis) cruise when idle (`randomCircling`); S2–S4 (robotaxis) park when idle (`stop`). S0 and S1 differ only in emission class.
- **D5:** Gasoline uses SUMO's HBEFA4 class; hybrid CO₂ is computed afterwards from mileage.
- **D7:** SUMO edge speeds are calibrated per time bucket to match TLC median travel times (target ±10%).
- **D12 (new):** SUMO servers run in the container and the controller runs on the host over TraCI. Compose ports are opened to `8813-8836` for parallel runs.
- Added the SUMO taxi smoke test (T1.4), the zone-to-edge mapping, a cross-check against SUMO's built-in `greedy` dispatcher, an experiment matrix of about 200 runs, and SUMO-specific risks (runtime, connectivity, dispatching repositioned taxis).

## 3. Remove the timeline

**Request:** Remove the timeline and keep only the phases.

**Done:** I removed the 16-week duration, the week ranges on phase headings, the weekly checklist, and the buffer rule. Week references in tasks and gates were reworded in terms of phases or tasks.

## 4. Switch to 2025 data

**Request:** Use 2025 data instead of 2024, to be more up to date.

**Done:** I updated the plan for 2025:
- **Data period:** Jan–Mar 2025. 1–4 January 2025 are dropped because congestion pricing began on 5 January 2025, so the whole period falls under one pricing regime.
- **Config:** a new `start_date: "2025-01-05"` setting.
- **Split:** train up to 2025-02-28, validation up to 2025-03-07, test 2025-03-08 to 03-31.
- **Holidays:** MLK Day (2025-01-20) and Presidents' Day (2025-02-17).
- **Schema:** the 2025 files include the new `cbd_congestion_fee` column, which is kept for description.

## 5. Phase 1: Research foundation

**Request:** Start Phase 1.

**Done:**
- **T1.3 Environment:**
  - Created the project directories, `.venv` with all packages, `requirements.txt`, `config/experiment_config.yaml`, and `.gitignore`.
  - Host `traci` and `sumolib` are **1.29.0**, matching the container.
  - Changed Compose ports to `8813-8836` and recreated the container.
- **T1.4 SUMO taxi smoke test:**
  - Built a 5×5 grid network (`sumo_projects/taxi_hello/`) with 2 taxis and 3 persons riding with `lines="taxi"`, using the TraCI dispatcher.
  - Wrote `src/simulation/sumo_server.py` (starts SUMO in the container, connects over TraCI) and `src/simulation/smoke_taxi.py`.
  - Problem 1: Docker's port proxy accepts the TCP connection before SUMO is listening, then drops it. **Fix:** retry until a `getVersion()` handshake succeeds.
  - Problem 2: a SUMO server waiting for a client ignores SIGTERM. The orphaned process was killed with `kill -9`, and `stop_all_sumo()` was added for future cleanup.
  - **Result: all checks passed.** All 3 persons were delivered, with waits of 43, 28, and 143 s. Battery energy was recorded (1,066.7 and 457.5 Wh). **A repositioning taxi is still idle and can still be dispatched, so risk R3 is resolved.**
- **T1.2 Research protocol:** `reports/research_protocol.md`, with hypotheses H1, H2, H3a, and H3b and their rejection criteria, the data split, the S0–S4 scenarios, service targets (≥95% served, mean wait ≤5 min, P90 ≤10 min, cancellation after 10 min), metrics, evidence labels, assumptions, the statistics plan (Wilcoxon signed-rank across 8 paired days), and a change log.
- **T1.1 Literature review:** `reports/literature_review.md`, with 16 well-established sources covering NYC taxi data, forecasting, rebalancing, fleet sizing, energy and emissions, and SUMO; a research-gap table; and a reading-notes checklist. **The student must check each citation and rewrite the summaries in their own words.**
- Added `tests/test_config.py` (4 tests, passing). Recorded the R3 and R6 findings in the plan's risk register.

## 6. README and CLAUDE.md

**Request:** Rewrite `README.md` and add `CLAUDE.md` at the root.

**Done:**
- The README was empty on disk. The old version had two ChatGPT links, one containing a personal name, and those were not restored.
- **New README:** project overview, approach, scenario table, phase status, setup steps (Docker, venv, tests, smoke test), architecture diagram, repository layout, and data sources.
- **New CLAUDE.md:**
  - Which documents are authoritative: the plan, the protocol, and the config.
  - Architecture: SUMO in Docker, Python on the host, container paths, pure-Python dispatch.
  - Commands and gotchas: the port-proxy race, orphaned SUMO servers, broken container pandas, version pinning.
  - Research rules: no leakage, evidence labels, no fabricated numbers, logged cleaning, fixed seeds, student authorship.
  - Conventions.

## 7. Phase 2: Data pipeline

**Request:** Start Phase 2.

**Done:**
- **T2.1** `src/data/download_data.py` (idempotent; extracts zip files safely). Downloaded the Jan–Mar 2025 yellow-taxi files (59–70 MB each), the zone lookup, and the zone shapefile.
- **T2.2 exploration findings:**
  - **15–22% of rows have a missing `passenger_count`** (together with 4 other fields). All of them have `payment_type = 0`, with plausible durations, distances, and fares, so they are real trips and are **kept**. They have more zero-distance records than other trips (7.8% against 1.3%), and the 0.1 mi rule removes those.
  - 86 pickups fall outside their file's month, the earliest from 2007.
  - Manhattan-internal trips: median 10.9 min and 1.5 mi; 99.9th-percentile speed 31.7 mph. 3.0% are under 0.1 mi.
  - 94.9% of trips that start in Manhattan also end there.
  - 69 Manhattan zones in the lookup, 66 after exclusions.
  - Notebook: `notebooks/01_data_exploration.ipynb`, with charts in the default validated palette. A chart title that claimed missing-count trips "look normal" was corrected after the chart showed the zero-distance spike.
- **T2.3** `src/data/clean_data.py`: ordered rules, with rows removed per rule logged to `results/tables/cleaning_log.csv`.

  | Rule | Removed | % of raw |
  |---|---:|---:|
  | Raw rows | 11,198,026 | 100 |
  | Outside study period | 364,099 | 3.25 |
  | Outside study area | 1,807,698 | 16.14 |
  | Duration outside 1–180 min | 98,123 | 0.88 |
  | Distance outside 0.1–50 mi | 212,385 | 1.90 |
  | Speed > 60 mph | 421 | 0.00 |
  | **Kept** | **8,715,300** | **77.83** |

  That is about 101k trips a day over 86 days.
- **T2.4** `src/data/zones.py`: 66 zones dissolved by LocationID, saved as `taxi_zones.geojson` (EPSG:4326).
- **T2.5** `src/data/demand_aggregation.py`: full 30-minute grid of 66 × 4,128 = 272,448 rows with zeros filled, plus hourly, daily, and per-zone statistics. Top zones: Midtown Center (453k pickups) and Upper East Side South (453k).
- **T2.6** `src/data/travel_matrix.py`:
  - **Decision:** built from train and validation days only (up to 7 Mar), to prevent test-day leakage into the simulator's travel-time estimates.
  - The first version used one median speed per bucket to fill pairs with few trips. That gave Upper East Side North → Financial District North at night as 38 min, against about 22 min observed in the daytime.
  - **Replaced with tiers:** *observed* (at least 10 trips), then *pooled* (the pair's all-bucket median × the bucket's ratio), then *geometric* (centroid distance × 1.3 with a distance-banded speed). The night cell is now 19.1 min.
  - Results: observed cells cover **99.8% of trips**. The geometric tier's median absolute error on observed cells is **13.9% for duration and 8.8% for distance**. Median speeds by bucket are 8.3–11.8 mph.
- **T2.7** `tests/test_data.py`: 13 data tests (17 including the config tests), all passing.
- **Gate G1 passed:** `python -m src.data.pipeline` rebuilds everything from an empty `data/processed` in about 41 s, identical to the previous build.
- Updated the plan (T2.3, T2.6, and G1 marked done), the README status, and the CLAUDE.md commands.

## 8. Record the history (first version)

**Request:** Record the whole chat history in `plan/history.md`.

**Done:** This file.

## 9. Phase 2 tutorial

**Request:** Write a step-by-step tutorial for Phase 2, explaining what to do and what to check, in `docs/tutorial-p2.md`.

**Done:** A student-facing tutorial with 8 steps (one per task, plus the reproducibility gate). Each step has the command to run, why it matters, and a checklist of the expected numbers. It also includes "try it" prompts, a list of what to record for the paper, and five review questions.

## 10. Phase 3: Baseline analysis and SUMO network

> The full Phase 3 record is in `plan/chat-history-p3.md`, and the student tutorial is in `docs/tutorial-p3.md`. From Phase 3 on, each phase gets its own `chat-history-pN.md` and `tutorial-pN.md` (rule in CLAUDE.md).

**Request:** Work on Phase 3.

**Done:**
- **Network (T3.4, T3.5):** `src/simulation/build_network.py`.
  - Downloads drivable OSM roads from Overpass for the Manhattan borough (relation 8398124, Wikidata Q11299), plus a **Queens connector strip**. Roosevelt Island, zone 202 with 0.0034% of pickups, is reachable by car only from Queens; it was kept rather than dropped from the study.
  - Turn restrictions included (1,027 relations).
  - netconvert runs in Docker, then the network is trimmed to the **largest strongly connected component** using Kosaraju's algorithm in sumolib. This removed 236 edges (Midtown) and 395 (Manhattan).
  - Results: Midtown 2,661 edges; Manhattan 12,766 edges and 6,582 nodes; both 100% strongly connected.
- **Validation:** `src/simulation/validate_network.py`.
  - Random routes: 50/50 (Midtown) and 200/200 (Manhattan), in both sumolib and duarouter. Zone-to-zone routes: 4,290/4,290.
  - Landmark routes: Battery Park ↔ Inwood 16.3 / 16.7 km.
  - A first landmark lookup by coordinates failed for Randalls Island (the point was in a park). It was replaced with representative zone edges plus the all-pairs check.
- **Zone edges (T3.6):** `src/simulation/zone_edges.py`. A route trace showed **Midtown → Roosevelt Island at only 3.4 km**: the island's "longest edge" was the Queensboro Bridge, which passes over it. Fixed by importing OSM `bridge`/`tunnel` tags and excluding them, along with motorways and trunk roads. The route is now 7.8 km via Queens. Result: 11–348 edges per zone (median 99). A map was checked visually and a regression test added.
- **Emissions (T3.3):** `src/metrics/emissions.py`.
  - Looked up EPA **eGRID2023 rev2** and confirmed it against the XLSX: NYCW total output CO₂ = **864.469 lb/MWh**, which is 0.39212 kg/kWh generated. Grid gross loss is 4.2%, and NYCW generation is 98% gas.
  - The EV chain is battery → ÷ charging efficiency (0.90) → ÷ (1 − 0.042) → × grid factor. CO₂ is used rather than CO₂e, to match the EPA gasoline factor.
  - 10 unit tests.
- **Baseline (T3.1, T3.2):** `src/analysis/baseline.py`.
  - Findings: 101,341 trips/day; **peak hour 11,552** (2.7× the average, above the plan's 6–8k estimate); weekday and weekend daily totals are similar, but weekends run late at night; Saturday is busiest (121k), Monday quietest (78k, including two holiday Mondays); median trip 1.54 mi / 10.9 min; 78.3% of trips paid the congestion fee.
  - Emissions lower bound for passenger miles only (Estimated), in g CO₂ per passenger-mile: gasoline 355.5, hybrid 197.5, EV 136.4. EVs beat hybrids by only about 31% because the NYC grid is gas-heavy.
  - Chart fixes after visual review: title/subtitle overlaps, map labels covering zones, a title running off the edge, "1000k" axis labels, and titles that didn't state the finding. A hidden crash, where a traceback was masked by `| tail`, was also found and fixed.
- **Report (T3.7):** `reports/baseline_report.md`, with every number tagged Observed or Estimated.
- **Tests:** `tests/test_phase3.py` added; **34 tests pass**. **Gate G2 passed.** Plan, README, and CLAUDE.md updated.

## 11. Re-scope: Roosevelt Island excluded

**Request:** Keep the project simple: focus on Manhattan but exclude Roosevelt Island.

**Done:**
- Zone 202 excluded, giving 65 zones (config, protocol v1.1 change log, plan decision D13).
- Queens connector strip removed from the network download.
- Pickup edges now also exclude bridge approach/exit ramps.
- Everything rebuilt:
  - 8,712,102 trips.
  - Manhattan network 11,575 edges, 100% strongly connected.
  - 4,160/4,160 zone pairs routed.
  - 101,304 trips/day; peak hour 11,545.
- 35 tests pass. Details in `plan/chat-history-p3.md` (Request 3).

## 12. Phase 4: Demand forecasting

**Request:** Work on Phase 4. Full record: `plan/chat-history-p4.md`; tutorial: `docs/tutorial-p4.md`.

**Done:**
- 15 leakage-tested features (246,480 rows) and a chronological split.
- 4 models tuned on validation and refit on train + validation.
- **Test MAE:** historical average 6.372, Ridge 6.123, Random Forest 5.611, **XGBoost 5.313** (Poisson objective).
- **H1 supported (−16.6%)**; XGBoost wins every segment.
- Exact TreeSHAP: `lag_1` and `lag_336` dominate.
- Forecasts exported (74,880 rows, no actual demand).
- A retrain is identical. 41 tests pass. **G3 passed.**

## 13. Phase 5: SUMO robotaxi simulation and dispatch

**Request:** Work on Phase 5. Full record: `plan/chat-history-p5.md`; tutorial: `docs/tutorial-p5.md`.

**Done:**
- Simulation days fixed in advance; scenario generators; TraCI controller; pure reactive and predictive dispatchers; metrics.
- Speed calibration within 3.3% in every bucket. ETA correction fitted on validation day 5 Mar.
- Bugs found and fixed:
  - repositioning parked taxis is impossible in SUMO's stop mode, so the controller now parks taxis itself;
  - lane 0 is a sidewalk;
  - SUMO's 8-hour taxi shift removed taxis at 12:00;
  - invalid odometer readings during teleports.
- Pilot: F_min(reactive) is between 300 and 400. Pilot-day F_min: **S2 400, S3 265**.
- Predictive waits are much shorter, but empty share rises from 27% to 44% at 350 taxis.
- Cross-check vs greedy fails the 5% wait criterion (greedy is worse). The perfect-forecast sanity test passes.
- **G4 passed.**

---

## Current state

- **Phases 1–5 are done (65-zone scope).** Next is Phase 6: the 8-day experiments.
- **Open items:**
  - The literature review needs the student to check and rewrite it, and to add a recent SUMO taxi study.
