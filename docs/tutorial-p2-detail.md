> 📘 This is the **detailed companion** to [`tutorial-p2.md`](tutorial-p2.md): the same steps, commands, and checks, with much more explanation for readers who are new to programming, statistics, or data science.

# Phase 2 Tutorial (Detailed Edition): Building the Manhattan Taxi Data Pipeline

This tutorial walks through Phase 2 one step at a time. For each step you will see:

- **What to do:** the exact command to type.
- **What happens inside:** a plain-language walk-through of the code that runs, with pointers like `src/data/clean_data.py:build_rules` so you can open the file and follow along.
- **Why it matters:** how the step connects to the research question.
- **What can go wrong:** the usual problems and how to recognise them.
- **What to check:** a checklist with the expected numbers from the real run.

When you finish, you will have a clean, reproducible dataset of Manhattan taxi trips that every later phase builds on: forecasting (Phase 4), simulation (Phase 5), and the paper.

> **Time needed:** about 3–5 hours if you read everything, open the code, and do the "Try it yourself" exercises. The scripts themselves run in about a minute once the data is downloaded.

### How this connects to the research question

The project asks: *can ML demand forecasting plus predictive repositioning let a robotaxi fleet serve Manhattan taxi demand with fewer vehicles and less CO₂?*

To answer that, later phases need three things that Phase 2 builds:

| Later phase needs… | Phase 2 provides… |
|---|---|
| Real trips to replay in the simulator | `trips_clean.parquet`, the cleaned list of every Manhattan taxi trip |
| A history of demand to train the forecasting model | `zone_demand_30min.parquet`, pickups per zone per half-hour |
| A realistic idea of how long driving takes | `travel_matrix.parquet`, typical zone-to-zone travel times |
| Maps for charts and for matching zones to roads | `taxi_zones.geojson`, the zone shapes |

If Phase 2 is wrong, **everything after it is wrong too**, no matter how clever the ML or the simulation is. Data scientists call this "garbage in, garbage out". That is why this phase has so many checks.

---

## Glossary

Come back to this table whenever you meet an unfamiliar word. Terms are also explained the first time they appear in the text.

| Term | Plain-language meaning |
|---|---|
| **Terminal** (shell, command line) | A text window where you type commands instead of clicking. Every `bash` code block in this tutorial is typed there. |
| **Repository** (repo) | The project folder, tracked by the version-control tool git. Here it is `/mnt/c/github/robotaxi`. |
| **Virtual environment** (`.venv`) | A private folder of Python and its add-on packages, just for this project, so it cannot clash with other projects. |
| **Package / library** | Ready-made code you can use. `pandas` handles tables, `geopandas` handles maps, `numpy` does fast maths. |
| **Module** | One Python file. `python -m src.data.clean_data` means "run the file `src/data/clean_data.py`". |
| **Config file** | `config/experiment_config.yaml`: one file holding every setting (dates, thresholds, zones). Scripts read their settings from it. |
| **YAML** | A simple text format for settings: `name: value`, with indentation for groups. |
| **Raw data** | Data exactly as downloaded, never edited. Lives in `data/raw/`. |
| **Processed data** | Data the pipeline produced from the raw data. Lives in `data/processed/`. Can always be rebuilt. |
| **Pipeline** | A fixed sequence of scripts where each one's output is the next one's input. |
| **Parquet** | A compressed file format for tables that stores data column by column. Much smaller and faster than CSV. |
| **CSV** | "Comma-separated values": a plain-text table, one row per line. Opens in Excel. |
| **DataFrame** | pandas' name for a table in memory: rows and named columns, like a spreadsheet. |
| **Row / record** | One line of a table. Here, usually one taxi trip. |
| **Column / field** | One named property shared by all rows, e.g. `trip_distance`. |
| **Schema** | The list of columns and their data types. |
| **Timestamp** | A date plus a time of day, e.g. `2025-03-19 08:15:00`. |
| **Time zone** | Which clock a timestamp follows. TLC timestamps are New York local time and carry no time-zone label ("naive"). |
| **Missing value** (NaN, null) | An empty cell. pandas shows it as `NaN` ("not a number") or `None`. |
| **Outlier** | A value far away from the others, often caused by a recording error (e.g. a 200,000-mile taxi ride). |
| **Mean** | The ordinary average: add everything up and divide by how many there are. |
| **Median** | The middle value when you sort all values. Half are below it, half above. Barely affected by outliers. |
| **Percentile** | The value below which a given percentage of the data falls. The 99th percentile of trip length is longer than 99% of trips. P25 and P75 are the 25th and 75th percentiles. The median is P50. |
| **Aggregation** | Combining many rows into a summary, e.g. counting trips per zone per half-hour. |
| **Grid** | A table that has one row for **every** combination of two things (here every zone × every half-hour), even when nothing happened. |
| **Idempotent** | Running it twice has the same effect as running it once. Our scripts skip work whose output already exists. |
| **Reproducible** | Someone else can run the same steps and get exactly the same result. |
| **Seed** | A fixed starting number for a random-number generator, so "random" choices come out the same every run. (Phase 2 makes no random choices, but later phases use `seed: 42` from the config.) |
| **Data leakage** | Letting information from the test period sneak into building or tuning the model or simulator, which makes results look better than they really are. |
| **Train / validation / test split** | Dividing the dates into three parts: one to learn from, one to tune with, and one kept untouched for the final, honest evaluation. |
| **Taxi zone** | One of 263 areas into which the TLC divides NYC. Each trip records its pickup and drop-off zone number. |
| **Shapefile** | A common map file format (actually a small group of files: `.shp`, `.shx`, `.dbf`, `.prj`, …) holding shapes such as zone boundaries. |
| **GeoJSON** | A single text file holding map shapes in latitude/longitude. Easy to read in Python and on the web. |
| **Coordinate reference system** (CRS) | The rule that turns numbers into places on Earth. EPSG:4326 is ordinary latitude/longitude. EPSG:2263 is a New York map grid measured in feet. |
| **Polygon** | A closed shape on a map, like a zone boundary. |
| **Centroid** | The geometric centre point of a shape. |
| **Unit test** (test) | A small automatic program that checks one fact, e.g. "the grid has 268,320 rows". `pytest` runs them all. |
| **Evidence label** | Every number in the paper is tagged **Observed** (straight from TLC records), **Estimated** (calculated from observed data plus assumptions), or **Simulated** (from SUMO runs). |

---

## Before you start

You need:
- Phase 1 finished: `.venv` created and `config/experiment_config.yaml` present.
- About 500 MB of free disk space.
- A terminal open at the repository root (`/mnt/c/github/robotaxi`).

> 🧰 **Background: the terminal.** A terminal is a window where you type a command and press Enter. The line where you type is called the *prompt*. `cd /mnt/c/github/robotaxi` means "change directory (folder) to the project folder". All commands in this tutorial assume you are in that folder, because they use *relative paths* like `data/processed/...`, which are looked up starting from the current folder.

Activate the Python environment:

```bash
cd /mnt/c/github/robotaxi
source .venv/bin/activate
```

