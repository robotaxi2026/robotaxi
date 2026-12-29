# Robotaxi Fleet Optimization in Manhattan: Executable Project Plan

> Source: `plan/robotaxi_project_plan.draft.md`. This version turns the draft into concrete tasks, each with commands, output files, and acceptance checks. Where the draft was ambiguous or contradicted itself, this plan makes a decision, listed in §1 so it can be reversed deliberately.

**Research question:** Can ML demand forecasting plus predictive repositioning reduce the number of vehicles needed to serve Manhattan yellow-taxi demand at equal service quality, and how much energy and CO₂ does that save?

**Simulation engine:** SUMO, running in the project's Docker Compose container (`sumo-sim`, SUMO 1.29). A Python controller drives it through TraCI using SUMO's built-in **taxi device**. Python handles the business logic: forecasting, dispatch, repositioning, and metrics. SUMO handles road-network movement, travel times, and energy and emissions.

---

## 1. Review of the draft: decisions and corrections

| # | Issue in draft | Decision in this plan |
|---|---|---|
| D1 | The draft contradicts itself on SUMO's role: §12 calls it optional, while §10 and §15 make it the experiment engine. It also schedules SUMO near the end, which is too late for the main engine. | **SUMO is the simulation engine for all experiments.** Network building starts in **Phase 3**, alongside the baseline analysis, so the riskiest SUMO step is de-risked early. Dispatch logic is written as plain Python functions (no TraCI calls inside), so it can be unit-tested without SUMO. |
| D2 | The example fleet sizes (100–400) are far too small for all of Manhattan. Yellow taxis make about 80–110k Manhattan-internal trips a day, with peaks around 6–8k per hour, which implies thousands of vehicles. Thousands of vehicles with TraCI control over 24 h would also make each SUMO run slow. | **Simulate a fixed, seeded 10% sample of trips** (`demand_sample_frac: 0.10`). Choose the fleet-size grid after a pilot run (T5.6). Report results as the "10% demand scenario". Run a scale check at 25% demand (Experiment F) to show how fleet size scales. |
| D3 | In S0, S1, and S2 the dispatch is identical and only the vehicle type differs, so S1 and S2 would produce the same result. | Give S1 and S2 different **idle behaviour**, which SUMO supports natively. **Human taxi (S0, S1):** `idle-algorithm=randomCircling`, meaning the driver cruises for hails. **Robotaxi (S2–S4):** `idle-algorithm=stop`, meaning the vehicle parks until it is dispatched or repositioned. S0 and S1 differ only in `emissionClass`. |
| D4 | The draft calls S0 a "historical baseline", but historical vehicle movements cannot be observed because the data has no vehicle IDs or GPS. | S0 is **simulated reactive dispatch with ICE vehicles that cruise when idle**. The paper must label S0 empty miles as *simulated* (draft §13.1). |
| D5 | The draft assumes gasoline taxis, but most of the NYC yellow fleet is hybrid. | **ICE gasoline:** run in SUMO with `HBEFA4/PC_petrol_Euro-6d`. **Hybrid:** SUMO has no hybrid class in this build, so hybrid CO₂ is computed afterwards from S0's simulated miles at about 45 mpg. Report both. |
| D6 | No data period is chosen. | **Use Jan–Mar 2025**, the most recent complete quarter that reflects current conditions. NYC congestion pricing began on 5 Jan 2025, so **drop 1–4 Jan 2025** to keep the whole study period under one pricing regime. Those days are also holiday-distorted. Document the CBD congestion fee as part of the study context. |
| D7 | Without other traffic, SUMO travel times in Manhattan will be unrealistically fast. A 10% taxi sample alone creates no congestion. | **Calibrate SUMO speeds to observed TLC travel times.** From the TLC trips, build a zone-to-zone median travel-time matrix per time-of-day bucket. Then fit a per-bucket edge-speed multiplier so SUMO's simulated taxi trip times match the TLC medians (T5.4). Background traffic (`randomTrips`/`routeSampler`) is an optional extension. |
| D8 | No rule keeps the forecaster from being tested on days it was trained on. | **Split chronologically.** The forecaster trains and validates on days up to 7 Mar 2025. SUMO runs only on test days (8–31 Mar 2025), using forecasts generated without seeing those days. |
| D9 | §9.4 asks for multiple random seeds, which do not make sense for a mostly deterministic simulator. | **Use test days as paired replicates.** Every scenario runs on the same 8 test days (6 weekdays and 2 weekend days) with a fixed edge-sampling seed. |
| D10 | Minor errors: §14.3 says "three charts" but lists four. Zones 103, 104, 105 (Governors/Ellis/Liberty Islands) and 264, 265 (Unknown) should be excluded. | Fixed. |
| D11 | Trips that cross the Manhattan boundary are left as "decide separately". | **Primary analysis:** Manhattan→Manhattan trips only. **Sensitivity check:** trips with a Manhattan pickup, with out-of-borough drop-offs clipped to the nearest boundary zone. Report the share of trips kept under each rule. |
| D12 | The existing Compose file exposes only one TraCI port (8813), so runs cannot be parallelised. The container's Python packages also have a numpy/pandas conflict. | **SUMO servers run in the container; the controller runs in the host venv** and connects over TraCI, matching `test_traci.py`. Expose ports `8813-8836` so up to 24 runs can execute in parallel (the container has 22 cores). Generated SUMO inputs go in `sumo_projects/`, which is mounted at `/projects`. |
| D13 | *(Re-scope after Phase 3.)* Roosevelt Island (zone 202) is reachable by car only via Queens, which forced a Queens street strip into the network. | **Exclude zone 202** to keep the project simple: 65 zones. It has 0.003% of pickups. The Queens strip was removed; the strongly-connected trimming drops the island's streets automatically. Logged in the protocol change log (v1.1). |
| D14 | *(Found in Phase 5.)* SUMO's `stop` idle mode re-parks an idle taxi on its current street every step, so it can never be repositioned (the Phase 1 test used a moving taxi). | SUMO runs in `randomCircling` mode and **the controller parks idle robotaxis itself**: a long parking stop on the rightmost taxi lane (lane 0 is often a sidewalk), removed before repositioning or dispatch. S0/S1 keep cruising. The greedy cross-check keeps SUMO's native mode. |

