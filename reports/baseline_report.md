# Baseline Report: Manhattan Yellow-Taxi Demand (Phase 3)

**Data:** NYC TLC yellow-taxi trip records, 5 January – 31 March 2025 (86 days), restricted to trips that start and end in the 65 Manhattan study zones (Roosevelt Island is out of scope).
**Reproduce:** `python -m src.data.pipeline && python -m src.analysis.baseline`

Every number in this report is labelled with its type of evidence (protocol §5):

| Label | Meaning |
|---|---|
| **Observed** | Measured directly from TLC trip records |
| **Estimated** | Calculated from observed data plus stated assumptions |
| **Simulated** | Produced by SUMO runs. *None yet: these come in Phases 5–6.* |

---

## 1. Headline demand figures (Observed)

Source: `results/tables/observed_baseline.csv`

| Metric | Value |
|---|---:|
| Trips (Manhattan-internal) | 8,712,102 |
| Trips per day, mean | 101,304 |
| Trips per day, weekday / weekend-and-holiday mean | 101,010 / 101,945 |
| Trips per hour, mean | 4,221 |
| Trips per hour, maximum (Thu 20 Mar 2025, 21:00) | 11,545 |
| Passenger-carrying vehicle-hours | 1,782,468 |
| Passenger-carrying miles | 17,175,102 |
| Trip duration, mean / median | 12.3 / 10.9 min |
| Trip distance, mean / median | 1.97 / 1.54 mi |
| Trips with passenger count recorded | 81.7% |
| Passengers per trip, mean (where recorded) | 1.29 |
| Trips charged the CBD congestion fee | 78.3% |
| Share of pickups in the top 10 zones | 39.1% |

**What this means for the simulation:** the peak hour (11,545 trips) is almost **3 times** the hourly average and higher than the plan's first estimate of 6,000–8,000. Fleet size will be set by the peaks, not the average, so the pilot run (T5.6) must include an evening peak.

## 2. Where demand is (Observed)

![Zone map](../results/charts/baseline_2_zone_map.png)

- Demand is highly concentrated. **Midtown Center (5,272 pickups a day)**, **Upper East Side South (5,268)**, and **Upper East Side North (4,899)** together generate about 15% of all pickups.
- Northern Manhattan (Washington Heights, Inwood, Harlem) and the islands generate very few yellow-taxi pickups. Yellow taxis serve mainly the core below 96th Street.
- **Implication for repositioning:** idle vehicles will naturally drift toward low-demand areas after drop-offs (northern drop-offs exceed pickups; see `trip_statistics.csv`). This is exactly the imbalance that predictive repositioning is meant to fix.

## 3. When demand happens (Observed)

![Hourly profile](../results/charts/baseline_3_hourly_profile.png)

- **Weekdays** have a morning rise from 06:00, a plateau through midday, and a peak at **18:00 (about 7,700 trips an hour)**. Demand is lowest at 03:00 (about 200 trips an hour).
- **Weekends** also peak at 18:00 (about 7,000), but demand stays high late into the night: about 6,500 trips an hour at midnight, compared with about 1,300 on weekdays.
- Nights (00:00–06:00) account for 7.8% of all trips.

![Day of week](../results/charts/baseline_4_day_of_week.png)

- **Saturday is the busiest day (about 121k trips) and Monday the quietest (about 78k).** The Monday average is pulled down by two holidays in the period, MLK Day and Presidents' Day.
- Weekday and weekend daily totals are similar overall. What differs is *when* the trips happen, which is why time of day and day of week are key forecasting features (Phase 4).

![Zone × hour heatmap](../results/charts/baseline_1_zone_hour_heatmap.png)

- Different zones peak at different times:
  - Office and transit zones (Midtown Center, Midtown East, Penn Station) peak in the late afternoon and evening.
  - Residential zones (Upper East Side) are busy from 07:00 onward.
  - Nightlife zones (East Village, West Village, Greenwich Village South) peak after **22:00 and around midnight**.
- This zone-specific timing is what a zone-level forecaster can learn and a single citywide average cannot.

## 4. Trip characteristics (Observed)

![Trip distance](../results/charts/baseline_5_trip_distance.png)

- Trips are short: median **1.54 miles**, and only 0.2% exceed 10 miles.

![Top origin–destination pairs](../results/charts/baseline_6_top_od_pairs.png)

- The busiest flows are **short hops within and between the two Upper East Side zones** (up to about 800 trips a day), followed by Midtown ↔ Upper East Side.
- **Implication:** many trips end close to where the next demand appears. A good dispatcher can chain these trips with little empty driving. Long empty trips are needed mainly to rebalance toward the core.

## 5. Emissions lower bound (Estimated)

