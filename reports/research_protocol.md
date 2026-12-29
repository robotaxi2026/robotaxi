# Research Protocol

**Project:** Predictive Demand Forecasting and Fleet Optimization for Sustainable Robotaxi Transportation: A Data-Driven Simulation Study of Manhattan

**Status:** v1.0, written in Phase 1 before any data analysis. Any later change to hypotheses, thresholds, or scenarios must be logged in §9 with a reason, so the analysis cannot be quietly tuned to the results.

---

## 1. Research question

Can machine-learning demand forecasting combined with predictive vehicle repositioning reduce the number of vehicles needed to serve Manhattan yellow-taxi demand, while keeping service quality the same, and how much energy and operational CO₂ would that save?

## 2. Hypotheses

Each hypothesis is stated so that the data can reject it.

| ID | Hypothesis | Test | Rejected if |
|---|---|---|---|
| **H1** | An XGBoost model forecasts 30-minute zone-level pickup demand more accurately than a historical-average baseline. | Test-set MAE, XGBoost vs historical average (zone × hour-of-week mean) | XGBoost MAE is not at least **10% lower** than the baseline MAE |
| **H2** | With the same fleet size, predictive repositioning gives better service than reactive dispatch. | S3 vs S2 at F_ref, paired by simulation day | Mean wait time is not lower **and** service rate is not higher (Wilcoxon signed-rank, α = 0.05, across sim days) |
| **H3a** | Predictive dispatch needs a smaller fleet to meet the service targets. | F_min(S3) vs F_min(S2) | F_min(S3) ≥ F_min(S2) |
| **H3b** | An electric robotaxi fleet emits less operational CO₂ per served trip than the conventional and hybrid taxi baselines, even counting repositioning miles. | kg CO₂ per trip: S4 vs S0 (gasoline) and S0-hybrid | S4 CO₂ per trip ≥ either baseline under the central assumptions |

A rejected hypothesis is still a valid result and will be reported as such.

## 3. Study design

### 3.1 Data
- **Source:** NYC TLC yellow taxi trip records, January–March 2025.
- **Study period:** 5 Jan 2025 to 31 Mar 2025. This starts on the first day of congestion pricing, so the whole period falls under one pricing regime.
- **Geography:** 65 Manhattan taxi zones, excluding zones 103, 104, and 105 (Governors, Ellis, and Liberty Islands), zone 202 (Roosevelt Island), and zones 264 and 265 (Unknown).
- **Trips included:** pickup and drop-off both in Manhattan (`internal_only`). As a sensitivity check, trips with a Manhattan pickup will also be included, with out-of-Manhattan drop-offs clipped to the nearest boundary zone.

### 3.2 Chronological data split

| Split | Dates | Used for |
|---|---|---|
| Train | 5 Jan – 28 Feb 2025 | Fitting forecasting models |
| Validation | 1 – 7 Mar 2025 | Hyperparameter selection |
| Test | 8 – 31 Mar 2025 | Forecast evaluation (H1) and **all SUMO simulations** |

All simulations run only on test days, using forecasts from a model that never saw those days.

### 3.3 Simulation
- **Engine:** SUMO (Docker container) with the taxi device. A Python controller connects over TraCI and makes the dispatch and repositioning decisions.
- **Demand:** a fixed, seeded 10% random sample of each simulated day's trips. Each trip becomes a SUMO person requesting a taxi at the historical pickup time. Pickup and drop-off streets are sampled within the zone, weighted by street length.
- **Simulated days:** 8 days from the test period (6 weekdays and 2 weekend days), chosen before any simulation is run: one random Monday–Friday each, one extra random weekday, one Saturday, and one Sunday (seed 42). The days are **8, 10, 19, 20, 21, 23, 25, and 27 March 2025**. Every scenario runs on the same days, so comparisons are paired.
- **Travel times:** edge speeds are calibrated per time-of-day bucket so that SUMO trip times match the median TLC trip times (target: within ±10%).

### 3.4 Scenarios

| Scenario | Dispatch | Idle behaviour | Vehicle / energy | Fleet |
|---|---|---|---|---|
| S0 Conventional taxi | Reactive | Cruises (`randomCircling`) | Gasoline ICE (SUMO HBEFA4); hybrid computed afterwards | F_ref |
| S1 Electric taxi | Reactive | Cruises | Battery EV | F_ref |
| S2 Electric robotaxi | Reactive | Parks (`stop`) | Battery EV | F_ref = F_min(S2) |
| S3 Predictive robotaxi | Predictive repositioning | Parks, plus repositioning | Battery EV | F_ref |
| S4 Optimized robotaxi | Predictive repositioning | Parks, plus repositioning | Battery EV | F_min(S3) |

What each comparison isolates:

| Comparison | Effect isolated |
|---|---|
| S0 → S1 | Electrification |
| S1 → S2 | Autonomous idle behaviour (no cruising) |
| S2 → S3 | Predictive dispatch |
| S3 → S4 | Fleet reduction |