---

## 2. Fixed experimental parameters (`config/experiment_config.yaml`)

Write this file in Phase 1. **Every script reads from it, and no parameter is hard-coded.**

```yaml
seed: 42
data:
  years_months: ["2025-01", "2025-02", "2025-03"]
  start_date: "2025-01-05"            # first day of congestion pricing
  taxi_type: yellow
  borough: Manhattan
  exclude_zones: [103, 104, 105, 202, 264, 265]
  boundary_rule: internal_only        # internal_only | pickup_in_manhattan
cleaning:
  min_duration_min: 1
  max_duration_min: 180
  min_distance_mi: 0.1
  max_distance_mi: 50
  max_speed_mph: 60
  passenger_count_max: 6
split:
  train_end: "2025-02-28"
  val_end: "2025-03-07"               # test = 2025-03-08 .. 2025-03-31
  sim_days: [TBD: 6 weekdays + 2 weekend days from test period]
forecast:
  window_min: 30
  horizon_windows: 1
sumo:
  host_dir: sumo_projects/manhattan   # mounted in container as /projects/manhattan
  container_dir: /projects/manhattan
  net_file: manhattan.net.xml
  step_length_s: 1.0
  dispatch_period_s: 30
  base_port: 8813
  max_parallel: 16
  sim_begin: "04:00"                  # service day 04:00 -> 04:00 next day
  sim_end: "28:00"
  speed_calibration: {}               # filled by T5.4, per time bucket
simulation:
  demand_sample_frac: 0.10
  max_wait_min: 10                    # reservation removed if not picked up by then
  reposition_interval_min: 30
  vehicle_capacity: 1                 # no pooling in MVP
  fleet_sizes: [TBD after pilot T5.6]
vehicle_types:
  ice:      {emissionClass: "HBEFA4/PC_petrol_Euro-6d"}
  ev:       {emissionClass: "Energy/default", battery_wh: 60000}
service_targets:
  service_rate_min: 0.95
  avg_wait_max_min: 5.0
  p90_wait_max_min: 10.0
energy:
  ice_hybrid_mpg: 45                  # post-hoc hybrid baseline
  ice_gasoline_mpg: 25                # cross-check for SUMO HBEFA output
  kg_co2_per_gallon: 8.887            # EPA
  grid_kg_co2_per_kwh: TBD            # eGRID NYCW subregion; record year and source
  soc_init: 0.90
  soc_min: 0.15
```

---

## 3. Environment setup (Phase 1)

**Host (data, ML, controller):**
```bash
cd /mnt/c/github/robotaxi
python3 -m venv .venv && source .venv/bin/activate
pip install pandas numpy pyarrow geopandas shapely matplotlib seaborn plotly \
            scikit-learn xgboost joblib scipy pulp statsmodels pyyaml tqdm \
            shap jupyter pytest lxml
pip install traci sumolib                     # TraCI client; check compatibility below
pip freeze > requirements.txt
mkdir -p data/{raw/taxi_trips,raw/zones,raw/osm,processed} \
         src/{data,ml,dispatch,simulation,metrics} notebooks models \
         results/{experiments,charts,tables} config reports tests \
         sumo_projects/manhattan/{net,demand,fleet,runs}
```