Source: `results/tables/emissions_lower_bound.csv`. This counts **passenger-carrying miles only**. Empty miles (driving to pickups, cruising, repositioning) are not in the TLC data and will come from the simulation, so actual fleet emissions are **higher** than these figures.

| Vehicle | Assumption | CO₂ total (t) | CO₂ per day (t) | g CO₂ per passenger-mile | kg CO₂ per trip |
|---|---|---:|---:|---:|---:|
| Gasoline taxi | 25 mpg | 6,105.4 | 71.0 | 355.5 | 0.701 |
| Hybrid taxi | 45 mpg | 3,391.9 | 39.4 | 197.5 | 0.389 |
| Electric taxi | 0.30 kWh/mi, NYC grid | 2,343.3 | 27.2 | 136.4 | 0.269 |

**Assumptions**

| Item | Value | Source |
|---|---|---|
| Gasoline | 8.887 kg CO₂ per gallon | EPA |
| NYC grid | 864.469 lb CO₂/MWh generated = 0.392 kg/kWh | EPA eGRID2023 rev2, subregion NYCW |
| Grid losses | 4.2% | eGRID2023 grid gross loss, NYCW |
| EV charging efficiency | 90% | Assumption |
| EV energy use | 0.30 kWh per mile (battery side) | Assumption; SUMO measures it in Phase 5 |

**Key observations**
- Replacing gasoline taxis with hybrids already cuts passenger-mile CO₂ by **44%**.
- Electric taxis cut it a further **31% compared with hybrids**, not more, because NYC's grid is 98% natural gas (eGRID2023).
- So H3b (EV beats hybrid per trip *including* empty miles) is a real test. If predictive repositioning adds many empty miles, the EV advantage over hybrids could shrink. This also motivates the grid-factor sensitivity analysis (Experiment E).

## 6. What the data cannot tell us

TLC records describe **passenger trips only**: there are no vehicle IDs and no GPS traces between trips. Therefore the following are **not observed** and will be **Simulated** in Phases 5–6:
- empty miles (driving to pickups, cruising, repositioning);
- idle time and fleet utilization;
- how many vehicles were actually needed to serve this demand.

Passenger waiting time is also unobserved. The pickup time is used as the request time (protocol assumption 1).

## 7. SUMO road network (model infrastructure)

Built by `python -m src.simulation.build_network` and checked by `python -m src.simulation.validate_network` and `python -m src.simulation.zone_edges`.

| Item | Midtown pilot | Full Manhattan |
|---|---:|---:|
| Source | OSM roads, 14th–59th St | OSM roads in the Manhattan borough boundary |
| Edges / nodes | 2,661 / 1,560 | 11,575 / 6,045 |
| Edges removed (one-way traps, cut-off stubs, Roosevelt Island) | 236 | 339 |
| Strongly connected | 100% | 100% |
| Random routes, sumolib and duarouter | 50/50, 50/50 | 200/200, 200/200 |
| Zone-to-zone routes | — | 4,160 / 4,160 |

**Modelling decisions**
- **Roosevelt Island is out of scope.** Zone 202 is reachable by car only from Queens and has 0.003% of pickups, so it was excluded to keep the study simple (protocol change log). Its streets are dropped automatically by the strongly-connected trimming.
- **Turn restrictions:** 931 OSM turn-restriction relations were imported.
- **Pickup and drop-off edges:** every zone has 11–346 usable edges (median 97). Motorways, trunk roads, bridges, tunnels, and bridge approach/exit ramps are excluded.
  - A bridge deck's midpoint can fall inside a zone it only passes over. During development the Queensboro Bridge was wrongly assigned to Roosevelt Island this way. Regression tests now guard against pickups on bridges or bridge ramps.
- **Landmark routes:** Battery Park ↔ Inwood is 16.3 / 16.7 km. Midtown ↔ Randalls Island is 9.3 / 8.7 km, and Midtown ↔ Marble Hill 12.8 / 12.9 km.

![Zone edges](../results/charts/network_zone_edges.png)

## 8. Implications for later phases

| Finding | Consequence |
|---|---|
| Peak hour is about 3× the average, and different zones peak at different times | Fleet size is set by the peaks. Zone-level forecasting has real signal to learn. |
| Strong weekday/weekend and night differences | Include hour, day of week, and holiday features (Phase 4). Choose sim days to cover both (protocol §3.3). |
| Demand concentrated in the core; drop-offs spread outward | Reactive fleets will drift out of the core, so repositioning should help (H2). |
| NYC grid is gas-heavy (0.392 kg/kWh) | The EV vs hybrid advantage is modest (about 31% per passenger-mile) and sensitive to empty miles (H3b). |
| Network fully connected, every zone mapped | Gate G2 passed. Ready for demand generation and calibration (Phase 5). |