> 🧰 **Background: virtual environments.** Your computer may have several Python versions and hundreds of packages installed for different purposes. A *virtual environment* is a private copy for this project only, with exactly the package versions it needs (listed in `requirements.txt`). `source .venv/bin/activate` switches your terminal to use it. You must do this in every new terminal window. If you forget, you will see errors such as `ModuleNotFoundError: No module named 'pandas'`. (Alternatively, type `.venv/bin/python` instead of `python`; that always uses the project's Python.)

**Check:** your prompt starts with `(.venv)`, and this prints `ok`:

```bash
python -c "import pandas, geopandas; print('ok')"
```

`python -c "..."` runs the short piece of Python between the quotes. `import pandas, geopandas` loads the two main libraries; if either is missing, you get an error instead of `ok`.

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

Read it left to right: the internet → raw files on your disk (never edited) → processed files (always rebuildable from the raw files).

Here is the order of the scripts and what each one reads:

```
download_data.py ──► clean_data.py ──► trips_clean.parquet ──┬──► demand_aggregation.py ──► zone_demand_30min.parquet, ...
                         │                                    │
                         └─► (zone list) ──► zones.py ──► taxi_zones.geojson ──┐
                                                              │                │
                                                              └──► travel_matrix.py ◄─┘ ──► travel_matrix.parquet
```

`travel_matrix.py` needs both the cleaned trips *and* the zone map (for zone centre points), so it runs last.

### Rule number one: settings live in the config

Every parameter, such as dates, thresholds, and excluded zones, comes from `config/experiment_config.yaml`. **Never type these numbers into code.** If you want to change one, change it in the config, so every script stays consistent.

Open the config now and find the parts Phase 2 uses:

```yaml
data:
  years_months: ["2025-01", "2025-02", "2025-03"]
  start_date: "2025-01-05"            # first day of NYC congestion pricing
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

forecast:
  window_min: 30
  holidays: ["2025-01-20", "2025-02-17"]   # MLK Day, Presidents' Day
```

(Only the Phase 2 lines are shown; the real file has more.)

> 💡 **Why one config file?** Imagine the cleaning script used "0.1 miles" but the test script checked "0.2 miles". The test would fail for a reason that has nothing to do with the data. Or worse, two scripts disagree silently and nobody notices. With one config file, every script reads the same number, and the config doubles as a record of your choices for the Methods section. The Python helper `src/config.py:load_config` reads the YAML file into a Python dictionary, and `src/config.py` also defines the standard folders (`RAW_TRIPS`, `RAW_ZONES`, `PROCESSED`, `TABLES`).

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

The TLC (NYC Taxi and Limousine Commission) is the city agency that licenses taxis. Every yellow-taxi meter records each trip, and the TLC publishes these records for free, one file per month.

### What happens inside

Open `src/data/download_data.py`. The `main` function does this:

1. **Reads the config** (`load_config()["data"]`) to get the list of months and the download web addresses (URLs). The trip URL is a template, `.../yellow_tripdata_{ym}.parquet`, and `{ym}` is replaced by `2025-01`, `2025-02`, `2025-03` in turn.
2. **Calls `download(url, dest)` for each file.** Inside `download`:
   - If the destination file already exists and is not empty, it prints `skip` and returns. This is what makes the script **idempotent**.
   - Otherwise it downloads to a temporary file ending in `.part`, and only when the download is complete renames it to the real name (`tmp.replace(dest)`). This means a download interrupted halfway never leaves a broken file with the real name, which the next run would wrongly skip.
3. **Unzips the zone shapes** with `extract_zone_shapes`. It refuses any file inside the zip whose path is absolute or contains `..` (a safety rule: a malicious zip could otherwise write files outside the target folder), and it puts all files flat into `taxi_zones_shp/`.

### Why

**Parquet** is a compressed, column-based file format. A month of about 3.5 million trips is only about 60 MB and loads in seconds. CSV would be several times larger and much slower.

> 🧰 **Background: rows versus columns on disk.** A CSV stores a table row by row: trip 1's every field, then trip 2's, and so on. Parquet stores it column by column: all pickup times together, then all distances together. Similar values next to each other compress very well, and when you need only 5 of 20 columns, Parquet reads only those 5. That is exactly what `clean_data.py` does with its `RAW_COLUMNS` list.

The script is **idempotent**: running it again skips files that already exist. You can always re-run the pipeline safely. This matters because pipelines are run many times while you develop them; you don't want to download 200 MB every time.

> 💡 **Raw data is sacred.** We never edit files in `data/raw/`. All cleaning happens in code, producing new files. That way anyone can start from the same public download and check our every step.

### What can go wrong

| Symptom | Likely cause | What to do |
|---|---|---|
| `URLError` or `timed out` | No internet, or the TLC site is slow | Re-run; finished files are skipped |
| A file is 0 bytes | A failed earlier attempt | The script re-downloads empty files automatically |
| Leftover `*.part` file | Download interrupted | Safe to delete; re-run the command |
| `ModuleNotFoundError: src` | You are not in the repo root | `cd /mnt/c/github/robotaxi` first |

### What to check

- [ ] Three Parquet files of about 59–70 MB each in `data/raw/taxi_trips/`.
- [ ] `data/raw/zones/taxi_zone_lookup.csv` exists.
- [ ] `data/raw/zones/taxi_zones_shp/` contains a `.shp` file.
- [ ] Running the command a second time prints `skip` for every file.

```bash
ls -lh data/raw/taxi_trips data/raw/zones
```

(`ls` lists files; `-l` shows details; `-h` shows sizes as "59M" instead of a long number of bytes.)

> 🧪 **Try it yourself:** peek at the zone lookup table.
> ```bash
> python -c "import pandas as pd; z = pd.read_csv('data/raw/zones/taxi_zone_lookup.csv'); print(len(z)); print(z[z.Borough=='Manhattan'].head())"
> ```
> The plan's acceptance check says the lookup has 265 rows. How many of them are in Manhattan?

---

## Step 2: Explore the raw data (T2.2)

**Never clean data you haven't looked at.** Cleaning rules must come from evidence, not guesses, and a judge will ask why you removed records.

> 🧰 **Background: exploratory data analysis.** Before analysing data, scientists *explore* it: count rows, look at each column's range, count missing values, and draw a few charts. The goal is to find surprises (errors, gaps, strange values) and decide what to do about them *before* they silently distort results. This is called exploratory data analysis (EDA).

### What to do

Open the exploration notebook in VS Code or Jupyter and run every cell, top to bottom:

```bash
jupyter notebook notebooks/01_data_exploration.ipynb
```

> 🧰 **Background: notebooks.** A Jupyter notebook is a document made of *cells*. Some cells contain text, some contain code. You run a code cell with Shift+Enter, and its output (a number, a table, a chart) appears right below it. Run cells **in order from the top**, because later cells use variables created by earlier ones. If things get confusing, use "Restart & Run All".

### What to look at, and what you should find

**1. Size and columns.** About 3.5M, 3.6M, and 4.1M rows, with 20 columns. (The cleaning log gives the exact raw counts: 3,475,226 in January, 3,577,543 in February, and 4,145,257 in March.) The ones we use are listed in the table below.

| Column | Meaning |
|---|---|
| `tpep_pickup_datetime`, `tpep_dropoff_datetime` | When the meter started and stopped |
| `PULocationID`, `DOLocationID` | Pickup and drop-off taxi zone (1–265) |
| `trip_distance` | Miles driven with the passenger |
| `passenger_count` | Number of passengers (entered by the driver) |
| `payment_type` | 1 = card, 2 = cash, 0 = unknown/flex fare, … |
| `cbd_congestion_fee` | New in 2025: the Manhattan congestion charge |

"PU" means pickup and "DO" means drop-off. "tpep" is the name of the TLC's taxi meter technology programme. The cleaning script also keeps `VendorID` and `fare_amount` (see `RAW_COLUMNS` in `clean_data.py`), for description only.

> 🧰 **Background: how to read a table of rows.** Each row is one trip. Reading across a row tells you the story of that trip: *picked up at 08:02 in zone 161, dropped off at 08:15 in zone 236, 1.9 miles, card payment*. Reading down a column tells you about one property across all trips, which is where you spot problems, e.g. a distance column whose largest value is 200,000.

> ⚠️ **What the data does NOT contain:** no vehicle ID, no driver ID, no GPS track. We know where each trip started and ended (as a zone, not an exact point) and when, but not which taxi did it or what the taxi did between trips. This limitation shapes the whole project (see review question 5).

**2. Missing values.** You will see `passenger_count` missing in **15–22% of rows**. This is the most important finding in this phase.
- *Question to think about:* should we delete these rows?
- *Evidence:* all of them have `payment_type = 0`, and their durations, distances, and fares look like normal trips.
- *Decision:* **keep them.** They are real passengers. Deleting them would remove a fifth of the demand we are trying to model.

Let's unpack this more carefully, because it is a model of good scientific reasoning:

- **The naive approach** would be "missing data is bad data; delete it". Many tutorials do this by default.
- **The evidence says otherwise.** The same rows are missing `passenger_count` and four other fields together, and they all have `payment_type = 0` (unknown / flex fare). That pattern suggests a *recording* difference (the data came through a different system), not a fake trip. Their times, distances, and fares look like ordinary trips.
- **One honest caveat** (recorded in `plan/history.md`): these rows do contain more zero-distance records than other trips, 7.8% against 1.3%. An early chart title claimed they "look normal", and it was corrected after the chart showed this spike. The 0.1-mile distance rule in Step 3 removes those zero-distance records anyway, so we don't need a special rule.
- **What it means for the research:** our question is about serving *demand*. A passenger is a passenger whether or not the driver typed in a count. Removing 15–22% of trips would make Manhattan look much quieter than it is and make a smaller fleet look sufficient.

In the final cleaned file, 1,591,159 trips (18.3% of 8,712,102) have a missing passenger count, and every one of them has `payment_type = 0`. (Observed; computed from `trips_clean.parquet`.)

**3. Bad timestamps.** 86 trips have pickup dates outside their file's month, one from **2007**. These are recording errors (a meter clock set wrong, for example). They are tiny in number but would put trips on the wrong day, so they must go.

**4. Daily volume chart.** Look for:
- A weekly rhythm, with weekdays busier than weekends.
- The dashed line on **5 January 2025**, when congestion pricing started. We start our study period there, so the whole period falls under the same pricing rules.

> 💡 **Why the start date matters.** Congestion pricing charges vehicles entering the busiest part of Manhattan, so it may change how many people take taxis and how fast traffic moves. If our data mixed days before and after it started, the forecasting model would be learning from two different "worlds". Starting on 5 January keeps the whole study in one regime. The price is losing four days (1–4 January), which is small.

**5. Duration, distance, and speed.** For trips inside Manhattan:
- Median trip: about **11 minutes** and **1.5 miles**.
- 99% of trips are under about 34 minutes and 7.6 miles.
- About **3%** of trips are under 0.1 miles, which are usually cancelled or zero-distance meter records.
- Some distances exceed **200,000 miles**, which are odometer errors.

> 📊 **Background: median vs mean, with outliers.** Here is a tiny *illustrative* example (made-up numbers, not real results). Five trips have distances 1, 1.5, 2, 2.5, and 200,000 miles (the last is an odometer error).
> - **Mean** = (1 + 1.5 + 2 + 2.5 + 200,000) ÷ 5 ≈ 40,001 miles. Useless.
> - **Median** = the middle value after sorting = **2 miles**. Sensible.
>
> One bad record destroyed the mean but did not move the median. In the real cleaned data (after outliers are removed), the median trip is 10.9 minutes and 1.54 miles, while the mean is about 12.3 minutes and 1.97 miles. The mean is higher because a minority of long trips pull it up: taxi trip lengths are *skewed* (lots of short trips, a long tail of longer ones). (Observed; computed from `trips_clean.parquet`.)

> 📊 **Background: percentiles.** "99% of trips are under about 34 minutes" means: sort all trips by duration; the trip 99% of the way down the list takes about 34 minutes. Percentiles let us set cleaning limits based on the data: limits like 180 minutes and 50 miles are far beyond the 99th percentile, so they only remove records that are clearly impossible, not merely unusual. The exploration also found a 99.9th-percentile speed of 31.7 mph for Manhattan-internal trips, which is why a 60 mph limit is generous.

**6. Zones.** Manhattan has 69 zones in the lookup. We exclude 3 island zones (Governors, Ellis, and Liberty Islands, which have no real taxi service) and **Roosevelt Island** (zone 202: cars can reach it only from Queens, and it has just 0.003% of pickups), giving **65 zones**. About **95%** of trips that start in Manhattan also end there.

The config's `exclude_zones` list also contains 264 and 265. These are the TLC's "Unknown" and "N/A" placeholders, not real places. They are not labelled as Manhattan in the lookup, so they do not change the count of 65, but listing them makes the exclusion explicit.

> 📝 **A re-scope you should know about.** The first Phase 2 build kept Roosevelt Island, giving 66 zones, 8,715,300 trips, and a 272,448-row grid (recorded in `plan/history.md`). In Phase 3 the network builder found that the island can only be reached by car through Queens, which would have meant downloading Queens streets. Because the island has a tiny share of pickups, the project was simplified to 65 zones and everything was rebuilt (protocol change log, plan decision D13). **All numbers in this tutorial are for the 65-zone version.** If you see 66 somewhere, it is from the older build.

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

### What happens inside

The script works in this order (`src/data/clean_data.py:main`):

1. **Skip if already done.** If `data/processed/trips_clean.parquet` exists and you did not pass `--force`, it prints `skip` and stops (idempotent again).
2. **Find the study zones** (`manhattan_zones`). It reads the lookup table, keeps rows whose `Borough` is `Manhattan` (from the config), and removes the `exclude_zones`. The result is a *set* of 65 zone numbers.
3. **Work out the study window** (`study_window`). Start = `start_date` (5 Jan 2025). End = the end of the last month in `years_months`, rounded up to the next midnight: 1 April 2025 00:00. The end is **exclusive**, meaning "up to but not including". Writing it as `[2025-01-05, 2025-04-01)` is the maths notation: square bracket = included, round bracket = excluded.
4. **Build the rules** (`build_rules`). Each rule is a triple: `(name, description, keep_function)`. The keep function takes the whole table and returns, for each row, `True` (keep) or `False` (remove). Such a column of True/False values is called a **mask**.
5. **Clean each month separately** (`clean_month`):
   - Read only the needed columns (`RAW_COLUMNS`).
   - Rename the long timestamp columns to `pickup_time` and `dropoff_time`.
   - Compute two new columns: `trip_duration_min` = (drop-off − pickup) in minutes, and `speed_mph` = distance ÷ (duration in hours).
   - Apply each rule in order: compute the mask, count the `False`s (the rows removed), then keep only the `True` rows.
6. **Combine the months**, sort by pickup time, store the zone numbers as small integers (`int16`, to save space), and save to Parquet.
7. **Write the cleaning log** as a table: one row per rule, one column per month, plus `total` and `pct_of_raw`.

> 🔍 **Look closer: the passenger rule.** The keep function is `~(d["passenger_count"] > 6)`. The `~` means "not". Why not simply write `passenger_count <= 6`? Because a comparison with a missing value is always `False`. `NaN <= 6` would be `False`, so missing counts would be **removed**, the opposite of our decision. `NaN > 6` is also `False`, and "not False" is `True`, so missing counts are **kept**. One character of code carries a whole scientific decision. This is why you read the code, not just the comments.

> 🔍 **Look closer: dividing by zero.** A trip with zero duration would give speed = distance ÷ 0. The line `with np.errstate(divide="ignore", invalid="ignore")` tells numpy not to complain; the result is "infinity" or NaN. That is harmless because rule 4 (duration at least 1 minute) removes those rows before rule 6 looks at speed. **Rule order matters.**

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

Some more detail on the less obvious rules:

- **Rule 3 and the `boundary_rule`.** The config says `internal_only`: keep a trip only if **both** pickup and drop-off are in the 65 zones. The alternative, `pickup_in_manhattan`, keeps every trip that starts in Manhattan. We use `internal_only` because the simulator only has Manhattan streets; a taxi can't drive to JFK airport in a Manhattan-only road network. The other option is kept in the code for a sensitivity check (review question 4).
- **Rule 4, negative durations.** A drop-off time *before* the pickup time gives a negative duration. That is impossible, so it must be a recording error.
- **Rule 6, speed.** A 10-mile trip recorded as taking 2 minutes is 300 mph. Each value on its own might pass rules 4 and 5, but together they are impossible. That's why a combined rule is needed.

> 🧰 **Background: why counts depend on order.** Each rule only sees the rows that survived the rules before it. A trip that is *both* outside Manhattan *and* has a zero distance is counted under rule 3 ("outside study area"), because rule 3 removes it before rule 5 runs. So the log tells you "rows removed at this stage", not "rows with this problem". Both are valid; just describe it correctly in your paper.

### The real cleaning log

This is the actual `results/tables/cleaning_log.csv` (Observed):

| Rule | Jan | Feb | Mar | Total | % of raw |
|---|---:|---:|---:|---:|---:|
| Raw rows | 3,475,226 | 3,577,543 | 4,145,257 | 11,198,026 | 100.0 |
| Missing timestamp | 0 | 0 | 0 | 0 | 0.0 |
| Outside study period | 364,095 | 0 | 4 | 364,099 | 3.25 |
| Outside study area (internal_only) | 473,295 | 569,923 | 767,823 | 1,811,041 | 16.17 |
| Duration outside 1–180 min | 22,715 | 27,812 | 47,553 | 98,080 | 0.88 |
| Distance outside 0.1–50 mi | 64,428 | 77,106 | 70,749 | 212,283 | 1.90 |
| Speed > 60 mph | 132 | 160 | 129 | 421 | 0.00 |
| Passenger count > 6 | 0 | 0 | 0 | 0 | 0.0 |
| **Kept** | **2,550,561** | **2,902,542** | **3,258,999** | **8,712,102** | **77.8** |

Things to notice:
- Almost all of January's "outside study period" removals are 1–4 January (the pre-congestion-pricing days). February removed none and March only 4. Why so few, when exploration found 86 out-of-month pickups? Rule 2 checks the **whole study window** (5 Jan – 31 Mar), not each file's own month. A trip in February's file dated, say, 31 January is still inside the window and is kept. Only dates outside the whole window (such as the one from 2007, or after 1 April) are removed.
- "Outside study area" is the biggest rule. Those are not bad records; they are good trips that simply start or end outside our 65 zones (airports, Brooklyn, Queens, …).
- The three data-quality rules (duration, distance, speed) together removed 310,784 rows, about 2.8% of the raw data.

### Why the log matters

Scientists must report how much data they removed and why. The script writes `results/tables/cleaning_log.csv`, which you can cite directly in your paper. A reader who disagrees with a threshold can see exactly how many trips it affected, and can re-run the pipeline with a different value. This openness is part of what makes the work *reproducible*.

### What can go wrong

| Symptom | Likely cause |
|---|---|
| `FileNotFoundError` for `yellow_tripdata_...` | Step 1 has not been run or did not finish |
| Prints `skip` but you changed the config | The output already exists; add `--force` |
| Kept count very different from 8,712,102 | The config was changed (for example after a "Try it" experiment and not changed back) |
| `MemoryError` or the computer freezes | Not enough RAM; close other programs. Each month is processed separately to keep memory use down |

### What to check

- [ ] The output says about **8,712,102 trips kept** (77.8% of raw rows).
- [ ] Open `results/tables/cleaning_log.csv` and confirm that **raw rows − all removed = kept rows**. (11,198,026 − 364,099 − 1,811,041 − 98,080 − 212,283 − 421 = 8,712,102.)
- [ ] Most removals come from *outside study area* (16%) and *outside study period* (3%), not from data-quality rules (about 3% in total). That is a sign of good-quality data.
- [ ] Quick sanity check: 8.7M trips ÷ 86 days ≈ **101,000 trips a day** inside Manhattan.

```bash
python -c "import pandas as pd; print(pd.read_csv('results/tables/cleaning_log.csv')[['rule','total','pct_of_raw']])"
```

Where does "86 days" come from? 5 January to 31 March inclusive: 27 days left in January + 28 in February + 31 in March = 86.

> 🧪 **Try it:** change `min_distance_mi` in the config to `0.2`, run `python -m src.data.clean_data --force`, and see how the log changes. **Change it back to 0.1 afterwards** and re-run with `--force`.
>
> While the threshold is 0.2, ask yourself: did the *distance* row go up? Did the *speed* row change too? (Removing more short trips earlier can change what later rules see.) Afterwards, check the kept count is back to 8,712,102. If it is not, your later outputs will not match this tutorial.
>
> ⚠️ The later scripts (`demand_aggregation`, `travel_matrix`) do **not** rebuild automatically when the cleaned trips change. If you experimented, finish with `python -m src.data.pipeline --force` to rebuild everything consistently.

> 🧪 **Try it yourself:** look at a few cleaned trips.
> ```bash
> python -c "
> import pandas as pd
> t = pd.read_parquet('data/processed/trips_clean.parquet')
> print(t.columns.tolist())
> print(t.head())
> print(t[['trip_duration_min','trip_distance','speed_mph']].describe())"
> ```
> `describe()` prints the count, mean, standard deviation, min, 25%/50%/75% percentiles, and max of each column. Check that the minimum and maximum are inside the cleaning limits.

---

## Step 4: Build the zone map (T2.4)

### What to do

```bash
python -m src.data.zones
```

### What happens inside

`src/data/zones.py:main`:

1. Gets the 65 study zones from the same `manhattan_zones` function as Step 3. Re-using one function guarantees both scripts agree on the zone list.
2. Reads the shapefile with geopandas (`gpd.read_file`). A **GeoDataFrame** is a DataFrame with one extra column, `geometry`, holding each row's shape.
3. Keeps only rows whose `LocationID` is in the study set.
4. **Dissolves** by `LocationID`: some zones are stored as several pieces (several rows). Dissolving merges each zone's pieces into one shape, so there is exactly one row per zone.
5. **Re-projects** to EPSG:4326 (`to_crs(epsg=4326)`), i.e. latitude and longitude.
6. **Checks** that no study zone is missing from the shapefile, and stops with an error if one is. Failing loudly is better than silently producing a map with a hole.
7. Saves `data/processed/taxi_zones.geojson`.

### Why

The shapefile covers all of NYC, in a projected coordinate system measured in feet. We keep only the 65 study zones, merge zones made of several pieces into one shape each, and convert to ordinary latitude and longitude (EPSG:4326). Later we will use this file to draw maps and to find which SUMO roads lie inside each zone.

> 🧰 **Background: coordinate systems.** The Earth is round, but maps are flat. A *coordinate reference system* is the rule for turning a position on Earth into two numbers.
> - **EPSG:4326** is the familiar latitude/longitude in degrees, used by GPS and web maps. Manhattan is around latitude 40.7–40.9 and longitude −74.0 to −73.9.
> - **EPSG:2263** ("New York State Plane, Long Island zone") is a flat grid measured in **feet**, designed for accurate distances in the NYC area. The TLC shapefile uses a projected grid like this.
>
> Rule of thumb: store and share in lat/lon (4326); **measure distances** in a local projected system in feet or metres. You will see this again in Step 6, which converts back to EPSG:2263 to measure the distance between zone centres. (Measuring distances directly in degrees is wrong, because a degree of longitude is shorter than a degree of latitude at New York's latitude.)

"EPSG" codes are just catalogue numbers for coordinate systems, like ISBNs for books.

### What can go wrong

- **`StopIteration`**: no `.shp` file found in `data/raw/zones/taxi_zones_shp/`. Re-run Step 1.
- **`RuntimeError: zones missing from shapefile`**: a zone number in the config doesn't exist in the map. Check `exclude_zones` for typos.
- **Map looks like a blob far from New York**: the re-projection step was skipped or the CRS is wrong. The test in Step 7 checks Manhattan's bounding box to catch exactly this.

### What to check

- [ ] The output says **65 zones**.
- [ ] Plot it and confirm it looks like Manhattan:

```bash
python -c "
import geopandas as gpd, matplotlib.pyplot as plt
g = gpd.read_file('data/processed/taxi_zones.geojson')
g.plot(edgecolor='white', color='#257de0'); plt.title(f'{len(g)} Manhattan zones'); plt.show()"
```

You should see the long, narrow island with no Governors Island at the bottom (and no Roosevelt Island in the East River).

> 🧪 **Try it yourself:** print each zone's name and its centre point.
> ```bash
> python -c "
> import geopandas as gpd
> g = gpd.read_file('data/processed/taxi_zones.geojson')
> print(g.columns.tolist())
> print(g[['LocationID','zone']].head(10))
> print(g.crs)"
> ```
> Find zone 161 (Midtown Center) and 236 (Upper East Side North). You will meet them again.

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

> 🧰 **Background: aggregation.** The cleaned file has one row per *trip* (8.7 million rows). A forecasting model doesn't predict individual trips; it predicts "how many pickups will zone 161 have between 08:00 and 08:30?". Turning individual rows into counts per group is called **aggregation**. In pandas you do it with `groupby(...)`: "group the rows by (time window, zone), then count each group".

### What happens inside

`src/data/demand_aggregation.py:main`:

1. **Make the list of time windows.** `pd.date_range(start, end, freq="30min", inclusive="left")` makes every half-hour from 5 Jan 00:00 up to (not including) 1 Apr 00:00: 4,128 windows. The window length comes from `forecast.window_min` in the config.
2. **Put each trip into its window.** `pickup_time.dt.floor("30min")` rounds a time *down* to the start of its half-hour. *Illustrative:* 08:17 → 08:00; 08:44 → 08:30.
3. **Count and fill the grid** (`full_grid_counts`):
   - Count trips per (window, zone) with `groupby(...).size()`. This only produces rows where at least one trip happened.
   - Build the full list of all (window, zone) combinations (`MultiIndex.from_product`), 4,128 × 65.
   - `reindex(..., fill_value=0)` lines the counts up against that full list, inserting 0 wherever there was no trip.
4. **Do the same for drop-offs**, using drop-off time and drop-off zone. Trips that end after 1 April 00:00 have no window to go into, so they are left out of the drop-off count (only for drop-offs; the pickup is still counted).
5. **Roll up** the 30-minute grid into hourly (`floor("h")`) and daily (`.dt.date`) tables by summing.
6. **Per-zone statistics**: totals, average pickups per hour, average daily pickups on weekdays versus weekends (holidays from the config count as weekends), average hourly pickups in the AM peak, PM peak, and night, and mean and median trip duration and distance. Sorted by total pickups and saved as `trip_statistics.csv`.

### A key idea: the full grid

If a zone has **no** pickups in a window, the table still contains that row, with `pickups = 0`. Without those rows, the forecasting model would never learn that demand can be zero, and lag features ("demand 30 minutes ago") would be wrong.

That is why the grid has exactly **65 zones × 4,128 windows = 268,320 rows**. The 4,128 windows are 86 days × 48 half-hours.

Here is an *illustrative* example (made-up numbers) of why missing zero rows break "lag" features. Suppose one quiet zone had these pickups:

| Window | Pickups (full grid) |
|---|---:|
| 03:00 | 2 |
| 03:30 | **0** |
| 04:00 | **0** |
| 04:30 | 1 |

Without the zero rows, the table would contain only 03:00 (2) and 04:30 (1). A feature that means "the previous row's pickups" would then say "the window before 04:30 had 2 pickups", when really the previous window (04:00) had 0. The model would learn from a false history. With the full grid, "the previous row" always means "30 minutes earlier".

In the real grid, **15.3% of the zone-window rows have zero pickups** (Observed; computed from `zone_demand_30min.parquet`). Leaving them out would delete about one row in seven.

> 🔍 **Look closer: daylight saving time.** TLC timestamps are New York local clock time with no time-zone label. US clocks jumped forward from 02:00 to 03:00 on Sunday 9 March 2025 (needs verification against an official source if you cite it), so the times 02:00–02:59 did not exist that night. Our grid still has the 02:00 and 02:30 windows for that day, and the real data shows **0 pickups in both, across all zones** (while 01:30 has 3,093 and 03:00 has 2,791). That's an "impossible zero", not a quiet hour. It is just 2 of 4,128 windows, but it's a nice example of how a calendar detail can show up in the data. (Observed; computed from `zone_demand_30min.parquet`.)

### What can go wrong

- **Grid row count isn't 268,320**: the zone list or the dates changed. Check the config.
- **Total pickups ≠ cleaned trips**: a trip fell outside the window list. This should be impossible because Step 3 removed those trips; the test in Step 7 catches it.
- **Total drop-offs are a little below total pickups**: that's expected. In the real run, drop-offs total 8,711,634, which is 468 fewer than the 8,712,102 pickups, because those trips were picked up on 31 March and dropped off after midnight.

### What to check

- [ ] The output says **268,320 rows**.
- [ ] The top zones make sense. Expect **Midtown Center** and **Upper East Side South** first, then Upper East Side North, Penn Station, Midtown East, and Times Square.
- [ ] Total pickups in the grid equal the number of cleaned trips. The tests in Step 7 check this.

```bash
python -c "import pandas as pd; print(pd.read_csv('data/processed/trip_statistics.csv').head(10)[['zone','zone_name','total_pickups','avg_hourly_pickups']])"
```

The real top six (Observed):

| Zone | Name | Total pickups | Avg pickups / hour |
|---:|---|---:|---:|
| 161 | Midtown Center | 453,372 | 219.7 |
| 237 | Upper East Side South | 453,052 | 219.5 |
| 236 | Upper East Side North | 421,321 | 204.1 |
| 186 | Penn Station/Madison Sq West | 325,835 | 157.9 |
| 162 | Midtown East | 318,913 | 154.5 |
| 230 | Times Sq/Theatre District | 317,977 | 154.1 |

"Average pickups per hour" is total pickups ÷ the number of hours in the study (4,128 windows × 30 min = 2,064 hours). For example, 453,372 ÷ 2,064 ≈ 219.7.

> 🤔 **Think about it:** why do the two Upper East Side zones have so many pickups even though they are residential? (Hint: who takes yellow taxis, and from where?)

> 🧪 **Try it yourself:** plot one zone's demand for one week.
> ```bash
> python -c "
> import pandas as pd, matplotlib.pyplot as plt
> g = pd.read_parquet('data/processed/zone_demand_30min.parquet')
> z = g[(g.zone == 161) & (g.time_window >= '2025-02-03') & (g.time_window < '2025-02-10')]
> plt.plot(z.time_window, z.pickups); plt.title('Midtown Center, pickups per 30 min'); plt.show()"
> ```
> Can you see the daily cycle? Morning and evening peaks? Is the weekend different? These are the patterns the Phase 4 model will learn.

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

The *origin* is where a trip starts and the *destination* is where it ends. "Matrix" just means a grid of numbers: picture a 65 × 65 table, with rows for origins and columns for destinations, and five copies of it, one per time bucket. The diagonal (zone A → zone A) holds trips that start and end in the same zone.

The ranges are "start included, end excluded": `weekday_am_peak` is 07:00 up to 09:59. On weekdays, the hour 06:00–06:59 falls into `weekday_offpeak`. The helper is `src/data/travel_matrix.py:time_bucket`, and it checks the conditions in order: night first (so a Saturday 03:00 trip is `night`, not `weekend`), then weekend/holiday, then the two peaks, then off-peak for everything else.

### What happens inside

`src/data/travel_matrix.py:main`, step by step:

1. **Use only training and validation days.** It keeps trips with pickup before 8 March 2025 00:00 (`split.val_end` + 1 day). That's 6,217,989 trips.
2. **Label each trip's bucket** with `time_bucket`.
3. **Observed medians.** Group by (origin, destination, bucket) and compute the number of trips, the median duration, the 25th and 75th percentile durations (`duration_p25`, `duration_p75`, showing the spread), and the median distance. Keep only cells with at least `MIN_TRIPS = 10` trips.
4. **Pooled medians.** Group by (origin, destination) only, ignoring the bucket, and keep pairs with at least 10 trips in total.
5. **Bucket ratios.** For each bucket, compute the typical ratio "this bucket's duration ÷ the pair's pooled duration", as the median over all observed cells. *Illustrative:* if AM-peak trips typically take 1.2 times a pair's all-day median, the ratio for `weekday_am_peak` is 1.2.
6. **Speed table.** Median speed per (bucket, distance band). Distance bands are 0–1, 1–2, 2–4, 4–7, and 7+ miles (`DIST_BANDS`).
7. **Build the full 21,125-row grid**, attach the observed and pooled numbers, and fill each cell with the first tier that works (see below).
8. **Validate** the geometric method on cells where the real answer is known, and save the result to `results/tables/travel_matrix_fallback_validation.csv`.
9. Save `data/processed/travel_matrix.parquet` with columns `PULocationID`, `DOLocationID`, `bucket`, `n_trips`, `duration_min`, `duration_p25`, `duration_p75`, `distance_mi`, `source`.

### Why it matters

1. **SUMO calibration (Phase 5).** SUMO's empty roads are too fast, so we will slow SUMO down until its trip times match this table.
2. **Dispatch (Phase 5).** The dispatcher uses it to estimate quickly which taxi is closest.

To put it another way: the simulator is a model of reality, and this table is our best measurement of reality's travel times. If simulated taxis drive faster than real ones, a small fleet would look like enough, and our "fewer vehicles" conclusion would be too optimistic. Calibrating against this matrix keeps the simulation honest.

### Two important design choices

**1. Only training and validation days are used (up to 7 March).** Our simulations run on test days (8–31 March). If the travel-time table included those days, the simulator would secretly know about test-day traffic. This is called **data leakage**, and it makes results look better than they really are.

> 🧰 **Background: why chronological splits matter.** The data is split by date:
>
> ```
> 5 Jan ─────────────── 28 Feb │ 1 Mar ── 7 Mar │ 8 Mar ────── 31 Mar
>          TRAIN               │  VALIDATION    │      TEST
>   (learn patterns)           │ (tune choices) │ (final exam, untouched)
> ```
>
> It's like an exam. If students see the exam questions while studying, a high score proves nothing. The test period plays the role of "the future": in real life, a robotaxi operator would only have past data to plan with. Anything built from March 8–31 data, *including this travel-time table*, would give the simulator a peek at the future. A random split (mixing days) would be just as bad: the model could learn about Tuesday from Monday and Wednesday around it, which a real forecaster can never do.

**2. Filling gaps.** Some zone pairs have fewer than 10 trips in a bucket, which is too few for a reliable median. These cells are filled in tiers, shown in the `source` column:

| `source` | Method |
|---|---|
| `observed` | Median of 10 or more real trips |
| `pooled` | The pair has enough trips across *all* buckets, so use that median, scaled by how much faster or slower this bucket usually is |
| `geometric` | No usable trips: straight-line distance between zone centres × 1.3 (Manhattan's street grid adds detours), divided by a typical speed for that trip length |

In the real matrix (Observed / Estimated):

| `source` | Cells | Evidence label |
|---|---:|---|
| `observed` | 15,838 | Observed (median of real trips) |
| `pooled` | 2,597 | Estimated (real trips + a scaling assumption) |
| `geometric` | 2,690 | Estimated (geometry + speed assumption) |
| **Total** | **21,125** | |

About a quarter of the *cells* are filled, but those cells are rare trips: observed cells contain **99.8%** of all the trips. A filled cell is like a rarely used road on a map; it needs a sensible value, but it hardly affects the results.

**Why 10 trips?** With 2 or 3 trips, one unusual trip (a traffic jam, a detour) could be the median. With 10 or more, the median is much more stable. The value is a judgement call, set as `MIN_TRIPS` in `travel_matrix.py`.

**Why × 1.3?** Taxis can't drive in a straight line between zone centres; they follow streets. On a grid, the road distance is longer than the straight line (called the "detour factor" or "circuity"). 1.3 is the value chosen in the code (`DETOUR_FACTOR`) as typical for Manhattan's grid; the validation below checks it against real trips. (If you cite a source for typical detour factors in your paper, it needs verification.)

**How the geometric tier measures distance** (`geometric_estimate`): convert zone shapes to EPSG:2263 (feet), take each zone's centroid, compute the straight-line distance with Pythagoras (`np.hypot`), divide by 5,280 feet per mile, and multiply by 1.3. For a same-zone trip (A → A) the centre-to-centre distance would be 0, so it uses the median distance of all real same-zone trips instead. The duration is then distance ÷ the median speed for that bucket and distance band.

> 📖 **A lesson from building this:** the first version used one average speed for all fill-in trips. It said Upper East Side → Financial District at night takes **38 minutes**, even though the daytime trip takes about 22! The average speed came mostly from short, slow trips, while long trips use fast roads like the FDR Drive. Always sanity-check your outputs against common sense.

Expanded, this lesson is:

- **What happened:** the first fill-in method used one median speed per time bucket. For Upper East Side North → Financial District North at night, it estimated 38 minutes, while the same trip in the daytime was observed to take about 22 minutes. Night traffic is lighter, so the night trip should be *faster*, not slower.
- **Why it happened:** most taxi trips are short, and short trips are slow (traffic lights every block, stopping and starting). So "the median speed" was really "the speed of a short trip". Long trips use fast roads such as the FDR Drive along the East River, so applying a short-trip speed to a long trip made it far too slow.
- **How it was found:** by spot-checking a specific trip against common sense ("can night really be slower than daytime?"), not by any automatic test.
- **The fix:** the tiered method. First use real data for the pair if any bucket has enough (the *pooled* tier), and only fall back to geometry when there is truly nothing. The geometric tier now uses a **speed that depends on trip length** (the distance bands). The same night cell is now 19.1 minutes.
- **Takeaway:** an average is only meaningful for things similar to what it was computed from. Code can run without errors and still produce nonsense, so always look at a few outputs that you can judge with your own knowledge.

### Validation of the geometric method

How do we know the geometric guesses are any good? The script computes a geometric estimate for **every** observed cell too, where the real median is known, and compares them. The real result (`results/tables/travel_matrix_fallback_validation.csv`):

| Metric | Median error (signed) | Median absolute error | Cells compared |
|---|---:|---:|---:|
| Duration | +4.0% | 13.9% | 15,838 |
| Distance | +5.1% | 8.7% | 15,838 |

- **Signed error** keeps the sign: +4.0% means the geometric method typically *over*estimates duration slightly.
- **Absolute error** ignores the sign: a typical geometric guess is off by about 14% in duration and 9% in distance, in either direction.

These estimates feed into the 2,690 geometric cells, which contain almost no real trips, so the error has very little effect on the results.

### What can go wrong

| Symptom | Likely cause |
|---|---|
| `skip travel_matrix.parquet (exists)` after you rebuilt the cleaned trips | Add `--force`, or run `python -m src.data.pipeline --force` |
| `FileNotFoundError` for `taxi_zones.geojson` | Step 4 hasn't run; it needs the zone centres |
| NaN durations in some cells | A (bucket, distance band) combination had no speed; the completeness test catches this |
| Night slower than rush hour for a pair you know | Exactly the bug described in the lesson above; inspect the `source` column for that cell |

### What to check

- [ ] The output says **21,125 rows**.
- [ ] The share of trips in observed cells is about **0.998**: almost every real trip has directly measured travel times.
- [ ] Median speeds are about **8–12 mph**, with night the fastest and rush hours the slowest. That is realistic for Manhattan. (Computed from the 6,217,989 training-and-validation trips: night 11.8, weekend 9.6, weekday off-peak 8.6, AM peak 8.6, PM peak 8.3 mph.)
- [ ] Open `results/tables/travel_matrix_fallback_validation.csv`. The geometric estimate's typical error is about **14% for duration** and **9% for distance**. Good enough for the 0.2% of trips that rely on it.
- [ ] Spot-check a trip you know:

```bash
python -c "
import pandas as pd
m = pd.read_parquet('data/processed/travel_matrix.parquet')
print(m[(m.PULocationID==161) & (m.DOLocationID==236)][['bucket','n_trips','duration_min','distance_mi','source']])"
```

Midtown Center → Upper East Side North should be about 2 miles, taking about 8 minutes at night and about 13–16 minutes at rush hour.

The real values (Observed):

| Bucket | Trips | Median duration (min) | Median distance (mi) | Source |
|---|---:|---:|---:|---|
| night | 247 | 8.4 | 2.14 | observed |
| weekday_am_peak | 678 | 15.9 | 1.84 | observed |
| weekday_pm_peak | 6,721 | 12.5 | 1.89 | observed |
| weekday_offpeak | 9,456 | 13.2 | 1.90 | observed |
| weekend | 3,111 | 10.0 | 1.90 | observed |

Note that the PM peak median (12.5 min) is a bit below the "13–16" guide and below off-peak. That's a real observation, not an error. The guide is rounded, and the speed pattern across buckets is not identical for every zone pair.

> 🧪 **Try it yourself:** how many cells of each type are there for each bucket?
> ```bash
> python -c "
> import pandas as pd
> m = pd.read_parquet('data/processed/travel_matrix.parquet')
> print(pd.crosstab(m.bucket, m.source))"
> ```
> Which bucket has the most `geometric` cells? Why might that be? (Think about which bucket has the fewest trips.)

---

## Step 7: Run the tests (T2.7)

### What to do

```bash
pytest -q tests/test_config.py tests/test_data.py
```

> 🧰 **Background: automated tests.** A *test* is a small function that checks one fact and fails loudly if it is false, for example `assert len(grid) == len(zones) * n_windows`. `assert` means "this must be true, otherwise stop with an error". `pytest` finds every function whose name starts with `test_` and runs it. `-q` means "quiet": just print dots and a summary. Tests turn the "What to check" lists in this tutorial into checks a computer repeats in seconds, every time anything changes.

### What the tests check

`tests/test_data.py` turns every check in this tutorial into an automatic test:
- All trips are inside the study period and inside the 65 zones.
- Every cleaning threshold is respected, and missing passenger counts were kept.
- The cleaning log adds up.
- The zone map has 65 zones and sits in Manhattan's bounding box.
- The demand grid is complete, and its totals match the trip count.
- The travel matrix is complete, plausible, and built without test-period data.

The 13 data tests, by name:

| Test | What it proves |
|---|---|
| `test_zone_set` | Exactly 65 zones, none of them excluded zones |
| `test_trips_inside_study_period` | Every pickup is in [5 Jan, 1 Apr) |
| `test_trips_inside_study_area` | Every pickup **and** drop-off zone is in the study set |
| `test_cleaning_thresholds` | Duration, distance, speed, and passenger limits all hold |
| `test_missing_passenger_count_kept` | More than 5% of trips have a missing passenger count (proves we didn't delete them) |
| `test_cleaning_log_consistent` | Raw − removed = kept = number of rows in the cleaned file |
| `test_zone_geojson` | 65 zones, lat/lon CRS, inside Manhattan's bounding box |
| `test_demand_grid_complete` | Rows = zones × windows, no duplicates, no negative counts |
| `test_demand_total_matches_trips` | Grid pickups sum to the cleaned trip count |
| `test_daily_and_hourly_rollups_match` | Hourly and daily tables also sum to the trip count |
| `test_travel_matrix_complete` | 21,125 rows, no missing values, all positive |
| `test_travel_matrix_plausible` | Midtown Center → Seaport at AM peak is 15–35 min; night is faster than AM peak for 161 → 236 |
| `test_travel_matrix_excludes_test_period` | The matrix uses no more trips than exist before 8 March (leakage check) |

The 4 config tests (`tests/test_config.py`) check that the config loads, that train end < validation end < end of data, that holidays are inside the study period, and that the service targets make sense.

Notice the line `pytestmark = pytest.mark.skipif(not TRIPS.exists(), ...)` at the top of `test_data.py`: if you haven't run the pipeline yet, the data tests are **skipped**, not failed. A skipped test is not a passed test; make sure the summary says "passed".

### What to check

- [ ] **17 passed** (4 config tests and 13 data tests).

If a test fails, read its name and message, since it tells you exactly which check broke. Fix the cause; never edit the test just to make it pass.

> ⚠️ **Why "never edit the test"?** A test is a promise about the data, written *before* you knew the answer. If you change the promise every time the data breaks it, the test protects nothing. The only good reason to change a test is a deliberate, documented decision (for example, the 66 → 65 zone re-scope, which was recorded in the protocol change log before the test was updated).

---

## Step 8: Prove reproducibility (Gate G1)

A result is only scientific if someone else can reproduce it. This final check proves the whole pipeline rebuilds from scratch.

> 🧰 **Background: gates.** The project plan has go/no-go *gates* (G1–G4) between phases. A gate is a checkpoint: you may only continue to the next phase once its conditions are met. G1's condition: running `python -m src.data.pipeline` from an empty `data/processed` rebuilds all outputs.

### What to do

```bash
mv data/processed data/processed_backup        # set the current outputs aside
python -m src.data.pipeline                    # rebuild everything from raw data
pytest -q tests/test_config.py tests/test_data.py   # should still pass
```

`src/data/pipeline.py` runs steps 1, 3, 4, 5, and 6 in order. The download step is skipped automatically because the raw files exist.

(`mv` means "move", which here acts as "rename". The folder is not deleted, just set aside, so you can compare.)

Looking inside `src/data/pipeline.py`: `STEPS` is a list of (name, function) pairs, and `main` calls each in turn. With `--force`, every step *except the download* is forced to rebuild (`force and step is not download_data.main`), so you never accidentally re-download 200 MB. Step 2 (the notebook) isn't in the pipeline, because exploration informs decisions but doesn't produce data.

> ⚠️ **Note for later phases:** `data/processed/` also contains files made in Phase 4 (`features.parquet`, `forecasts_test.parquet`). If you do this check after Phase 4, those files will be in the backup folder only. Move them back afterwards, or rebuild them with the Phase 4 commands, before deleting the backup.

### Why "identical" matters

Our pipeline contains no randomness (no sampling, no random choices), so the same inputs must give *exactly* the same outputs, every time, on any computer. If two runs differed, something uncontrolled would be affecting the data (for example, the order files are read in, or a hidden dependency on the current date), and nobody could trust that the paper's numbers match the code. Later phases do use randomness, and there the config's `seed: 42` plays the same role: the "random" choices come out the same every run.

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

`.equals(...)` is `True` only if both tables have the same shape, the same columns, the same data types, and the same value in every cell.

Once all three say `identical`, delete the backup:

```bash
rm -rf data/processed_backup
```

(`rm -rf` deletes a folder and everything in it **with no undo**. Double-check you typed `processed_backup`, not `processed`.)

🎉 **Gate G1 passed: Phase 2 is complete.**

---

## Lessons learned in Phase 2 (expanded)

### Lesson 1: Missing is not the same as fake

- **What happened:** 15–22% of raw rows had no `passenger_count`.
- **Why:** these trips came in with `payment_type = 0` (unknown / flex fare), and several fields were not recorded for them. It's a recording difference, not a sign of fake trips.
- **How it was found:** the exploration notebook counted missing values per column, then compared the missing-count trips with the others (durations, distances, fares).
- **The fix:** keep them, and write the passenger rule as `~(passenger_count > 6)` so missing values pass. A test (`test_missing_passenger_count_kept`) makes sure nobody undoes this by accident.
- **Takeaway:** before deleting rows with missing values, find out *why* they're missing and whether the rest of the row is still useful.

### Lesson 2: Check your chart titles against your charts

- **What happened:** a notebook chart title said the missing-count trips "look normal", but the chart itself showed a spike of zero-distance records (7.8% against 1.3%).
- **Why:** the title was written from an expectation, before looking closely at the result.
- **How it was found:** by reviewing the chart visually.
- **The fix:** the title was corrected, and the zero-distance records are handled by the general 0.1-mile rule.
- **Takeaway:** a chart title is a claim. Make it say what the chart actually shows.

### Lesson 3: One average does not fit all (the 38-minute night trip)

See the expanded version in Step 6. **Takeaway:** sanity-check outputs against things you know, and be suspicious when a result breaks common sense (night slower than daytime).

### Lesson 4: Scope decisions ripple through everything

- **What happened:** the original pipeline kept Roosevelt Island (66 zones). In Phase 3, it turned out the island can only be reached by car through Queens.
- **Why it mattered:** the simulator would have needed Queens streets for a zone with about 0.003% of pickups.
- **The fix:** the zone was added to `exclude_zones`, the change was recorded in the protocol change log, and the whole pipeline was re-run. Because every setting lives in the config and every script is rebuildable, this took one config change and a rebuild. Numbers changed slightly (for example, 8,715,300 → 8,712,102 trips).
- **Takeaway:** design pipelines so that changing your mind is cheap: one config, idempotent scripts, automatic tests. And record *why* you changed scope.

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

A few extra notes on labels:
- Trip counts, the cleaning table, the demand grid, and the `observed` travel-matrix cells are **Observed**.
- The `pooled` and `geometric` travel-matrix cells are **Estimated**: they combine observed data with an assumption (a bucket ratio, a detour factor of 1.3, a typical speed). If you report them, label them that way.
- Nothing in Phase 2 is **Simulated**. Things like empty miles or idle time can't be observed in TLC data at all (no vehicle IDs), so they will only ever be Simulated, from Phase 5 onwards.

> ✍️ **Your words, not ours.** This tutorial explains the reasoning, but the Methods section of your paper must be written by you. Use the facts and numbers here; write the sentences yourself.

## Review questions

Test your understanding. A science-fair judge might ask any of these.

1. Why is a chronological train/test split necessary for time-series data, instead of a random split?
2. What would go wrong in Phase 4 if the demand grid left out zone-windows with zero pickups?
3. Why do we use the **median** trip time rather than the **mean**?
4. About 5% of trips starting in Manhattan end outside it, and we excluded them. How might that affect the simulation results, and how does the plan's sensitivity analysis address it?
5. The TLC data has no vehicle IDs. Which questions can we therefore **not** answer directly from the data, and how does the project answer them instead?

### Answer guide (hints, not answers)

Use these to check your thinking. Write your own answers in full sentences.

1. **Chronological split.** Think about what information exists at the moment a real forecast is made. In a random split, could a test day sit between two training days? What would the model "know" about it? Connect this to the exam analogy in Step 6, and to the travel matrix stopping at 7 March.
2. **Zero rows.** Re-read the illustrative example in Step 5. Consider two problems: (a) what "the previous window" means when rows are missing, and (b) what the model would believe about how often demand is zero (in our grid, 15.3% of rows are zeros). Would its predictions for quiet zones and night hours be too high or too low?
3. **Median vs mean.** Use the illustrative 200,000-mile example. Which statistic is "robust" to a few extreme values? Also think about taxi trip durations being skewed (mean about 12.3 min, median 10.9 min in the cleaned data): which one better describes a *typical* trip?
4. **Boundary trips.** Hint: the excluded trips are mostly longer trips (to airports, Brooklyn, Queens). If taxis in reality spend time on those trips, would a Manhattan-only simulation need *more* or *fewer* vehicles than reality? Then look up the `boundary_rule` setting (`internal_only` vs `pickup_in_manhattan`) in the config, and the sensitivity analysis in `plan/robotaxi_project_plan.md` (draft decision D11).
5. **No vehicle IDs.** Without knowing which taxi made which trip, can you tell how far taxis drove *empty* between passengers, how long they sat idle, or how many taxis were working at once? Which phase produces those numbers, and what evidence label do they get? (See the evidence-label notes above and CLAUDE.md's rule that empty miles and idle time are never "observed".)

## Next: Phase 3

Phase 3 uses these outputs to create the baseline charts and report, and starts building the SUMO road network of Manhattan. See `plan/robotaxi_project_plan.md` (Phase 3) and the companion tutorials `docs/tutorial-p3.md`.
