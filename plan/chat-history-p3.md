# Chat History: Phase 3 (Baseline Analysis and SUMO Network)

A chronological record of the Phase 3 working session: what was asked, what was done, the problems found, and the decisions made. Tool output is summarized; key numbers are exact.

Earlier sessions (plan, Phase 1, Phase 2) are in `plan/history.md`.

---

## Request 1: "now work on phase 3"

### 1.1 Planning the order

I read the Phase 3 tasks in `plan/robotaxi_project_plan.md` (T3.1–T3.7, gate G2) and started with the **SUMO network**, because it is the riskiest part. The baseline analysis came afterwards.

### 1.2 Roosevelt Island check (before downloading anything)

- **Concern:** Roosevelt Island (zone 202) can only be reached by car from Queens, via the Roosevelt Island Bridge. A Manhattan-only road network would leave it disconnected.
- **Data check** (`trip_statistics.csv`): Roosevelt Island has 295 pickups and 2,919 drop-offs over 86 days, 0.0034% of pickups. Other small zones: Randalls Island 278, Marble Hill 181, Inwood Hill Park 132, Highbridge Park 97 pickups.
- **Decision:** keep all 66 zones and **add a small Queens connector strip** (LIC/Astoria shore, from the Queensboro Bridge landing to the Roosevelt Island Bridge). This is the route real taxis take, and it avoids changing the study area and protocol.

### 1.3 Finding the Manhattan boundary in OpenStreetMap

An Overpass query for `boundary=administrative, name=Manhattan` returned six relations, including towns called Manhattan in Kansas, Montana, and Illinois. The correct one is **relation 8398124** (admin_level 7, border_type borough, Wikidata Q11299), which is Overpass area id 3608398124.

### 1.4 Network builder: `src/simulation/build_network.py`

1. **Download:** drivable roads (motorway to living_street, including link roads but excluding service roads, to avoid parking-lot dead ends) inside the Manhattan area, plus the Queens connector bounding box, plus turn-restriction relations. The OSM file is saved to `sumo_projects/manhattan/osm/`, because the container can only see `sumo_projects/`.
2. **netconvert** in Docker with the plan's options, plus `--roundabouts.guess` and `--output.street-names`.
3. **Trim to the largest strongly connected component** for passenger cars, using Kosaraju's algorithm on sumolib's `getAllowedOutgoing`, then re-run netconvert with `--remove-edges.input-file`. This guarantees every edge can be both reached and left.

**Results:**

| Network | OSM / raw edges | Removed by trimming | Final edges / nodes | Strongly connected |
|---|---|---:|---|---|
| Download | 13.5 MB OSM, 1,027 turn restrictions | — | — | — |
| Midtown (bbox about 14th–59th St) | 2,897 | 236 | 2,661 / 1,560 | 100% |
| Manhattan | 13,161 | 395 | 12,766 / 6,582 | 100% |

### 1.5 Validation: `src/simulation/validate_network.py`

- **Random routes:** Midtown 50/50 and Manhattan 200/200, in both sumolib and duarouter.
- **Problem 1:** the landmark check failed with "no edge within 200 m" for a hand-picked Randalls Island coordinate, which was in a park.
  - **Fix:** use a representative edge per zone (the longest pickup edge) from the zone mapping instead of coordinates.
  - Also added a much stronger **all-pairs zone-to-zone check**: 66 × 65 = **4,290/4,290 routed**.

### 1.6 Zone-to-edge mapping: `src/simulation/zone_edges.py`

- **Rule:** an edge qualifies if its midpoint is inside the zone polygon, it allows cars and pedestrians, it is at least 20 m long, and it is not a motorway or trunk road. A first run gave every zone at least 11 edges.
- **Problem 2:** the landmark output showed **Midtown → Roosevelt Island = 3.4 km**, which is too short. Tracing the route by street name showed it ended **on the Queensboro Bridge**. The bridge passes *over* Roosevelt Island, so its midpoint fell inside zone 202 and it was picked as the island's pickup edge.
- **Fix:**
  - Re-import with `--osm.all-attributes --osm.extra-attributes bridge,tunnel`, which tagged 297 bridge and 90 tunnel edges.
  - Exclude those edges from the pickup list.
  - Result: Midtown → Roosevelt Island = **7.8 km** via the Queensboro Bridge and Queens, which is realistic.

**Final mapping:** 66 zones with 11–348 pickup edges each (median 99).

**Final landmark routes:**

| Route | Distance |
|---|---|
| Battery Park ↔ Inwood | 16.3 / 16.7 km |
| Midtown ↔ Roosevelt Island | 7.8 / 8.0 km |
| Midtown ↔ Randalls Island | 9.3 / 8.7 km |
| Midtown ↔ Marble Hill | 12.8 / 12.9 km |

**Other checks:**
- Both networks load in headless SUMO (exit code 0). The "unused states in tlLogic" warnings are cosmetic and come from merged junctions.
- A map of edges coloured by zone was checked visually (`results/charts/network_zone_edges.png`).
- Installed `rtree` so sumolib's spatial lookups are fast.

