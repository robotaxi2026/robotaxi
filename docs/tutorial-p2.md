# Phase 2 Tutorial: Building the Manhattan Taxi Data Pipeline

This tutorial walks through Phase 2 one step at a time. For each step you will see **what to do**, **why it matters**, and **what to check** before moving on. When you finish, you will have a clean, reproducible dataset of Manhattan taxi trips that every later phase builds on: forecasting, simulation, and the paper.

> **Time needed:** about 2–3 hours if you read the code and do the checks. The scripts themselves run in about a minute after the download.

---

## Before you start

You need:
- Phase 1 finished: `.venv` created and `config/experiment_config.yaml` present.
- About 500 MB of free disk space.
- A terminal open at the repository root (`/mnt/c/github/robotaxi`).

Activate the Python environment:

```bash
cd /mnt/c/github/robotaxi
source .venv/bin/activate
```

**Check:** your prompt starts with `(.venv)`, and this prints `ok`:

```bash
python -c "import pandas, geopandas; print('ok')"
```

### The big picture

```
 NYC TLC website                     data/raw/                      data/processed/
┌──────────────┐  Step 1   ┌──────────────────────┐  Steps 3–6  ┌──────────────────────────┐
│ monthly trip │ ────────► │ yellow_tripdata_*.pq │ ──────────► │ trips_clean.parquet      │
│ files + zone │           │ taxi_zone_lookup.csv │             │ taxi_zones.geojson       │
│ maps         │           │ taxi_zones_shp/      │             │ zone_demand_30min.parquet│
└──────────────┘           └──────────────────────┘             │ travel_matrix.parquet    │
                                                                 │ ... + statistics tables  │
                                                                 └──────────────────────────┘
```

Every parameter, such as dates, thresholds, and excluded zones, comes from `config/experiment_config.yaml`. **Never type these numbers into code.** If you want to change one, change it in the config, so every script stays consistent.

---

## Step 1: Download the raw data (T2.1)

### What to do

```bash
python -m src.data.download_data
```

This downloads five things from the NYC TLC public data site:

| File | What it is |
|---|---|
| `yellow_tripdata_2025-01.parquet` (also `-02`, `-03`) | Every yellow-taxi trip in that month |
| `taxi_zone_lookup.csv` | Zone number → zone name and borough |
| `taxi_zones.zip` → `taxi_zones_shp/` | The map polygons of all 263 taxi zones |

### Why

**Parquet** is a compressed, column-based file format. A month of about 3.5 million trips is only about 60 MB and loads in seconds. CSV would be several times larger and much slower.

The script is **idempotent**: running it again skips files that already exist. You can always re-run the pipeline safely.

### What to check

- [ ] Three Parquet files of about 59–70 MB each in `data/raw/taxi_trips/`.
- [ ] `data/raw/zones/taxi_zone_lookup.csv` exists.
- [ ] `data/raw/zones/taxi_zones_shp/` contains a `.shp` file.
- [ ] Running the command a second time prints `skip` for every file.

```bash
ls -lh data/raw/taxi_trips data/raw/zones
```

---

## Step 2: Explore the raw data (T2.2)

**Never clean data you haven't looked at.** Cleaning rules must come from evidence, not guesses, and a judge will ask why you removed records.

### What to do

Open the exploration notebook in VS Code or Jupyter and run every cell, top to bottom:

```bash
jupyter notebook notebooks/01_data_exploration.ipynb
```

### What to look at, and what you should find

**1. Size and columns.** About 3.5M, 3.6M, and 4.1M rows, with 20 columns. The ones we use are listed in the table below.

| Column | Meaning |
|---|---|
| `tpep_pickup_datetime`, `tpep_dropoff_datetime` | When the meter started and stopped |
| `PULocationID`, `DOLocationID` | Pickup and drop-off taxi zone (1–265) |
| `trip_distance` | Miles driven with the passenger |
| `passenger_count` | Number of passengers (entered by the driver) |
| `payment_type` | 1 = card, 2 = cash, 0 = unknown/flex fare, … |
| `cbd_congestion_fee` | New in 2025: the Manhattan congestion charge |

**2. Missing values.** You will see `passenger_count` missing in **15–22% of rows**. This is the most important finding in this phase.
- *Question to think about:* should we delete these rows?
- *Evidence:* all of them have `payment_type = 0`, and their durations, distances, and fares look like normal trips.
- *Decision:* **keep them.** They are real passengers. Deleting them would remove a fifth of the demand we are trying to model.