**Container (SUMO):** this is already set up (`docker-compose.yml`, `docs/sumo-setup.md`). One change is needed in `docker-compose.yml`:
```yaml
    ports:
      - "8813-8836:8813-8836"
```
Then run `docker compose up -d`.

**Launching a SUMO server for one run.** The controller does this through a helper in `src/simulation/sumo_server.py`:
```bash
docker compose exec -d sumo sumo -c /projects/manhattan/runs/<run_id>/run.sumocfg \
    --remote-port <port> --num-clients 1
```

**Acceptance checks:**
- `python test_traci.py` still works against `hello.sumocfg`.
- `traci.getVersion()` reports a protocol version the host `traci` package accepts. If the versions mismatch, pin `traci`/`sumolib` to the release nearest the container's SUMO version, which is currently 1.29.
- `PYTHONPATH=$SUMO_HOME/tools` gives access to SUMO's Python tools (`osmGet.py`, `randomTrips.py`) inside the container.

---

## 4. Task plan

Every task lists its **outputs** and an **acceptance check**, and is done only when the check passes. Gates (◆) are go/no-go decision points.

### Phase 1: Research foundation

| ID | Task | Output | Acceptance check |
|---|---|---|---|
| T1.1 | Literature review of 8–12 sources: NYC demand forecasting, autonomous mobility-on-demand fleet sizing (e.g., Alonso-Mora et al. 2017 *PNAS*; Vazifeh et al. 2018 *Nature*), EV taxi energy, and SUMO taxi/DRT studies. | `reports/literature_review.md` | Each source has a summary and its relevance to this project. The review states the research gap. |
| T1.2 | Research protocol: hypotheses, S0–S4 definitions (§5), metrics (§6), service targets, and assumptions. | `reports/research_protocol.md` | H1–H3 are stated in falsifiable form. |
| T1.3 | Config file, environment, Compose port change. | `config/experiment_config.yaml`, `requirements.txt` | All §3 checks pass. |
| T1.4 | **SUMO taxi smoke test** on the `hello` network: 2 taxis and 3 persons with `<ride lines="taxi">`, using `--device.taxi.dispatch-algorithm traci`. The Python script calls `traci.person.getTaxiReservations()` and `traci.vehicle.dispatchTaxi()`. | `sumo_projects/taxi_hello/`, `src/simulation/smoke_taxi.py` | All 3 persons arrive. `--personinfo-output` shows their waiting times. |

**Hypotheses**
- **H1:** XGBoost beats the historical-average baseline on test MAE by at least 10%.
- **H2:** At equal fleet size, predictive repositioning lowers average wait time and raises service rate compared with reactive dispatch (S3 vs S2).
- **H3:** The minimum fleet size that meets service targets, F_min(predictive), is lower than F_min(reactive), and EV robotaxis emit less operational CO₂ per trip than the ICE and hybrid baselines, including repositioning miles.

### Phase 2: Data pipeline