**Gate G2: passed.**

### 1.7 Emissions module: `src/metrics/emissions.py` (T3.3)

- **Looked up EPA eGRID:**
  - The summary-data page reported eGRID2023 (rev2, released 12 June 2025) with NYCW CO₂ = 864.469 lb/MWh.
  - **Verified against the official XLSX** (`summary_tables_rev2.xlsx`, Table 1): NYCW total output CO₂ **864.469 lb/MWh**, CO₂e 865.744, grid gross loss 0.042. Table 2 shows NYCW generation is 98.2% gas.
- **Conversion:** 864.469 × 0.45359237 / 1000 = **0.39212 kg CO₂ per kWh generated**.
- **Decisions:**
  - Use CO₂, not CO₂e, to match the EPA gasoline factor (8.887 kg CO₂/gal), which is CO₂-only.
  - The EV chain is battery kWh ÷ charging efficiency (0.90, an assumption) ÷ (1 − 0.042 grid loss) × grid factor.
  - Added `ev_kwh_per_mile_assumed: 0.30`, used only for pre-simulation estimates.
  - A helper first named `ice_co2_kg_from_grams` was renamed `sumo_co2_mg_to_kg`, because SUMO reports CO₂ in mg.
- **Config updated:** `grid_kg_co2_per_kwh`, `grid_gross_loss`, `ev_charging_efficiency`, and `ev_kwh_per_mile_assumed`, with source comments.
- **Tests:** `tests/test_emissions.py`, 10 tests including the plan's case of 25 mi at 25 mpg = 8.887 kg.

### 1.8 Baseline analysis: `src/analysis/baseline.py` (T3.1, T3.2)

**Observed metrics** (`results/tables/observed_baseline.csv`):

| Metric | Value |
|---|---|
| Trips per day | 101,341 |
| Weekday / weekend-and-holiday daily mean | 101,049 / 101,978 |
| Mean trips per hour | 4,223 |
| **Peak hour** | **11,552 trips** (Thu 20 Mar 2025, 21:00). That is 2.7× the average, above the plan's 6–8k estimate |
| Weekday hourly profile | Peaks at 18:00 (about 7,727), lowest at 03:00 (about 200) |
| Weekend hourly profile | Peaks at 18:00 (about 6,995); about 6,500 at midnight |
| Night share (00–06) | 7.8% |
| Duration, median | 10.9 min |
| Distance, median | 1.54 mi |
| Passenger count recorded | 81.7% of trips |
| CBD congestion fee charged | 78.3% of trips |
| Top 10 zones | 39.1% of pickups |

**Emissions lower bound** (`emissions_lower_bound.csv`; passenger miles only, labelled Estimated), in g CO₂ per passenger-mile:

| Vehicle | g CO₂ per passenger-mile |
|---|---:|
| Gasoline (25 mpg) | 355.5 |
| Hybrid (45 mpg) | 197.5 |
| EV (0.30 kWh/mi, NYC grid) | 136.4 |

EVs come out only about 31% below hybrids because the NYC grid is gas-heavy, which makes H3b a real test.

**Six charts**, using the dataviz skill's validated default palette: blue slot 1, orange slot 2, and a single-hue blue ramp for magnitude.
1. Zone × hour heatmap (top 30 zones)
2. Choropleth of daily pickups
3. Hourly profile, weekday vs weekend
4. Average trips by day of week
5. Trip-distance histogram
6. Top 20 origin–destination pairs

**Problems found by looking at the rendered charts:**

| Problem | Fix |
|---|---|
| Title and subtitle overlapped (heatmap, map); the OD title ran off the right edge | A `finish()` helper places the title and subtitle at figure level with reserved space |
| Map labels covered neighbouring zones | Labels moved into open water west of the island, with leader lines; figure resized |
| "1000k" on the histogram axis | Axis now "Trips (thousands)" |
| Titles didn't state the finding | New titles, e.g. "Saturday is the busiest day, Monday the quietest"; the subtitle notes that Mondays include MLK Day and Presidents' Day |
| **Hidden crash:** after the title change, the charts silently stopped updating. The traceback was masked by `\| tail` | Sorting a GeoDataFrame by `geometry` with a key function isn't supported; replaced with an explicit latitude column. **Lesson:** check exit codes when piping |

### 1.9 Baseline report: `reports/baseline_report.md` (T3.7)

Sections:
1. Headline figures
2. Where demand is
3. When it happens
4. Trip characteristics
5. Emissions lower bound with an assumptions table
6. What the data cannot tell us
7. SUMO network summary
8. Implications for later phases

Every number is tagged Observed or Estimated.

**Derived claims checked:**
- The top 3 zones are 15.2% of pickups.
- Hybrid vs gasoline is −44.4%; EV vs hybrid is −30.9%.
- Washington Heights South has 38,241 drop-offs against 13,001 pickups, which supports "drop-offs spread outward".

### 1.10 Tests and housekeeping

- `tests/test_phase3.py`:
  - Baseline: evidence labels, emissions ordering, six charts present.
  - Network: strongly connected, every zone has at least 5 valid edges, no bridge or tunnel edges, and a regression test that Roosevelt Island's edges don't include the Queensboro Bridge.