**3. Bad timestamps.** 86 trips have pickup dates outside their file's month, one from **2007**. These are recording errors.

**4. Daily volume chart.** Look for:
- A weekly rhythm, with weekdays busier than weekends.
- The dashed line on **5 January 2025**, when congestion pricing started. We start our study period there, so the whole period falls under the same pricing rules.

**5. Duration, distance, and speed.** For trips inside Manhattan:
- Median trip: about **11 minutes** and **1.5 miles**.
- 99% of trips are under about 34 minutes and 7.6 miles.
- About **3%** of trips are under 0.1 miles, which are usually cancelled or zero-distance meter records.
- Some distances exceed **200,000 miles**, which are odometer errors.

**6. Zones.** Manhattan has 69 zones in the lookup. We exclude 3 island zones (Governors, Ellis, and Liberty Islands, which have no real taxi service) and **Roosevelt Island** (zone 202: cars can reach it only from Queens, and it has just 0.003% of pickups), giving **65 zones**. About **95%** of trips that start in Manhattan also end there.

### What to check

- [ ] Every cell ran without errors.
- [ ] You can explain in one sentence each why we **keep** missing passenger counts, why we **start on 5 Jan**, and why we **exclude** zones 103–105 and 202.
- [ ] The cleaning thresholds in the config (1–180 min, 0.1–50 mi, ≤ 60 mph) match what the notebook shows.

> 💡 **For your paper:** the "Summary of data-quality issues" table at the end of the notebook can go almost directly into your Methods section.

---

## Step 3: Clean the trips (T2.3)

### What to do

```bash
python -m src.data.clean_data
```

Then open `src/data/clean_data.py` and read the `build_rules` function. Each rule is one line with a name, a description, and a test.

### How it works

Rules are applied **in order**, and the script counts how many rows each rule removes:

| # | Rule | Why |
|---|---|---|
| 1 | Missing timestamp | Can't place the trip in time |
| 2 | Outside study period (5 Jan – 31 Mar 2025) | Misdated rows and pre-congestion-pricing days |
| 3 | Outside study area | Pickup and drop-off must both be in the 65 Manhattan zones |
| 4 | Duration outside 1–180 min | Zero, negative, or meter-left-running records |
| 5 | Distance outside 0.1–50 mi | Zero-distance and odometer errors |
| 6 | Speed above 60 mph | Physically impossible in Manhattan |
| 7 | More than 6 passengers | Data-entry errors (missing and 0 are kept) |

### Why the log matters

Scientists must report how much data they removed and why. The script writes `results/tables/cleaning_log.csv`, which you can cite directly in your paper.

### What to check

- [ ] The output says about **8,712,102 trips kept** (77.8% of raw rows).
- [ ] Open `results/tables/cleaning_log.csv` and confirm that **raw rows − all removed = kept rows**.
- [ ] Most removals come from *outside study area* (16%) and *outside study period* (3%), not from data-quality rules (about 3% in total). That is a sign of good-quality data.
- [ ] Quick sanity check: 8.7M trips ÷ 86 days ≈ **101,000 trips a day** inside Manhattan.

```bash
python -c "import pandas as pd; print(pd.read_csv('results/tables/cleaning_log.csv')[['rule','total','pct_of_raw']])"
```

> 🧪 **Try it:** change `min_distance_mi` in the config to `0.2`, run `python -m src.data.clean_data --force`, and see how the log changes. **Change it back to 0.1 afterwards** and re-run with `--force`.

---

## Step 4: Build the zone map (T2.4)

### What to do

```bash
python -m src.data.zones
```

### Why

The shapefile covers all of NYC, in a projected coordinate system measured in feet. We keep only the 65 study zones, merge zones made of several pieces into one shape each, and convert to ordinary latitude and longitude (EPSG:4326). Later we will use this file to draw maps and to find which SUMO roads lie inside each zone.

### What to check

- [ ] The output says **65 zones**.
- [ ] Plot it and confirm it looks like Manhattan:

```bash
python -c "
import geopandas as gpd, matplotlib.pyplot as plt
g = gpd.read_file('data/processed/taxi_zones.geojson')
g.plot(edgecolor='white', color='#257de0'); plt.title(f'{len(g)} Manhattan zones'); plt.show()"
```