| ID | Task | Output | Acceptance check |
|---|---|---|---|
| T2.1 | `src/data/download_data.py`: download `yellow_tripdata_2025-0{1,2,3}.parquet` from `https://d37ci6vzurychx.cloudfront.net/trip-data/`, plus `taxi_zone_lookup.csv` and `taxi_zones.zip`. The script is idempotent (safe to re-run). | `data/raw/...` | 3 files of about 3M rows each. The 2025 schema includes the new `cbd_congestion_fee` column; keep it for descriptive analysis. The lookup has 265 rows. |
| T2.2 | `notebooks/01_data_exploration.ipynb`: schema, nulls, ranges, out-of-month timestamps. | Notebook | Data-quality issues are listed. The §2 thresholds are confirmed or adjusted, with reasons. |
| T2.3 | `src/data/clean_data.py`: select columns, compute duration and speed, drop trips before `start_date`, apply the cleaning rules, filter to Manhattan per `boundary_rule`. **Log the number of rows each rule removes.** | `data/processed/trips_clean.parquet`, `results/tables/cleaning_log.csv` | All timestamps fall within the study months and all zones are in the Manhattan set. The share of rows kept is reported. **Done:** 8.71M trips kept (77.8% of raw rows; 8,712,102 after the D13 re-scope). Missing `passenger_count` (15–22% of rows, payment_type 0) is **kept**, because these are real trips. |
| T2.4 | Convert zones to GeoJSON (EPSG:4326), Manhattan zones only. | `data/processed/taxi_zones.geojson` | 65 zones after the D13 re-scope (69 in the lookup, minus 103–105 and 202). |
| T2.5 | `src/data/demand_aggregation.py`: build the full zone × 30-min grid with zeros filled in, plus hourly, daily, and per-zone statistics. | `zone_demand_30min.parquet`, `zone_hourly_demand.csv`, `zone_daily_demand.csv`, `trip_statistics.csv` | Grid row count equals zones × windows. The sum of demand equals the cleaned trip count. |
| T2.6 | `src/data/travel_matrix.py`: median TLC duration and distance per (PU zone, DO zone, bucket), with buckets night, weekday-AM-peak, weekday-PM-peak, weekday-offpeak, and weekend. **Built from train and validation days only (up to 7 Mar)** so no test-day information reaches the simulator. Cells with fewer than 10 trips are filled in tiers: *pooled* (the pair's all-bucket median scaled by a bucket ratio), then *geometric* (centroid distance × 1.3 and a distance-banded bucket speed). | `data/processed/travel_matrix.parquet`, `results/tables/travel_matrix_fallback_validation.csv` | This matrix is the **calibration target** for SUMO (T5.4) and the **ETA shortlist** for dispatch (T5.5). **Done:** observed cells cover 99.8% of trips; the geometric tier's median absolute error on observed cells is 14% for duration and 9% for distance. |
| T2.7 | `tests/test_data.py` | Tests | `pytest` passes. |

◆ **G1:** running `python -m src.data.pipeline` from an empty `data/processed` rebuilds all outputs. **Passed:** the rebuild takes about 40 s and its output is identical to the previous run.

### Phase 3: Baseline analysis and SUMO network

The baseline analysis is light, so this phase also builds the network, which is the riskiest SUMO step.

| ID | Task | Output | Acceptance check |
|---|---|---|---|
| T3.1 | Observed metrics: trips, passenger-hours, passenger-miles, temporal profiles, top zones. | `results/tables/observed_baseline.csv` | Every value is labelled *Observed*. **Done:** `src/analysis/baseline.py`; 101,304 trips/day; the peak hour reaches 11,545 trips (2.7× the average). |
| T3.2 | Six charts: zone × hour heatmap, choropleth, hourly profile, weekday vs weekend, distance histogram, top-20 origin–destination flows. | `results/charts/baseline_*.png` | Units are labelled on every chart. **Done:** 6 charts in `results/charts/baseline_*.png`, using the validated default palette. |
| T3.3 | `src/metrics/emissions.py`: ICE, hybrid, and EV-grid CO₂ functions with unit tests. Look up the eGRID NYCW factor and write it into the config. | Module and tests | Test case: 25 mi at 25 mpg gives 8.887 kg. **Done:** eGRID2023 rev2 NYCW = 864.469 lb/MWh = 0.39212 kg/kWh generated, plus 4.2% grid loss and 90% charging efficiency; 10 unit tests. |
| T3.4 | **Midtown pilot network.** Download OSM for 14th–59th St with `osmGet.py` or the Overpass API. Run `netconvert --osm-files ... --geometry.remove --ramps.guess --junctions.join --tls.guess-signals --tls.join --keep-edges.by-vclass passenger --remove-edges.isolated --keep-edges.components 1 --sidewalks.guess -o midtown.net.xml`. | `sumo_projects/manhattan/net/midtown.net.xml` | Opens in `sumo-gui`. `duarouter` routes 50 random edge pairs, with no disconnected one-way traps. **Done:** `src/simulation/build_network.py`: 2,661 edges, strongly connected; 50/50 routes in sumolib and duarouter. |
| T3.5 | **Full Manhattan network** with the same options. Check bridges and tunnels at the edges of the network, the FDR Drive and Henry Hudson Parkway, and turn restrictions. | `manhattan.net.xml` | 200 random edge pairs route successfully. A taxi can drive from the Battery to Inwood and back. **Done:** after the D13 re-scope: 11,575 edges, 931 turn restrictions, no Queens streets; 200/200 random routes and 4,160/4,160 zone-to-zone routes; Battery Park ↔ Inwood 16.3 km. |
| T3.6 | `src/simulation/zone_edges.py`: for each zone, list edges whose midpoint lies inside the zone polygon, that allow both passenger and pedestrian, and that are at least 20 m long. Use `sumolib.net.readNet` and `convertXY2LonLat` with shapely. Store edge lengths for length-weighted sampling. | `sumo_projects/manhattan/net/zone_edges.json` | Every zone has at least 5 edges. Edges plotted over the zone map look correct. **Done:** 65 zones with 11–346 edges each (median 97); bridges, tunnels, bridge ramps, motorways, and trunk roads excluded (the Queensboro Bridge had been mis-assigned to Roosevelt Island). |
| T3.7 | Baseline report. | `reports/baseline_report.md` | Uses the Observed / Estimated / Simulated labels. **Done:** `reports/baseline_report.md`. |

◆ **G2: Passed.** The full Manhattan network routes reliably and every zone has edges. (Fallback, had it failed: use the Midtown network plus Midtown-internal trips as the study area, and update the config and the paper scope.)

### Phase 4: Demand forecasting

| ID | Task | Output | Acceptance check |
|---|---|---|---|
| T4.1 | `src/ml/feature_engineering.py`: features from draft §6.2. Holidays: MLK Day (20 Jan 2025) and Presidents' Day (17 Feb 2025). Lags 1, 2, 48, and 336 and rolling means 3, 6, and 48 are computed **per zone after `.shift(1)`**. | `features.parquet` | **Leakage test:** a hand-recomputed random row matches. The first 7 days, where lags are NaN, are dropped. **Done:** 246,480 rows, 15 features (adds half-hour `slot`, `dropoffs_lag_1`, and train-only `zone_mean_train`); 50 hand-recomputed rows match. |
| T4.2 | Chronological split (D8). | Split | No date appears in more than one split. **Done:** train 12 Jan–28 Feb (149,760 rows), validation 1–7 Mar (21,840), test 8–31 Mar (74,880). |
| T4.3 | `src/ml/train_model.py`: (A) historical average by zone × hour-of-week; (B) Ridge; (C) Random Forest; (D) XGBoost with both squared-error and `count:poisson` objectives. Small grid search on the validation set with early stopping. | `models/demand_xgb.json`, `models/*.joblib` | Results are reproducible with the fixed seed. **Done:** 20 configurations tuned; best XGBoost is depth 6, lr 0.03, `count:poisson`, 2,204 trees (validation MAE 5.294). Poisson beat squared error in all 6 pairs. Refit on train + validation; a retrain gives identical results. |
| T4.4 | `src/ml/evaluate_model.py`: MAE, RMSE, and R², overall and by segment (AM peak, midday, PM peak, night, weekday, weekend, high-demand and low-demand zones). | `model_comparison.csv`, `model_segments.csv` | **H1 decided.** **Done:** test MAE: historical average 6.372, Ridge 6.123, Random Forest 5.611, **XGBoost 5.313** (R² 0.951). **H1 SUPPORTED (−16.6%)**; XGBoost wins every segment. |
| T4.5 | Charts: predicted vs actual for 3 zones, prediction heatmap, feature importance, SHAP. | `results/charts/ml_*.png` | — **Done:** 4 charts `ml_1`–`ml_4`; exact TreeSHAP shown on the log scale (Poisson). Top features: `lag_1` and `lag_336`. |
| T4.6 | Export forecasts for every (zone, window) in the test period. The SUMO controller reads only this file. | `data/processed/forecasts_test.parquet` | No NaNs. Full coverage of zones and windows. **Done:** 74,880 rows (65 × 1,152), forecasts are XGBoost and historical average for **full** demand (simulator scales by 0.10); actual demand deliberately excluded. |

◆ **G3: Passed.** XGBoost is the best model and H1 is supported. (Fallback, had it failed: use the best-performing model and report H1 as rejected.)

### Phase 5: SUMO robotaxi simulation and dispatch

**Architecture**

```
forecasts_test.parquet ─┐
trips_clean (sim day) ──┼─> src/simulation/demand_generator.py ──> persons.rou.xml  (ride lines="taxi")
zone_edges.json ────────┘   src/simulation/fleet_generator.py  ──> fleet.rou.xml    (taxis + vTypes)
                                                                       │
                            src/simulation/sumo_controller.py  <─TraCI─┤ sumo (Docker, --remote-port)
                              every dispatch_period_s:                 │  --device.taxi.dispatch-algorithm traci
                                reservations = person.getTaxiReservations(0)
                                fleet state  = vehicle.getTaxiFleet(-1)
                                plan = dispatch.<strategy>(state)      ← pure Python, unit-tested
                                vehicle.dispatchTaxi / changeTarget
                                odometer delta per taxi → mileage by state
                                drop reservations older than max_wait (person.remove)
                              at end: battery / emissions / personinfo → metrics JSON
```

**SUMO features used**
- **Persons with `<ride lines="taxi"/>`.** Each person departs at the historical pickup time, which is treated as the request time. Pickup and drop-off edges are sampled within the zone, weighted by edge length and seeded.
- **Taxis as vehicles with the taxi device** (`has.taxi.device=true`). Initial placement is proportional to first-hour demand. `--device.taxi.idle-algorithm` is set per scenario (D3).
- **Energy.** EV: `emissionClass="Energy/default"` with the battery device; read `device.battery.totalEnergyConsumed` at the end of the run. ICE: HBEFA4 class with `--device.emissions.probability 1`; take CO₂ from `--tripinfo-output` with `--tripinfo-output.write-unfinished`.
- **Outputs:** `--personinfo-output` (waiting times) and `--tripinfo-output`. Do **not** enable `--fcd-output` for full runs, because the files become far too large.

| ID | Task | Output | Acceptance check |
|---|---|---|---|
| T5.1 | `demand_generator.py` and `fleet_generator.py`: given a sim day, sample fraction, fleet size, scenario, and seed, write `persons.rou.xml`, `fleet.rou.xml`, and `run.sumocfg` to `sumo_projects/manhattan/runs/<run_id>/`. | Modules | The person count equals the sampled trip count. Every edge exists in the network. **Done:** `demand_generator.py`, `fleet_generator.py`. Pilot day has 10,314 requests (10%). Fleet placed by train-period zone shares. Taxi vType has `device.taxi.end=1e7` (SUMO's default 8 h shift removed cruising taxis at 12:00). Tests in `tests/test_simulation.py`. |
| T5.2 | `sumo_server.py` and `sumo_controller.py` skeleton: start the container server on a free port, connect, step the simulation, and close cleanly. Write a mileage ledger per taxi, classifying each `getDistance()` delta as `empty_pickup` (state 1), `occupied` (state 2/3), `reposition` (controller-flagged), or `cruise` (idle while circling). | Modules | A 1-hour run with 20 taxis completes. Ledger total ≈ `getDistance` total. **Done:** `sumo_controller.py`: 30 s steps, subscriptions, ledger, cancellation, speed factors. Ledger equals odometer exactly. SUMO's invalid distance (−2³⁰ during teleports) is skipped; six runs hit by it were re-run. **Controller-managed parking** (decision D14). |
| T5.3 | `src/dispatch/reactive.py`, a pure function: (pending reservations, idle taxis, ETA function) → assignments. Oldest reservation first, nearest idle taxi by ETA. ETA is looked up in the zone matrix to shortlist the top 5 candidates, then refined with `traci.simulation.findRoute` travel time. **Cross-check against SUMO's built-in `greedy` dispatcher** on the same day: service rate and average wait should be within about 5%. | Module and tests | **Invariant tests (mock state):** (a) no taxi is assigned twice; (b) served + dropped = total; (c) no assignment to a busy taxi. Cross-check passes. **Done:** `reactive.py` (pure): oldest first, 6 nearest by straight line, router ETA × calibration, assign only if feasible within the 10 min limit; a lower-bound prune gives identical decisions with fewer router calls. **Cross-check at 350 taxis:** service 99.2% vs greedy 99.6% (pass), mean wait 5.32 vs 6.83 min (**fail of the 5% criterion**: greedy ignores arrival feasibility, so its waits are longer; reported as is). |
| T5.4 | **Speed calibration** (D7). Run a free-flow probe: about 500 sampled origin–destination trips per bucket as single vehicles. Compare SUMO times with the TLC medians and fit one speed multiplier per bucket. The controller applies it at bucket boundaries, via `traci.edge.setMaxSpeed` on all edges or a vType `speedFactor`. Re-run the probe. | `results/tables/sumo_calibration.csv`, config `speed_calibration` | After calibration, the median ratio of SUMO to TLC time is within ±10% in every bucket. Report the correlation. **Done:** speed factors night 1.526, AM 0.762, PM 0.731, off-peak 0.809, weekend 0.902; median SUMO/TLC 0.987–1.033 (all within ±10%), r = 0.74–0.79. Dispatcher ETA correction fitted on validation day 5 Mar from the controller's own dispatch log: 1.75–1.83 by day, 2.72 at night (`fit_eta.py`). |
| T5.5 | `src/metrics/performance.py`: service rate, average and P90 wait from personinfo, mileage split, utilization (occupied vehicle-hours / fleet × hours), and kWh and CO₂ per served trip, including the post-hoc hybrid baseline. | `results/experiments/<run_id>.json` | All metrics in draft §9.2 are present. **Done:** `performance.py`: service, waits, mileage split, utilization, net battery energy (consumed − regenerated), CO₂ (EV grid, ICE HBEFA, hybrid estimated), SOC, ETA accuracy. |
| T5.6 | **Pilot:** a reactive robotaxi run (S2) on 1 weekday at 10% demand, with fleet sizes 100, 200, … up to the point where the service rate reaches about 99%. **Measure the wall-clock time per run.** | `pilot_service_curve.png`, runtime log | Pick 7–8 fleet sizes that bracket F_min(reactive) and write them to the config. If one run takes more than 60 minutes, see risk R1. **Done:** S2 at 100–800 taxis: F_min between 300 and 400; the **wait targets bind before the service rate**. 20–50 min per full day with 6 in parallel. `pilot_service_curve.png`. |
| T5.7 | `src/dispatch/predictive.py`, a pure function. Every `reposition_interval_min`: (1) read D̂_z for the next window; (2) compute targets T_z = D̂_z/ΣD̂ × (idle taxis + taxis that will be free within the window); (3) compute zone surplus and deficit; (4) greedily move surplus taxis to the nearest deficit zones by matrix ETA, skipping moves whose ETA exceeds the window length. The controller then calls `changeTarget` to a random edge in the target zone and flags the taxi as `reposition`. Reactive assignment still serves actual requests. | Module and tests | **Check in T1.4/hello first that a repositioning taxi can still be dispatched.** If it cannot, the controller must cancel the reposition before dispatching. **Sanity test:** with perfect forecasts (actual future counts), predictive is no worse than reactive. **Done:** `predictive.py` (pure) and `reposition.py`. Sanity test passes: perfect forecast at 350 taxis gives service 100% and wait 3.03 min vs reactive 99.2% and 5.32 min. |
| T5.8 | `src/dispatch/fleet_optimizer.py`: find F_min as the smallest grid fleet size that meets **all** service targets, refined by bisection to ±10 vehicles. | `results/tables/fmin.csv` | F_min is reported for both reactive and predictive. **Done:** parallel k-section search. **Pilot day: F_min(S2) = 400, F_min(S3) = 265** (−34%). The 8-day F_min is Phase 6 Main (cached runs reused). |
| T5.9 | *(Optional)* LP repositioning with `pulp` (minimize Σ x_ij·C_ij subject to supply and deficit). Compare with the greedy version on 3 days. | — | Do this only after T5.7 passes its sanity test. **Done:** Not done (optional). |
| T5.10 | *(Optional)* Charging: add `<chargingStation>`s in about 8 zones and enable `device.stationfinder`. **MVP alternative:** track SOC and report how many taxis would fall below `soc_min`. | Flag `charging: on/off` | The assumption is stated in the paper either way. **Done:** MVP: `charging: off`; SOC tracked against 60 kWh. Predictive runs leave 0–1 taxi below 15% (one would run flat at 350 taxis). |
| T5.11 | `src/run_experiments.py`: build the experiment matrix from the config, run in parallel with `joblib` (one port per worker), skip runs that already have a results JSON, and log failures. | Script | A 4-run batch completes in parallel. **Done:** `src/run_experiments.py`: spawn workers, one port each, result caching, failure log. `max_parallel: 6` (RAM-bound). The 4-run smoke batch passed. |

◆ **G4: Passed.** Reactive and predictive both run on the full network, calibration passes, and F_min exists for both strategies (pilot day: 400 vs 265).

### Phase 6: Experiments

All runs use the 8 sim days (D9), so every comparison is paired by day.

| Exp | Variables | Runs |
|---|---|---|
| **Main** | {S2 reactive, S3 predictive} × fleet grid (7–8 sizes) | 2 × 8 × 8 ≈ 128 |
| S0 / S1 | Human taxi (cruising) with ICE or EV class, at F_ref = F_min(S2) | 2 × 8 = 16 |
| S4 | Predictive at F_min(S3), from the Main grid and bisection | ~16 |
| A: forecast error | Predictive at F_min(S3) with D̂ × {0.8, 0.9, 1.1, 1.2} and perfect forecast | 5 × 4 days = 20 |
| B: time of day | Main results split by AM / midday / PM / night (no new runs) | 0 |
| C: reposition interval | {15, 60} min (30 is already in Main) | 2 × 4 days = 8 |
| E: energy sensitivity | Grid emission factor ±25%, hybrid mpg {40, 50}, EV class `MMPEVEM` vs `Energy/default` on 2 days | Post-processing + 4 |
| F: scale check | 25% demand at F_min × 2.5 for both strategies, 2 days | 4 |

That is about 200 runs in total. At 20–40 minutes per run with 16 in parallel, the whole set takes roughly 4–8 hours of wall-clock time. Re-estimate after measuring runtime in T5.6.

| ID | Task | Output | Acceptance check |
|---|---|---|---|
| T6.1 | Run all experiments. | `results/experiments/*.json` | Run count matches the matrix. Failures are re-run. |
| T6.2 | `notebooks/06_results_analysis.ipynb`: per-scenario mean, SD, and 95% CI across days. Paired comparisons by day: paired t-test, or Wilcoxon signed-rank when n = 8 is not normal. Report effect sizes and % improvement. | `results/tables/*.csv` | **H2 and H3 decided** with numbers. |
| T6.3 | Final charts: (1) fleet size vs service rate (S2, S3); (2) fleet size vs average and P90 wait; (3) mileage breakdown (occupied / empty pickup / reposition / cruise) for S0–S4; (4) CO₂ per trip and total for S0–S4, plus hybrid, with sensitivity bars; (5) forecast-error robustness; (6) `sumo-gui` screenshot of repositioning. | `results/charts/final_*.png` | — |

### Phase 7: Reporting

| ID | Task | Output | Acceptance check |
|---|---|---|---|
| T7.1 | Summary table (draft §14.4) with real numbers. | `results/tables/summary.csv` | Every cell is tagged Observed / Estimated / Simulated. |
| T7.2 | Paper, following draft §15. | `reports/research_paper.md` | Limitations section covers: no vehicle IDs; 10% demand scaling; speed calibration instead of background traffic; request time ≈ pickup time; no pooling; charging simplified; operational emissions only. |
| T7.3 | Presentation and demo. A short `sumo-gui` recording of Midtown during the AM peak comparing reactive and predictive. | Slides, video | — |

---

## 5. Scenario definitions

| Scenario | Dispatch | Idle behaviour | vType / energy | Fleet |
|---|---|---|---|---|
| S0 conventional taxi | reactive | `randomCircling` (cruise) | ICE HBEFA4; hybrid post-hoc | F_ref |
| S1 electric taxi | reactive | `randomCircling` | EV `Energy/default` | F_ref |
| S2 electric robotaxi | reactive | `stop` | EV | F_ref = F_min(S2) |
| S3 predictive robotaxi | predictive | `stop` + repositioning | EV | F_ref |
| S4 optimized robotaxi | predictive | `stop` + repositioning | EV | F_min(S3) |

Each step isolates one effect. **S0→S1:** electrification. **S1→S2:** autonomous idle behaviour (no cruising). **S2→S3:** predictive dispatch. **S3→S4:** fleet reduction.

## 6. Metric definitions (as implemented)

- **Service rate** = picked-up persons / total persons
- **Wait** = pickup time − depart time, taken from personinfo `waitingTime` for the ride stage. Served persons only. Report mean and P90.
- **Empty-mile ratio** = (empty_pickup + reposition + cruise miles) / total miles
- **Utilization** = occupied vehicle-hours / (fleet × simulated hours)
- **kWh/trip** = Σ battery `totalEnergyConsumed` / served trips
- **CO₂/trip** = kg CO₂ / served trips. Always report it **together with the system total**.
- **Improvement %** = (baseline − optimized) / baseline × 100

## 7. Risk register

| ID | Risk | Early signal | Response, in order |
|---|---|---|---|
| R1 | SUMO runs too slow | T5.6 run takes over 60 min | (1) Call dispatch every 60 s instead of 30 s; batch `findRoute` calls, or use matrix-only ETA. (2) Try `--mesosim`, after confirming that the taxi device and person rides work in meso in this SUMO version. (3) Simulate 3 representative windows (06–10, 11–15, 16–21) instead of 24 h. (4) Lower the sample fraction to 5%. |
| R2 | Network connectivity problems (unreachable pickups) | `dispatch-keep-unreachable` warnings, or persons stuck | Use `--keep-edges.components 1`, re-sample zone edges with a reachability filter (`findRoute` from a central edge), and fix turn restrictions in netedit. |
| R3 | Repositioned taxis cannot be dispatched | T5.7 check fails | **Verified OK in T1.4** on SUMO 1.29: a taxi in the middle of a `changeTarget` is still listed in `getTaxiFleet(0)` and accepts `dispatchTaxi`. Re-check if SUMO is upgraded. |
| R4 | Predictive performs worse than reactive | Perfect-forecast sanity test fails | Check forecast window alignment (off-by-one) and the ETA filter; damp moves to 50% of the deficit. |
| R5 | Fleet size does not scale linearly | Experiment F deviates by more than 15% | Report results as the 10%-demand scenario. Present Experiment F as evidence of economies of scale, not a correction factor. |
| R6 | Docker/TraCI version mismatch or port issues | §3 check fails | Host `traci`/`sumolib` are pinned to 1.29.0, matching the container. **Known issue, already handled:** Docker's port proxy accepts connections before SUMO is listening, so `sumo_server.start_sumo` retries until a `getVersion()` handshake succeeds. A SUMO server waiting for a client ignores SIGTERM; clean up with `sumo_server.stop_all_sumo()`. |
| R7 | eGRID factor ambiguity | — | Use the NYCW subregion's annual output emission rate, cite the year, and apply ±25% sensitivity. |

## 8. Definition of done

- [ ] `run_all.sh` rebuilds data, models, SUMO inputs, experiments, and charts from the raw downloads, with the SUMO container running.
- [ ] `pytest` passes: data, leakage, dispatch invariants, and emissions.
- [ ] SUMO calibration table shows ±10% agreement with TLC travel times.
- [ ] H1–H3 are each explicitly supported or rejected, with effect sizes and CIs.
- [ ] Every reported number is tagged Observed, Estimated, or Simulated.
- [ ] Paper, presentation, and `README.md` (including how to start Docker and run the experiments) are complete.