- **All 34 tests pass.**
- `requirements.txt` refrozen (adds `rtree==1.4.1` and `openpyxl==3.1.5`).
- **Git decision:** `manhattan.net.xml` is about 52 MB (over GitHub's 50 MB warning), so `*.net.xml`, the trim lists, and validation files are ignored. The **13 MB OSM snapshot is committed**, because OSM changes over time and the snapshot makes the network reproducible. The network rebuilds from it in about 30 s.
- `validate_network.py` now also deletes duarouter's leftover `.rou.alt.xml` files.
- Plan (T3.1–T3.7 marked done, G2 passed), README (status, commands), CLAUDE.md (commands and gotchas: strongly-connected rule, bridge/tunnel exclusion, piping exit codes), and `plan/history.md` updated.

---

## Request 2: "save p3 chat history in /plan/chat-history-p3.md, add a tutorial in /docs/tutorial-p3.md, add this instruction in claude.md"

**Done:**
- This file.
- `docs/tutorial-p3.md`: a step-by-step student tutorial for Phase 3.
- **CLAUDE.md:** a new "End-of-phase documentation" rule. After each phase, save the phase's chat history to `plan/chat-history-pN.md` and a step-by-step tutorial to `docs/tutorial-pN.md`.

---

## Request 3: "to keep simple, let's re-scope this project to focus on Manhattan but exclude Roosevelt island"

**Decision:** exclude zone 202 (Roosevelt Island), giving **65 zones**. Reason: it is reachable by car only via Queens, which forced a Queens street strip into the network, and it has 0.003% of pickups. The change was made after Phase 3 and before any forecasting or simulation, so no results influenced it.

**Changes:**
- **Config:** `exclude_zones: [103, 104, 105, 202, 264, 265]`.
- **Protocol:** §3.1 geography updated; change log **v1.1** entry with reason and effect.
- **Plan:** new decision **D13**; T2.3, T2.4, T3.1, T3.5, and T3.6 "Done" notes updated.
- **`build_network.py`:** Queens connector strip removed. The island's streets fall outside the strongly connected component and are dropped automatically.
- **`validate_network.py`:** Roosevelt Island landmark replaced by Battery Park.
- **`zone_edges.py`:** zone-edge map plotting moved into the script (it was an ad-hoc snippet) so the chart is reproducible.
- **`baseline.py`:** heatmap subtitle uses the real zone count instead of a hard-coded 66.
- **Tests:**
  - The zone count is now 65.
  - The Roosevelt Island regression test was replaced by "202 not in mapping" plus a bridge-ramp check.
  - **New finding:** a name check found pickup edges named "Queensboro Bridge Approach/Exit" and "145th Street Bridge". These are land-side ramps that OSM tags `bridge=no`. They are now excluded by name with `is_bridge_ramp` (keeping ordinary streets like "Bridge Street").

**Rebuilt everything** (OSM re-downloaded, `pipeline --force`, `build_network --force`, `zone_edges --force`, baseline, notebook):

| Item | Before (66 zones) | After (65 zones) |
|---|---|---|
| Cleaned trips | 8,715,300 | **8,712,102** (77.80%) |
| Demand grid rows | 272,448 | **268,320** |
| Travel matrix rows | 21,780 | **21,125**; observed cells cover 99.81% of trips; geometric-tier error 13.9% duration / 8.7% distance |
| OSM snapshot / turn restrictions | 13.5 MB / 1,027 | **12.8 MB / 931** |
| Manhattan network | 12,766 edges / 6,582 nodes (395 removed) | **11,575 edges / 6,045 nodes** (339 removed), 100% strongly connected, about 46 MB |
| Zone edges | 11–348 per zone, median 99 | **11–346, median 97** |
| Zone-to-zone routes | 4,290 / 4,290 | **4,160 / 4,160** |
| Trips per day | 101,341 | **101,304** |
| Peak hour | 11,552 | **11,545** |
| Emissions per passenger-mile | — | Unchanged: 355.5 / 197.5 / 136.4 g |

- Midtown network: unchanged (2,661 edges).
- Landmark routes: Battery Park ↔ Inwood 16.3 / 16.7 km; Midtown ↔ Battery Park 5.8 / 6.0 km.
- **35 tests pass.**

**Docs updated:**
- Baseline report.
- `docs/tutorial-p2.md`: zone counts, row counts, and the test commands now target the Phase 2 test files.
- `docs/tutorial-p3.md`: the Queens strip replaced by the out-of-scope explanation; the bridge-bug story is kept as a lesson.
- README, CLAUDE.md (scope note and bridge-ramp gotcha), exploration notebook (re-executed), and `plan/history.md`.

## State at end of Phase 3

- **Phases 1–3 are done, re-scoped to 65 zones.** Next is Phase 4: demand forecasting.
- **Open items:**
  - `split.sim_days` and `simulation.fleet_sizes` are TBD (pilot run, T5.6).
  - The literature review still needs the student's verification and rewrite.