You should see the long, narrow island with no Governors Island at the bottom.

---

## Step 5: Aggregate demand (T2.5)

### What to do

```bash
python -m src.data.demand_aggregation
```

### What it creates

| File | Contents | Used in |
|---|---|---|
| `zone_demand_30min.parquet` | Pickups and drop-offs per zone per 30-minute window | Phase 4 forecasting |
| `zone_hourly_demand.csv` | Pickups and drop-offs per zone per hour | Phase 3 charts |
| `zone_daily_demand.csv` | Pickups and drop-offs per zone per day | Phase 3 charts |
| `trip_statistics.csv` | Per-zone totals, averages, peaks, trip lengths | Baseline report |

### A key idea: the full grid

If a zone has **no** pickups in a window, the table still contains that row, with `pickups = 0`. Without those rows, the forecasting model would never learn that demand can be zero, and lag features ("demand 30 minutes ago") would be wrong.

That is why the grid has exactly **65 zones × 4,128 windows = 268,320 rows**. The 4,128 windows are 86 days × 48 half-hours.

### What to check

- [ ] The output says **268,320 rows**.
- [ ] The top zones make sense. Expect **Midtown Center** and **Upper East Side South** first, then Upper East Side North, Penn Station, Midtown East, and Times Square.
- [ ] Total pickups in the grid equal the number of cleaned trips. The tests in Step 7 check this.

```bash
python -c "import pandas as pd; print(pd.read_csv('data/processed/trip_statistics.csv').head(10)[['zone','zone_name','total_pickups','avg_hourly_pickups']])"
```

> 🤔 **Think about it:** why do the two Upper East Side zones have so many pickups even though they are residential? (Hint: who takes yellow taxis, and from where?)

---

## Step 6: Build the travel-time matrix (T2.6)

### What to do

```bash
python -m src.data.travel_matrix
```

### What it is

A lookup table: *"How long does it take, and how far is it, to drive from zone A to zone B at this time of day?"* There is one row for each origin zone, destination zone, and time bucket:

| Bucket | Hours |
|---|---|
| `night` | 00:00–06:00, every day |
| `weekday_am_peak` | 07:00–10:00 |
| `weekday_pm_peak` | 16:00–20:00 |
| `weekday_offpeak` | Other weekday hours |
| `weekend` | 06:00–24:00 on Sat, Sun, and holidays |

65 × 65 × 5 = **21,125 rows**. Each value is the **median** of real taxi trips. The median is used rather than the mean because a few very slow trips would distort an average.

### Why it matters

1. **SUMO calibration (Phase 5).** SUMO's empty roads are too fast, so we will slow SUMO down until its trip times match this table.
2. **Dispatch (Phase 5).** The dispatcher uses it to estimate quickly which taxi is closest.

### Two important design choices

**1. Only training and validation days are used (up to 7 March).** Our simulations run on test days (8–31 March). If the travel-time table included those days, the simulator would secretly know about test-day traffic. This is called **data leakage**, and it makes results look better than they really are.

**2. Filling gaps.** Some zone pairs have fewer than 10 trips in a bucket, which is too few for a reliable median. These cells are filled in tiers, shown in the `source` column:

| `source` | Method |
|---|---|
| `observed` | Median of 10 or more real trips |
| `pooled` | The pair has enough trips across *all* buckets, so use that median, scaled by how much faster or slower this bucket usually is |
| `geometric` | No usable trips: straight-line distance between zone centres × 1.3 (Manhattan's street grid adds detours), divided by a typical speed for that trip length |

> 📖 **A lesson from building this:** the first version used one average speed for all fill-in trips. It said Upper East Side → Financial District at night takes **38 minutes**, even though the daytime trip takes about 22! The average speed came mostly from short, slow trips, while long trips use fast roads like the FDR Drive. Always sanity-check your outputs against common sense.

### What to check

- [ ] The output says **21,125 rows**.
- [ ] The share of trips in observed cells is about **0.998**: almost every real trip has directly measured travel times.
- [ ] Median speeds are about **8–12 mph**, with night the fastest and rush hours the slowest. That is realistic for Manhattan.
- [ ] Open `results/tables/travel_matrix_fallback_validation.csv`. The geometric estimate's typical error is about **14% for duration** and **9% for distance**. Good enough for the 0.2% of trips that rely on it.
- [ ] Spot-check a trip you know:

```bash
python -c "
import pandas as pd
m = pd.read_parquet('data/processed/travel_matrix.parquet')
print(m[(m.PULocationID==161) & (m.DOLocationID==236)][['bucket','n_trips','duration_min','distance_mi','source']])"
```

Midtown Center → Upper East Side North should be about 2 miles, taking about 8 minutes at night and about 13–16 minutes at rush hour.

---

## Step 7: Run the tests (T2.7)

### What to do

```bash
pytest -q tests/test_config.py tests/test_data.py
```

### What the tests check

`tests/test_data.py` turns every check in this tutorial into an automatic test:
- All trips are inside the study period and inside the 65 zones.
- Every cleaning threshold is respected, and missing passenger counts were kept.
- The cleaning log adds up.
- The zone map has 65 zones and sits in Manhattan's bounding box.
- The demand grid is complete, and its totals match the trip count.
- The travel matrix is complete, plausible, and built without test-period data.

### What to check

- [ ] **17 passed** (4 config tests and 13 data tests).

If a test fails, read its name and message, since it tells you exactly which check broke. Fix the cause; never edit the test just to make it pass.

---

## Step 8: Prove reproducibility (Gate G1)

A result is only scientific if someone else can reproduce it. This final check proves the whole pipeline rebuilds from scratch.

### What to do

```bash
mv data/processed data/processed_backup        # set the current outputs aside
python -m src.data.pipeline                    # rebuild everything from raw data
pytest -q tests/test_config.py tests/test_data.py   # should still pass
```

`src/data/pipeline.py` runs steps 1, 3, 4, 5, and 6 in order. The download step is skipped automatically because the raw files exist.

### What to check

- [ ] The rebuild finishes in about **40 seconds**.
- [ ] `pytest` shows **17 passed**.
- [ ] The rebuilt outputs are **identical** to the backup:

```bash
python -c "
import pandas as pd
for f in ['trips_clean.parquet', 'zone_demand_30min.parquet', 'travel_matrix.parquet']:
    same = pd.read_parquet(f'data/processed/{f}').equals(pd.read_parquet(f'data/processed_backup/{f}'))
    print(f, 'identical' if same else 'DIFFERENT')"
```

Once all three say `identical`, delete the backup:

```bash
rm -rf data/processed_backup
```

🎉 **Gate G1 passed: Phase 2 is complete.**

---

## Phase 2 summary checklist

| ✔ | Item | Expected result |
|---|---|---|
| ☐ | Raw data downloaded | 3 monthly files plus zone files |
| ☐ | Exploration notebook run and understood | Can explain the key decisions |
| ☐ | Trips cleaned | 8,712,102 trips; cleaning log adds up |
| ☐ | Zone map | 65 zones that look like Manhattan |
| ☐ | Demand grid | 268,320 rows; top zones make sense |
| ☐ | Travel matrix | 21,125 rows; 99.8% of trips covered by observed cells |
| ☐ | Tests | 17 passed |
| ☐ | Reproducibility | Rebuild from scratch is identical |

## Write it down (for your paper)

Write these in your research notebook now, while they are fresh:

1. **Data source and period:** NYC TLC yellow taxi trips, 5 Jan – 31 Mar 2025, with the reason for the start date.
2. **The cleaning table:** rows removed by each rule, from `cleaning_log.csv`.
3. **The missing-passenger-count decision** and the evidence behind it.
4. **Why the travel matrix uses only training and validation days** (leakage).
5. **One surprise you found** in the data, and what you learned from it.

All of these numbers are **Observed**: they come directly from the TLC records. Label them that way in your paper.

## Review questions

Test your understanding. A science-fair judge might ask any of these.

1. Why is a chronological train/test split necessary for time-series data, instead of a random split?
2. What would go wrong in Phase 4 if the demand grid left out zone-windows with zero pickups?
3. Why do we use the **median** trip time rather than the **mean**?
4. About 5% of trips starting in Manhattan end outside it, and we excluded them. How might that affect the simulation results, and how does the plan's sensitivity analysis address it?
5. The TLC data has no vehicle IDs. Which questions can we therefore **not** answer directly from the data, and how does the project answer them instead?

## Next: Phase 3

Phase 3 uses these outputs to create the baseline charts and report, and starts building the SUMO road network of Manhattan. See `plan/robotaxi_project_plan.md` (Phase 3).