**Dispatch rules**
- **Reactive:** every 30 s, assign each waiting request (oldest first) to the idle taxi with the shortest estimated travel time to the pickup.
- **Predictive:** reactive assignment, plus every 30 minutes idle taxis are moved toward zones where forecast demand exceeds the local supply of taxis.

## 4. Service targets

A fleet size is **feasible** only if it meets all three targets, averaged over the simulated days:

| Metric | Target |
|---|---|
| Service rate (requests picked up / all requests) | ≥ 95% |
| Mean passenger waiting time | ≤ 5 min |
| 90th-percentile waiting time | ≤ 10 min |

A request that is not picked up within **10 minutes** is cancelled and counted as unserved.

**F_min** is the smallest feasible fleet size, located to ±10 vehicles at 10% demand scale.

These targets are design choices for the experiment, not measured NYC performance. They will be tested in a sensitivity analysis.

## 5. Metrics

| Metric | Definition |
|---|---|
| Service rate | Picked-up requests ÷ all requests |
| Waiting time (mean, P90) | Pickup time − request time, for served requests |
| Empty-mile ratio | (pickup-approach + repositioning + cruising miles) ÷ total miles |
| Utilization | Occupied vehicle-hours ÷ (fleet size × simulated hours) |
| Energy per trip | kWh (EV) or fuel energy (ICE) ÷ served trips |
| CO₂ per trip and total | kg CO₂ ÷ served trips; always reported together with the system total |
| Improvement % | (baseline − optimized) ÷ baseline × 100 |

**Evidence labels:** every reported number is tagged with one of three labels.
- **Observed:** measured directly from TLC records.
- **Estimated:** calculated from observed data plus stated assumptions.
- **Simulated:** produced by SUMO runs.

## 6. Key assumptions

1. The historical pickup time is used as the request time. The real request came slightly earlier, so actual waits are unknown.
2. Each vehicle carries one party at a time (no pooling).
3. The simulated fleet serves only the 10% demand sample. Results are reported for this 10%-demand scenario. A 25%-demand run checks how results scale.
4. Congestion is represented by calibrated speeds, not by simulating background traffic.
5. Energy and emissions are **operational only**: tank-to-wheel for ICE, grid-to-wheel for EV. Vehicle manufacturing and battery production are excluded.
6. EV grid CO₂ uses the EPA eGRID factor for the NYC (NYCW) subregion, with ±25% sensitivity.
7. Gasoline ICE energy comes from SUMO's HBEFA4 model. The hybrid baseline is S0's simulated mileage at 45 mpg (sensitivity: 40 and 50 mpg) and 8.887 kg CO₂ per gallon (EPA).
8. Charging is not simulated in the base case. Battery state of charge is tracked, and the number of vehicles that would fall below 15% is reported.

## 7. Statistical analysis plan

- **Unit of replication:** one simulated day, n = 8. Scenarios are paired by day.
- **Reporting:** the mean, standard deviation, and 95% confidence interval across days for each metric and scenario.
- **Paired comparisons:** Wilcoxon signed-rank test. With 8 days it is the safer choice, because normality cannot be checked reliably. A paired t-test is reported as a supplement where the day-to-day differences look roughly normal.
- **Effect size:** report the absolute and percentage differences. Statistical significance alone is never reported as the finding.
- **Forecasting:** compare MAE and RMSE overall and by segment: AM peak, midday, PM peak, night, weekday, weekend, high-demand and low-demand zones.

## 8. Secondary experiments

| Experiment | Question |
|---|---|
| A: forecast error | How robust is predictive dispatch when forecasts are scaled by 0.8, 0.9, 1.1, 1.2, or replaced by perfect forecasts? |
| B: time of day | Is predictive repositioning more useful in peak periods? |
| C: reposition interval | How do repositioning intervals of 15, 30, and 60 minutes trade off responsiveness against extra empty miles? |
| E: energy sensitivity | How sensitive are the results to the grid emission factor, hybrid mpg, and choice of EV energy model? |
| F: scale | Does fleet size scale linearly from 10% to 25% demand? |

## 9. Protocol change log

| Date | Change | Reason |
|---|---|---|
| — | v1.0 | Initial protocol |
| 2026-12-29 | v1.2: dispatch rules made precise (no change of intent). Reactive: a taxi is assigned only if its estimated arrival is within the request's remaining 10-minute limit. Predictive: supply shared in proportion to forecast demand; moves are greedy, shortest first, never longer than the 30-minute window. Robotaxis (S2–S4) park when idle via the controller. | Implementation details settled in Phase 5, before any 8-day experiment. The pilot-day results (Phase 5) were seen; the hypotheses, targets, and scenarios are unchanged. |
| 2026-12-28 | v1.1: zone 202 (Roosevelt Island) excluded from the study area; 66 → 65 zones | Re-scoped to keep the project simple. Roosevelt Island is reachable by car only via Queens, which would require modelling Queens streets, and it has 0.003% of pickups (295 of 8.7M). Made after Phase 3, before any forecasting or simulation, so no results were seen. Effect: 3,198 fewer trips (8,715,300 → 8,712,102). |
