> 📘 This is the **detailed companion** to [`tutorial-p3.md`](tutorial-p3.md): same steps, same commands, same expected numbers, with much more explanation for readers without a background in programming, statistics, GIS, or traffic simulation.

# Phase 3 Tutorial (Detailed): Baseline Analysis and the SUMO Road Network

## How to use this tutorial

- If you are comfortable with Python, Docker, and maps, the short version (`tutorial-p3.md`) is enough. Use this one when a word or step is unclear.
- Each step has the same shape:
  1. **What to do**: the exact commands.
  2. **What happens inside**: a plain-language walk through the code, with the file and function name (`file.py:function`) so you can open it and follow along.
  3. **Why it matters**: how the step connects to the research question.
  4. **What can go wrong**: symptoms and fixes.
  5. **What to check**: a checklist with the real numbers from the project's own run.
- **Background boxes** (🧠) explain a concept from scratch. Skip them if you already know it.
- **Try it yourself** boxes (🧪) are optional mini-exercises. They only use files and columns that really exist in this project.
- Any example marked **"illustrative, not a real result"** is made up to explain an idea. Never copy those numbers into your paper. Every other number here comes from the project's real outputs (`results/tables/`, `plan/chat-history-p3.md`, `reports/baseline_report.md`).

---

## What Phase 3 is about

Phase 3 has two halves:

1. **Baseline analysis:** describe Manhattan taxi demand with real numbers and charts, and set up the emissions calculations.
2. **SUMO road network:** turn OpenStreetMap into a road network that simulated robotaxis can drive on, and link every taxi zone to real streets.

The network is the riskiest part of the whole project, which is why we build it now, long before the simulation.

> **Time needed:** about 3–4 hours with reading and checks (more if you do the exercises). The scripts run in about 2 minutes once the map has been downloaded.

### Where this phase fits in the research question

The project asks: *can ML demand forecasting plus predictive repositioning let a robotaxi fleet serve Manhattan taxi demand with fewer vehicles and less CO₂?* To answer that, you need three things that Phase 3 provides:

| You need… | Because… | Phase 3 delivers |
|---|---|---|
| A clear picture of real demand | You can't judge "serves demand well" without knowing what demand looks like (how much, where, when) | Baseline numbers and six charts |
| A way to turn miles into CO₂ | The hypothesis is about CO₂, and the simulation reports miles and energy | `src/metrics/emissions.py` |
| Streets for simulated taxis to drive on | SUMO can only move cars on a road network | `manhattan.net.xml` and the zone-to-street mapping |

> 🧠 **Background: what is a "baseline"?**
> In an experiment, a **baseline** is the reference point you compare everything else against. In a medicine trial it's the placebo group. Here there are two kinds of baseline:
> - **The demand baseline** (this phase): what taxi demand really looked like in Jan–Mar 2025. It tells you what the simulated fleet has to serve, and it gives you sanity checks (if a simulation shows 20,000 trips in one hour, something is wrong, because the real peak was 11,545).
> - **The emissions baseline** (this phase, as a lower bound): how much CO₂ today's taxis would produce just for the passenger miles. Later, simulated robotaxi fleets are compared against conventional and hybrid taxis (hypothesis **H3b**).
>
> Without a baseline, a result like "the robotaxi fleet emitted 30 tonnes a day" means nothing. Is that good? Bad? You need something to compare it with.

---

## Before you start

- Phase 2 is complete (`python -m src.data.pipeline` has run, and `pytest` passes). Phase 3 reads Phase 2's outputs in `data/processed/`, especially `trips_clean.parquet` and `zone_hourly_demand.csv`.
- The SUMO container is running:

```bash
cd /mnt/c/github/robotaxi
source .venv/bin/activate
docker compose up -d
docker compose ps          # sumo-sim should be "Up"
```

What each line does:

| Command | Plain-language meaning |
|---|---|
| `cd /mnt/c/github/robotaxi` | "Change directory": go into the project folder. All commands assume you start here. |
| `source .venv/bin/activate` | Switch on the project's **virtual environment**, a private copy of Python with exactly the right packages installed. After this, `python` means the project's Python. (Alternatively, type `.venv/bin/python` every time.) |
| `docker compose up -d` | Start the SUMO **container** in the background (`-d` = "detached"). |
| `docker compose ps` | List running containers. You should see `sumo-sim` with status "Up". |

> 🧠 **Background: Docker, images, and containers**
> SUMO (the traffic simulator) is a big program with many dependencies. Instead of installing it on your computer, the project runs it inside **Docker**.
> - An **image** is a packaged, ready-to-run copy of a program and everything it needs (here, `ghcr.io/eclipse-sumo/sumo:latest`, SUMO 1.29).
> - A **container** is a running instance of that image: think of it as a small, sealed computer inside your computer.
> - **Docker Compose** reads `docker-compose.yml` and starts containers with the right settings. The service is named `sumo`, and the container is named `sumo-sim`.
> - A **volume mount** shares a folder between your computer (the "host") and the container. Here, the host folder `sumo_projects/` appears inside the container as `/projects`. That is why SUMO commands use paths like `/projects/manhattan/net/manhattan.net.xml`: that's where the container sees the file. The helper `src/simulation/sumo_server.py:to_container_path` does this translation for the Python scripts.
> - `docker compose exec sumo <command>` runs a command *inside* the container.
>
> **Rule of this project:** SUMO runs only in Docker; Python (data, ML, our scripts) runs on the host in `.venv`. Don't run pandas code inside the container: its Python packages are broken for data work.

### The big picture

```
 data/processed/ ──► src/analysis/baseline.py ──► results/tables + results/charts ──► reports/baseline_report.md
                                                                          ▲
 config (energy) ──► src/metrics/emissions.py ────────────────────────────┘

 OpenStreetMap ──► build_network.py ──► manhattan.net.xml ──► zone_edges.py ──► zone_edges.json
                   (Overpass + netconvert                       (zone → streets)
                    in Docker + trimming)       validate_network.py checks routing
```

How to read this diagram: arrows show data flowing from one thing to the next. The top half (Part A) is about numbers and charts. The bottom half (Part B) is about the map. The two halves are independent: you could do them in either order.

### 🧠 Background: Observed vs Estimated vs Simulated

Every number in this project carries an **evidence label**. This is one of the most important habits in the whole project, because it tells a reader *how much to trust* a number and *where it came from*.

| Label | Meaning | Example from Phase 3 |
|---|---|---|
| **Observed** | Taken directly from the TLC trip records (counting, averaging, medians) | 101,304 trips per day |
| **Estimated** | Calculated from observed data **plus assumptions** you chose | 355.5 g CO₂ per passenger-mile for a 25 mpg gasoline taxi (the 25 mpg is an assumption) |
| **Simulated** | Produced by SUMO runs | None yet. These start in Phase 5. |

A key consequence: the TLC data has **no vehicle IDs and no GPS** between trips. It tells you "a trip started here at this time and ended there", but not which car did it or where the car went afterwards. So empty miles, idle time, and fleet size can **never** be Observed. They can only be Simulated.

---

## Part A: Baseline analysis

### Step 1: Set up the emissions calculations (T3.3)

#### What to do

Open `src/metrics/emissions.py` and the `energy:` section of `config/experiment_config.yaml`. Then run:

```bash
pytest -q tests/test_emissions.py
```

`pytest` is a tool that runs **automated tests**: small Python functions that call your code with known inputs and check that the output is what you expect. `-q` means "quiet" (short output).

#### Key terms

| Term | Meaning |
|---|---|
| **CO₂** | Carbon dioxide, the main greenhouse gas from burning fuel |
| **CO₂e** ("CO₂ equivalent") | CO₂ plus other greenhouse gases (methane, nitrous oxide) converted into "how much CO₂ would warm the planet as much". Always a bit larger than CO₂ alone. |
| **mpg** | Miles per gallon: how far a car goes on one gallon of fuel. Higher = more efficient. |
| **Emission factor** | A conversion number, "how much CO₂ per unit of something". Here: kg CO₂ per gallon of gasoline, and kg CO₂ per kWh of electricity. |
| **kWh** (kilowatt-hour) | A unit of energy. Running a 1,000-watt heater for one hour uses 1 kWh. EV batteries are measured in kWh. |
| **MWh** (megawatt-hour) | 1,000 kWh. Power plant statistics often use MWh. |
| **Grid loss** | Electricity lost as heat in power lines and transformers between the power plant and your plug |
| **Charging efficiency** | The share of electricity from the wall that actually ends up stored in the battery |
| **Tank-to-wheel / plant-to-wheel** | Which part of the energy chain you count. For gasoline cars we count the tailpipe; for EVs we count the power plant. Building the cars and batteries is *not* counted (protocol assumption 5). |

#### How it works

**Gasoline and hybrid taxis** burn fuel:

```
CO₂ (kg) = miles ÷ mpg × 8.887 kg CO₂ per gallon      (EPA factor)
```

**Electric taxis** produce no tailpipe CO₂, but the power plants that make their electricity do. Energy is lost at every stage on the way to the battery:

```
battery kWh ÷ 0.90 (charger loses ~10%) ÷ (1 − 0.042) (power lines lose 4.2%)
            = kWh that power plants must generate
            × 0.392 kg CO₂ per kWh generated (NYC grid)
```

Picture it as a chain going *backwards* from the battery to the power plant:

```
 power plant ──(lose 4.2% in wires)──► wall socket ──(lose 10% in charger)──► battery ──► wheels
     ▲                                                                           │
     └──── to put 1 kWh in the battery, the plant must make 1 ÷ 0.90 ÷ 0.958 ≈ 1.16 kWh
```

Dividing by a number smaller than 1 makes the result *bigger*, which is right: because of losses, the plant has to make more than the battery receives.

#### What happens inside the code

Open `src/metrics/emissions.py`. Each formula is a small function:

| Function | What it does |
|---|---|
| `gallons(miles, mpg)` | `miles / mpg`. Refuses `mpg ≤ 0` with a `ValueError` (you can't divide by zero, and negative mpg is nonsense). |
| `ice_co2_kg(miles, mpg)` | `gallons × kg_co2_per_gallon` (8.887 from the config). "ICE" = internal combustion engine. |
| `ev_generated_kwh(battery_kwh)` | `battery_kwh / charging_efficiency / (1 − grid_gross_loss)`. Refuses impossible values (efficiency 0 or above 1, loss of 100% or more). |
| `ev_co2_kg(battery_kwh)` | `ev_generated_kwh × grid_kg_co2_per_kwh` (0.39212 from the config) |
| `ev_co2_kg_from_miles(miles)` | Converts miles to battery kWh using `ev_kwh_per_mile_assumed` (0.30), then calls `ev_co2_kg`. Used only **before** simulation; later, SUMO measures the real energy. |
| `sumo_co2_mg_to_kg(co2_mg)` | Divides by 1,000,000, because SUMO reports CO₂ in **milligrams**. (It was first misnamed `ice_co2_kg_from_grams` and renamed, because getting units wrong by 1,000× is an easy and embarrassing mistake.) |
| `lb_per_mwh_to_kg_per_kwh(x)` | `x × 0.45359237 / 1000`. Converts EPA's units into ours. |

Notice that **no number is typed into the functions**. They all read from `config/experiment_config.yaml` (`_energy_cfg()`), unless a test passes a value explicitly. This is a project rule: if you later want to test a cleaner grid, you change one line in the config, not ten places in the code.

#### Where the NYC grid number comes from

- **Source:** the EPA publishes **eGRID**, which gives emission rates for each US grid region. New York City is subregion **NYCW**.
- **eGRID2023, Table 1:** NYCW emits **864.469 lb CO₂ per MWh** generated.
- **Convert units:** 864.469 lb/MWh × 0.4536 kg/lb ÷ 1000 kWh/MWh = **0.392 kg/kWh**.
- **Grid losses:** the same table gives NYCW's "grid gross loss" as 4.2%.
- **Generation mix:** Table 2 shows NYC's electricity is **98% natural gas**. Remember this; it matters later.

The unit conversion, step by step:

```
864.469 lb per MWh
  × 0.45359237 kg per lb   = 392.12 kg per MWh
  ÷ 1000 kWh per MWh       = 0.39212 kg per kWh
```

> 🔍 **Good practice:** we first read this number off EPA's web page, then **confirmed it in EPA's own spreadsheet** (`summary_tables_rev2.xlsx`, eGRID2023 rev2, released 12 June 2025). Always trace a key number back to its original source, and write that source down. The config has a comment saying exactly where it came from.

> 🧠 **Background: why CO₂ and not CO₂e?**
> eGRID gives both: 864.469 lb/MWh CO₂ and 865.744 lb/MWh CO₂e for NYCW. The EPA gasoline factor (8.887 kg per gallon) is **CO₂ only**. If you used CO₂e for EVs and CO₂ for gasoline, you'd be comparing slightly different things, and the comparison would be unfair to EVs. **Rule:** both sides of a comparison must measure the same thing. Here the difference is small (about 0.15%), but the principle matters.

#### What the 10 tests check

Open `tests/test_emissions.py`. In plain words:

1. **The plan's acceptance case:** 25 miles at 25 mpg = 1 gallon = 8.887 kg.
2. A hybrid (45 mpg) emits less than a gasoline car (25 mpg) over 100 miles.
3. Converting 864.469 lb/MWh gives the number in the config (to 5 decimal places), so the config and the source can't drift apart.
4. With no losses, 100 kWh × 0.4 kg/kWh = 40 kg exactly.
5. Adding losses increases emissions, and 10 kWh → 10 / 0.9 / 0.958 kWh generated.
6. 100 miles at 0.3 kWh/mile gives the same CO₂ as 30 kWh.
7. 2,500,000 mg = 2.5 kg (SUMO's unit).
8–9. mpg of 0 or −1 raises an error (this one test runs twice, with two inputs).
10. A charging efficiency of 0 raises an error.

> 🧪 **Try it yourself:** in Python, run
> ```python
> from src.metrics import emissions as em
> print(em.ice_co2_kg(25, 25))          # expect 8.887
> print(em.ev_generated_kwh(1))         # kWh generated per 1 kWh in the battery
> print(em.ev_co2_kg_from_miles(1))     # kg CO₂ per EV mile
> ```
> Compare the last number with the EV row in the emissions table in Step 2 (136.4 g = 0.1364 kg per mile).

#### What can go wrong

| Symptom | Likely cause |
|---|---|
| `ModuleNotFoundError: No module named 'src'` | You're not in the repo root, or you used a different Python. `cd /mnt/c/github/robotaxi` and use `.venv/bin/python -m pytest`. |
| `test_egrid_conversion_matches_config` fails | Someone edited `grid_kg_co2_per_kwh` in the config without changing the source number (or vice versa). |

#### What to check

- [ ] **10 passed.**
- [ ] You can explain why we use CO₂ and not CO₂e. (Hint: the gasoline factor is CO₂-only, and both sides of a comparison must measure the same thing.)
- [ ] Work one example by hand: 25 miles at 25 mpg = 1 gallon = **8.887 kg CO₂**. That's the first test.
- [ ] You can draw the EV energy chain (battery ← charger ← wires ← power plant) and say which number belongs to each arrow.

---

### Step 2: Compute the baseline numbers and charts (T3.1, T3.2)

#### What to do

```bash
python -m src.analysis.baseline
echo "exit code: $?"          # must be 0
```

`python -m src.analysis.baseline` means "run the module `src/analysis/baseline.py` as a program". The `-m` form makes Python treat the repo root as the starting point, so `from src.config import …` works.

> ⚠️ **Always check the exit code.** During development, a crash was hidden because the output was piped through `| tail`: the charts silently stopped updating. An exit code of 0 means success; anything else means an error.

> 🧠 **Background: exit codes and pipes**
> - Every program, when it finishes, hands back a number called the **exit code**. `0` means "everything went fine". Any other number means "something failed". In the shell, `$?` holds the exit code of the last command.
> - A **pipe** (`|`) sends one program's output into another. `python script.py | tail` shows only the last 10 lines. The danger: an error message (a "traceback") can scroll past and be cut off, and `$?` then reports `tail`'s exit code (which is 0), not Python's. So the crash is invisible.
> - Safe habit: when piping, use `set -o pipefail` first, or run without the pipe and read the end of the output.

#### What happens inside (read `src/analysis/baseline.py`)

1. **`load_inputs`** reads:
   - `data/processed/trips_clean.parquet` (only the columns needed: pickup time, pickup and drop-off zone, distance, duration, passenger count, congestion fee). **Parquet** is a compressed table format that's much faster than CSV for millions of rows.
   - `data/processed/zone_hourly_demand.csv`: pickups per zone per hour (built in Phase 2).
   - Zone names from `taxi_zone_lookup.csv`, and the holiday list from the config (MLK Day 2025-01-20, Presidents' Day 2025-02-17).
2. **`is_weekend`** marks a day as "weekend" if it's a Saturday or Sunday **or a holiday**. Holidays behave like weekends for taxi demand, so they're grouped together.
3. **`observed_metrics`** computes 20 headline numbers. For example:
   - trips per day = group the trips by calendar day, count each group, then take the mean of those 86 counts;
   - busiest hour = add up all zones for each hour, then take the largest total (`city_hourly.max()`) and when it happened (`idxmax()`);
   - top-10 share = count pickups per zone, sort, and divide the top 10 zones' total by all trips.

   Every row gets `evidence = "Observed"`.
4. **`emissions_lower_bound`** adds up all passenger miles (17,175,102 miles over 86 days) and runs them through the three formulas from Step 1. Every row gets an `evidence` label starting with "Estimated".
5. **Six `chart_…` functions** draw the charts, and **`finish`** places the title and subtitle at the top of each figure so they never overlap (this fixed a real layout bug).
6. **`main`** saves the two CSV tables and six PNG images.

#### What it creates

| File | Contents | Evidence label |
|---|---|---|
| `results/tables/observed_baseline.csv` | 20 headline numbers | **Observed** |
| `results/tables/emissions_lower_bound.csv` | CO₂ of passenger miles only | **Estimated** |
| `results/charts/baseline_1` … `baseline_6` `.png` | Six charts | Observed |

#### What to check: the numbers

```bash
python -c "import pandas as pd; print(pd.read_csv('results/tables/observed_baseline.csv')[['metric','value','unit']].to_string(index=False))"
```

(`python -c "…"` runs a one-line Python program. This one reads the CSV with **pandas**, the standard Python library for tables, and prints three columns.)

- [ ] About **101,304 trips per day**.
- [ ] Busiest hour: **11,545 trips**, almost 3× the average of 4,221. Fleet size will be decided by peaks like this, not by the average.
- [ ] Median trip: **10.9 minutes** and **1.54 miles**.
- [ ] **78%** of trips paid the new congestion fee.

The full table, for reference (all **Observed**, from `results/tables/observed_baseline.csv`):

| Metric | Value |
|---|---:|
| Study period | 2025-01-05 to 2025-03-31 (86 days) |
| Trips (Manhattan-internal) | 8,712,102 |
| Trips per day: mean / weekday mean / weekend-and-holiday mean | 101,304 / 101,010 / 101,945 |
| Trips per hour: mean / maximum | 4,221 / 11,545 |
| Busiest hour | Thu 20 Mar 2025, 21:00 |
| Passenger-carrying vehicle-hours | 1,782,468 |
| Passenger-carrying miles | 17,175,102 |
| Trip duration: mean / median | 12.3 / 10.9 min |
| Trip distance: mean / median | 1.97 / 1.54 mi |
| Share of trips with passenger count recorded | 81.7% |
| Passengers per trip, mean (where recorded) | 1.29 |
| Share charged the CBD congestion fee | 78.3% |
| Share of pickups in the top 10 zones | 39.1% |
| Busiest pickup zone | 161 (Midtown Center) |

> 🧠 **Background: mean, median, and percentiles**
> - The **mean** (average) adds everything up and divides by the count.
> - The **median** is the middle value when you sort everything: half the trips are shorter, half are longer.
> - A **percentile** generalises this: the 90th percentile is the value that 90% of trips are below. (The median is the 50th percentile.) You'll meet the 90th-percentile wait time as a service target in Phase 5.
>
> Why report both mean and median? Because a few very long trips pull the mean up. Here the mean distance is 1.97 mi but the median is only 1.54 mi: the distribution has a long "tail" of longer trips. The median better describes a *typical* trip.
>
> *Illustrative, not a real result:* five trips of 1, 1, 2, 2, and 14 miles have a mean of 4 miles but a median of 2 miles. One long trip changes the mean a lot and the median not at all.

> 🧠 **Background: why the peak, not the average, decides fleet size**
> A taxi can only do one trip at a time. If at 21:00 on 20 March there were 11,545 trips in one hour, the fleet must be big enough to serve that hour. A fleet sized for the average hour (4,221 trips) could handle only about 37% of the peak-hour trips (4,221 ÷ 11,545), and passengers would wait or be left unserved. Restaurants hire staff for Saturday night, not for the average hour; fleets work the same way. (Check: 11,545 ÷ 4,221 ≈ 2.7.)

> 🧪 **Try it yourself:** find the quietest hour of the whole study period.
> ```python
> import pandas as pd
> h = pd.read_csv("data/processed/zone_hourly_demand.csv", parse_dates=["hour"])
> city = h.groupby("hour")["pickups"].sum()
> print(city.idxmin(), city.min())
> print(city.idxmax(), city.max())     # should be 2025-03-20 21:00, 11545
> ```

#### What to check: the charts

Open each chart in `results/charts/` and ask: **"What is the one thing this chart tells me?"** Each title states its finding.

| Chart | What you should see |
|---|---|
| 1. Zone × hour heatmap | Midtown is darkest at 17–19h; nightlife zones (East Village, West Village) light up after 22h |
| 2. Zone map | Midtown Center and the Upper East Side are darkest; northern Manhattan is pale |
| 3. Hourly profile | Both lines peak at 18:00; the weekend line stays high at midnight (about 6,500) while weekdays drop to about 1,300 |
| 4. Day of week | Saturday highest (121k), Monday lowest (78k, partly because MLK Day and Presidents' Day are Mondays) |
| 5. Distance histogram | Most trips are 0.5–2 miles; the median line is at 1.54 |
| 6. Top OD pairs | The busiest route is Upper East Side South → North (about 800 trips a day): short hops |

**How to read each chart type** (if you've never seen one before):

| Chart type | How to read it | Why it's used here |
|---|---|---|
| **Heatmap** (chart 1) | A grid: one row per zone (the top 30 of 65 by pickups), one column per hour. Darker blue = more pickups. Read across a row to see a zone's daily rhythm; read down a column to compare zones at the same hour. | Shows *where* and *when* together. Different zones peak at different times, which is exactly what a zone-level forecaster (Phase 4) can learn. |
| **Choropleth map** (chart 2) | A map where each area is coloured by a number (average pickups per day). The three busiest zones are labelled in the water to the west, with lines pointing to them. | Shows geography at a glance. Demand is concentrated in the core. |
| **Line chart** (chart 3) | x-axis: hour of day; y-axis: average pickups per hour. Blue = weekday, orange = weekend/holiday. | Compares the daily rhythm of two kinds of days. |
| **Bar chart** (chart 4) | One bar per day of the week, labelled with average trips per day. | Simple comparison across categories. |
| **Histogram** (chart 5) | Trips sorted into 0.25-mile "bins"; bar height = number of trips (in thousands) in that bin. The dashed line is the median. Trips over 10 miles (0.2%) are left off. | Shows the *shape* of a distribution: most trips are short. |
| **Horizontal bar chart** (chart 6) | The 20 busiest origin→destination (**OD**) zone pairs, with average trips per day. | Shows the most common journeys. Many are short hops between neighbouring zones. |

> 🧠 **Background: what is an "OD pair"?**
> **OD** stands for **origin–destination**. An OD pair is "from zone A to zone B". "Upper East Side South → Upper East Side North" is one OD pair; the reverse is a different one. Traffic engineers summarise travel as an **OD matrix**: a table with origins as rows and destinations as columns.

#### What makes a good chart

These charts follow a few rules worth copying in your paper:
- **One colour per meaning.** Blue for the main series, orange for the comparison, and light-to-dark blue for "more vs. less".
- **Units on every axis**, such as "Average pickups per hour" or "Trip distance (miles)".
- **A title that states the finding**, not just the topic: "Saturday is the busiest day…" rather than "Trips by day".
- **A source line** that says "Observed" so readers know the evidence type.

> 📖 **A lesson from building this:** the first versions had overlapping titles, labels covering the map, and a title running off the edge. None of these show up as errors. **You only find them by looking at the picture.** Always open your charts before using them.

#### The emissions lower bound

```bash
python -c "import pandas as pd; print(pd.read_csv('results/tables/emissions_lower_bound.csv').iloc[:, :6].to_string(index=False))"
```

| Vehicle | g CO₂ per passenger-mile |
|---|---:|
| Gasoline (25 mpg) | 355.5 |
| Hybrid (45 mpg) | 197.5 |
| Electric (NYC grid) | 136.4 |

You can reproduce all three by hand using Step 1's formulas (these are derivations from the config, not new results):

```
Gasoline: 8.887 kg ÷ 25 mi            = 0.3555 kg/mi = 355.5 g/mi
Hybrid:   8.887 kg ÷ 45 mi            = 0.1975 kg/mi = 197.5 g/mi
Electric: 0.30 kWh ÷ 0.90 ÷ 0.958     = 0.348 kWh generated per mile
          × 0.39212 kg/kWh            = 0.1364 kg/mi = 136.4 g/mi
```

The full CSV also has totals (all **Estimated**): over the 86 days, 6,105.4 t (gasoline), 3,391.9 t (hybrid), and 2,343.3 t (electric), which is 70.99, 39.44, and 27.25 t per day, or 0.701, 0.389, and 0.269 kg per trip.

- [ ] Hybrid is about **44%** lower than gasoline, and electric about **31%** lower than hybrid.
- [ ] You can explain why it's a **lower bound**: it counts only miles *with* a passenger. Empty miles (driving to pickups, cruising, repositioning) are missing from the data and will come from the simulation.

How the percentages are calculated (always re-check derived numbers like these):

```
Hybrid vs gasoline:  (197.5 − 355.5) ÷ 355.5 = −0.444  → 44.4% lower
EV vs hybrid:        (136.4 − 197.5) ÷ 197.5 = −0.309  → 30.9% lower
```

> 🧠 **Background: what is a "lower bound"?**
> A **lower bound** is a number you know the true value can't be below. Real taxis also drive without passengers: to reach the next pickup, while cruising for hails, or (for robotaxis) while repositioning. Those miles burn fuel or electricity too, but they're not in the TLC data. So the true fleet CO₂ is *this number plus the empty miles' CO₂*: definitely not less.
>
> *Illustrative, not a real result:* if a fleet drove 1 empty mile for every 2 passenger miles, its real CO₂ would be 1.5× the lower bound.

> 🤔 **Think about it:** EVs beat hybrids by only 31%, because NYC's electricity comes mostly from gas. If smart repositioning adds lots of empty miles, could an EV robotaxi fleet end up worse per trip than hybrid taxis? That is exactly what hypothesis **H3b** tests.

#### What can go wrong

| Symptom | Likely cause | Fix |
|---|---|---|
| `FileNotFoundError: …trips_clean.parquet` | Phase 2 hasn't been run | `python -m src.data.pipeline` |
| Exit code not 0, charts have old timestamps | A crash inside a chart function | Run without any pipe and read the traceback at the end |
| Numbers slightly different from this tutorial | The data was rebuilt with a different zone list or cleaning rule | Check `config/experiment_config.yaml` (`exclude_zones` must be `[103, 104, 105, 202, 264, 265]`) and `results/tables/cleaning_log.csv` |

#### What to check (summary)

- [ ] Exit code 0.
- [ ] Two CSVs and six `baseline_*.png` files, with today's timestamp (`ls -l results/charts/`).
- [ ] The four headline numbers above match.
- [ ] You opened all six charts and can say the one finding of each.
- [ ] You can reproduce the three g/mile numbers by hand.

---

### Step 3: Read the baseline report (T3.7)

Open `reports/baseline_report.md`. It collects the numbers and charts and, most importantly, ends with **implications for later phases**: what each finding means for forecasting and simulation.

#### Why a written report?

Numbers and charts on their own don't explain anything. The report turns them into **claims** ("demand is concentrated in the core") and then **consequences** ("so idle taxis will drift outward after drop-offs, which is what repositioning should fix"). That chain, *finding → implication → which later phase uses it*, is how a research project stays connected.

#### How the report is organised

1. Headline figures (Observed)
2. Where demand is (Observed): the top 3 zones (Midtown Center 5,272 pickups a day, Upper East Side South 5,268, Upper East Side North 4,899) together make about 15% of pickups.
3. When it happens (Observed): weekday peak at 18:00 (about 7,700 an hour), lowest at 03:00 (about 200 an hour); nights (00:00–06:00) are 7.8% of trips.
4. Trip characteristics (Observed): only 0.2% of trips exceed 10 miles.
5. Emissions lower bound (Estimated), with an assumptions table.
6. What the data cannot tell us.
7. SUMO network summary.
8. Implications for later phases.

#### What to check

- [ ] Every number is labelled **Observed** or **Estimated**.
- [ ] Section 6, "What the data cannot tell us", lists empty miles, idle time, fleet size, and waiting time. You can explain why each one is missing: there are no vehicle IDs and no GPS between trips.
- [ ] For each row in section 8's table, you can say which later phase uses it (for example: "strong weekday/weekend and night differences" → hour, day-of-week, and holiday features in Phase 4).

> 🧠 **Why can't we observe waiting time?** The TLC record has a **pickup time**, but not the moment the passenger started looking for a taxi (a street hail has no "request" timestamp). So the project uses the pickup time as the request time (protocol assumption 1). Waiting time in this project is always **Simulated**.

---

## Part B: The SUMO road network

### 🧠 Background: what is SUMO, and what is a road network?

**SUMO** (Simulation of Urban MObility) is free traffic-simulation software. You give it:
- a **road network**: the streets, as a file ending in `.net.xml`;
- **demand**: vehicles and people, with where and when they travel.

It then moves every vehicle second by second, following speed limits, traffic lights, and turn rules. In Phase 5 a Python program will control the robotaxis while SUMO runs.

A SUMO network is built from three pieces:

| Piece | Meaning | Real-world example |
|---|---|---|
| **Junction** (node) | A point where roads meet or end | The intersection of 5th Ave and 42nd St |
| **Edge** | **One direction** of a road segment between two junctions | Northbound 5th Ave from 42nd to 43rd St |
| **Lane** | One lane within an edge. Edges have one or more lanes; lane 0 is the rightmost, and with sidewalks enabled it is often a sidewalk. | The right-hand lane of that block |

```
   Junction A ──── edge "A→B" ────► Junction B
              ◄─── edge "B→A" ─────
   A two-way block = 2 edges.  A one-way block = 1 edge.
```

SUMO also creates small **internal edges** inside junctions (their IDs start with `:`). The edge counts in this tutorial (for example 11,575) are the normal edges only.

> 🧠 **Background: OpenStreetMap (OSM)**
> **OpenStreetMap** is a free, volunteer-built map of the world, like Wikipedia for maps. Its data has three element types:
> - **node**: a single point with latitude and longitude;
> - **way**: an ordered list of nodes, such as a street or a building outline. Each way has **tags**, such as `highway=residential`, `oneway=yes`, `bridge=yes`, `name=Broadway`;
> - **relation**: a group of elements with a meaning, such as a borough boundary or a **turn restriction** ("no left turn from this street into that one").
>
> Because OSM changes every day (volunteers edit it), a download from today may differ from one next month. That's why the project **commits the downloaded OSM file** to git: anyone can rebuild exactly the same network.

---

### Step 4: Build the networks (T3.4, T3.5)

#### What to do

```bash
python -m src.simulation.build_network
```

On the first run this downloads OpenStreetMap roads (about 12.8 MB) and builds two networks:

| Network | Purpose | Size |
|---|---|---|
| `midtown.net.xml` | Small pilot (14th–59th St) for quick tests | 2,661 edges |
| `manhattan.net.xml` | The real study network | 11,575 edges |

> In SUMO, an **edge** is one direction of a road segment between two junctions (nodes). A two-way street block is two edges.

Useful options (from the script's `argparse` section):
- `--force` rebuilds the networks even if they exist. It does **not** re-download OSM (delete `sumo_projects/manhattan/osm/manhattan.osm.xml` for that).
- `--only midtown` or `--only manhattan` builds just one.

Like all pipeline scripts in this project, it is **idempotent**: if the output already exists, it prints `skip … (exists)` and does nothing. Running it twice is safe.

#### What happens inside (read `build_network.py`)

1. **Download.** The **Overpass API** asks OpenStreetMap for all drivable roads inside the Manhattan borough boundary (OSM relation 8398124), plus turn restrictions.
   - Searching for "Manhattan" also finds towns in Kansas, Montana, and Illinois! We use the exact relation ID to be sure.
2. **Roosevelt Island is out of scope.** It is part of Manhattan, but **cars can only get there from Queens**, and it has just 0.003% of pickups. To keep the project simple, zone 202 is excluded (see the protocol change log). Its streets are still in the download, but the trimming step below removes them automatically because they can't be reached from Manhattan.
3. **netconvert** (run inside Docker) converts OSM into a SUMO network: it joins complex intersections, guesses traffic lights and sidewalks, and keeps the street names.
4. **Trimming.** Cutting the map at the borough boundary leaves bridge stubs and one-way dead ends. A car that drives in can never get out. We keep only the **largest strongly connected component**: the set of edges where *every edge can reach every other edge*. This removed 339 edges, including Roosevelt Island's streets.

Now in more detail, function by function:

**1a. `build_network.py:overpass_query` and `download_osm`.** The **Overpass API** is a web service that answers questions about OSM data. The query says, in effect: "inside area 3608398124 (that's relation 8398124 plus a fixed offset Overpass uses for areas), give me every way whose `highway` tag is one of these road types, all the nodes they use, and every turn-restriction relation that touches them." The road types are listed in `ROAD_TYPES`, from `motorway` down to `living_street`.
- **Service roads are deliberately left out.** In OSM, `highway=service` covers parking-lot aisles, driveways, and alleys. They'd add many dead ends and are not where taxis cruise.
- The download is written to a temporary `.part` file and renamed only when complete, so a broken download never looks like a finished one.
- It goes to `sumo_projects/manhattan/osm/` because the container can only see `sumo_projects/`.
- The real download: **12.8 MB with 931 turn restrictions**.

> 🧠 **Why the relation ID matters:** "Manhattan" is not unique. An Overpass search for administrative boundaries named Manhattan returned six relations, including towns in Kansas, Montana, and Illinois. Relation **8398124** is the New York borough (admin level 7, border type "borough"). Using a precise ID instead of a name is a general lesson: **identify things by unique IDs, not by names.**

**3a. `build_network.py:build`, first netconvert run.** **netconvert** is SUMO's converter from map data to a SUMO network. The options in `NETCONVERT_OPTS` and what they mean:

| Option | Plain meaning |
|---|---|
| `--geometry.remove` | Simplify: merge edges that are really one continuous road |
| `--ramps.guess` | Add on/off ramp lanes on highways where they're likely |
| `--junctions.join` | Merge clusters of nearby junctions (common on wide avenues with medians) into one intersection |
| `--tls.guess-signals`, `--tls.join` | Detect traffic lights ("TLS" = traffic light system) from OSM signal nodes, and combine nearby ones |
| `--keep-edges.by-vclass passenger` | Keep only edges that passenger cars may use |
| `--remove-edges.isolated`, `--keep-edges.components 1` | Drop small disconnected pieces |
| `--sidewalks.guess` | Add sidewalks, so simulated passengers can walk to the curb |
| `--roundabouts.guess` | Detect roundabouts |
| `--output.street-names` | Keep street names (essential for debugging, as you'll see in Step 5) |
| `--osm.all-attributes --osm.extra-attributes bridge,tunnel` | Copy the OSM `bridge` and `tunnel` tags onto edges, so `zone_edges.py` can exclude them |

For Midtown only, `--keep-edges.in-geo-boundary` keeps edges inside a box (longitude −74.012 to −73.958, latitude 40.733 to 40.768: about 14th to 59th Street).

**4a. `build_network.py:largest_scc_edges`, trimming.** After the first conversion, the script loads the raw network with **sumolib** (SUMO's Python library for reading networks), builds a list of "which edges can a car drive onto next from each edge" (`getAllowedOutgoing("passenger")`, which respects turn restrictions), and runs **Kosaraju's algorithm** to find the largest strongly connected component. Edges not in it are written to `manhattan.drop_edges.txt` (339 lines for Manhattan, 236 for Midtown), and netconvert runs a **second time** with `--remove-edges.input-file` to delete them. Finally the script reloads the result and checks again that it's 100% strongly connected.

> 🧠 **Strongly connected:** imagine the roads as one-way arrows. A group is "strongly connected" if you can drive from any road in it to any other road and back. The code finds it with **Kosaraju's algorithm**, a classic graph algorithm worth reading about.

> 🧠 **Background: graphs, one-way stubs, and strong connectivity**
> Mathematicians call a network of points and arrows a **directed graph**. For trimming, the project treats each **edge** (road direction) as a point, and draws an arrow from edge X to edge Y if a car can drive straight from X onto Y.
>
> *Illustrative, not the real network:*
> ```
>     A ──► B ──► C
>     ▲           │
>     └─── D ◄────┘          E ──► A        C ──► F
> ```
> - A, B, C, D form a loop: from any of them you can reach any other and come back. They are **strongly connected**.
> - **E** can drive into the loop but nothing leads back to E. A taxi parked on E could leave, but no taxi could ever be sent *to* E. That's like a cut-off bridge stub at the map boundary.
> - **F** can be entered from C, but there's no way out. A taxi that drives onto F is **trapped forever**: a **one-way stub** or dead end.
>
> The largest strongly connected component here is {A, B, C, D}. Trimming removes E and F.
>
> Why this is essential: in Phase 5, a taxi could be sent to pick someone up on F and then never return to serve anyone else. Or a passenger could be placed on E, and no taxi could ever reach them. Either would quietly ruin the results. Trimming guarantees **every remaining edge can reach every other edge**.
>
> **Kosaraju's algorithm** finds these groups in two passes over the graph: first it explores following the arrows and records the order in which edges are "finished"; then it explores the reversed arrows in the reverse of that order, and each exploration collects exactly one strongly connected group. The code (`largest_scc_edges`) uses an "iterative" version with an explicit stack instead of a function calling itself; a common reason for this is that deep recursion over thousands of edges can hit Python's recursion limit.

> 🧠 **Why Roosevelt Island disappears automatically:** the island's only car bridge goes to Queens, and no Queens streets are downloaded. So from Manhattan's point of view, the island's streets are unreachable (like E or F above). The trimming drops them without any special code for the island.

#### Why build two networks?

The Midtown network (2,661 edges) is small, so it loads and simulates quickly. It's for fast experiments and debugging. The full Manhattan network (11,575 edges) is the real study area. This "small pilot first, full scale second" pattern is common in research. The plan also had a **fallback**: if the full Manhattan network had failed Gate G2, the study area would have shrunk to Midtown.

#### What can go wrong

| Symptom | Likely cause | Fix |
|---|---|---|
| `service "sumo" is not running` or a docker error | The container isn't up | `docker compose up -d` |
| Overpass download times out or returns an error | The public server is busy | Wait and retry. (Normally not needed: the OSM file is committed to git.) |
| `skip midtown.net.xml (exists)` and nothing else happens | Idempotency: outputs already exist | Fine. Use `--force` only if you changed the build. |
| The strongly connected count isn't `N/N` | Something changed in the build | Don't use the network. Check that the second netconvert ran and that you're using the current `build_network.py`. |

#### What to check

- [ ] The output ends with `strongly connected: 11575/11575` for Manhattan, and `2661/2661` for Midtown. (Older notes from before the Roosevelt Island re-scope show `12766/12766`; the current network is 11,575 edges.)
- [ ] The trimming line shows 339 edges removed for Manhattan and 236 for Midtown.
- [ ] Manhattan has 11,575 edges and 6,045 nodes; Midtown 2,661 edges and 1,560 nodes.
- [ ] Open it in the SUMO GUI and zoom around (it appears as a window on your Windows desktop):

```bash
docker compose exec sumo sumo-gui -n /projects/manhattan/net/manhattan.net.xml
```

Find Central Park, the FDR Drive, Broadway's diagonal, and the bridges.

> 🧪 **Try it yourself:** count edges and look at a few street names without the GUI.
> ```python
> import sumolib
> net = sumolib.net.readNet("sumo_projects/manhattan/net/midtown.net.xml")
> print(len(net.getEdges()), len(net.getNodes()))      # expect 2661 1560
> print(sorted({e.getName() for e in net.getEdges() if e.getName()})[:20])
> ```
> (Midtown loads in seconds; Manhattan takes longer.)

---

### Step 5: Map taxi zones to streets (T3.6)

#### What to do

```bash
python -m src.simulation.zone_edges
```

#### Why

The taxi data says "pickup in zone 161". SUMO needs an actual street. For each zone, this lists the streets where a passenger could be picked up:
- the street's midpoint is inside the zone;
- it allows both cars and pedestrians;
- it is at least 20 m long;
- it is **not** a highway, bridge, or tunnel.

Later, each simulated trip gets a random street from its zone. Longer streets are more likely to be chosen.

> 🧠 **Background: taxi zones and polygons**
> NYC's TLC divides the city into **taxi zones**, each with a number (`LocationID`) and a boundary shape. A boundary is stored as a **polygon**: a closed outline made of latitude/longitude points. The project uses 65 Manhattan zones. "Is this point inside this polygon?" is the basic question of **GIS** (geographic information systems), and the Python library **geopandas** answers it for thousands of points at once with a **spatial join** (`sjoin`).

#### What happens inside (read `zone_edges.py`)

1. **`build_zone_edges`** goes through every edge in `manhattan.net.xml` and keeps it only if it passes **all** of these filters:
   - `allows("passenger")` **and** `allows("pedestrian")`: a taxi can drive there and a person can stand there;
   - at least `MIN_LENGTH_M` = 20 m long (room for a taxi to pull over);
   - its road type is not motorway or trunk (no pickups on the FDR Drive or the Henry Hudson Parkway);
   - its `bridge` and `tunnel` parameters are `"no"` (these came from the netconvert option in Step 4);
   - `is_bridge_ramp(name)` is false: the street name doesn't contain "Bridge" (except names containing "Bridge Street", which are ordinary streets).
2. For each surviving edge, **`edge_midpoint_lonlat`** walks along the edge's shape to the point halfway along its length, and converts it from SUMO's x/y metres to longitude/latitude (`convertXY2LonLat`).
3. A **spatial join** (`gpd.sjoin(..., predicate="within")`) finds which zone polygon each midpoint falls in.
4. For each zone, it stores the list of edge IDs and their lengths in `sumo_projects/manhattan/net/zone_edges.json`. The lengths are used later for **length-weighted sampling**: a 200 m street is twice as likely to be picked as a 100 m street, which roughly matches the idea that a longer street has more doorways.
5. **`build_edge_zone`** does the reverse for *every* drivable edge (including highways and bridges): "which zone is this edge in?" Edges outside every polygon (on a bridge over the river, say) get the **nearest** zone (`sjoin_nearest`). This file, `edge_zone.json` (11,575 edges), lets the simulator later say "this taxi is currently in zone X".
   - To measure "nearest" as a real distance, the points are first converted to **EPSG:2263**, a map projection for New York measured in feet. Longitude/latitude degrees aren't equal distances, so measuring "nearest" in degrees would be slightly wrong.
6. **`plot_zone_edges`** draws `results/charts/network_zone_edges.png`: all streets in grey, pickup streets coloured by zone, zone outlines in black.
7. **`main`** prints a summary and **returns exit code 1 if any zone has fewer than 5 pickup edges** (`MIN_EDGES_PER_ZONE`), so a broken mapping can't pass silently.

*Illustrative, not a real result:* suppose zone 999 has three qualifying edges of 40 m, 60 m, and 100 m (200 m total). A simulated pickup in zone 999 is placed on them with probabilities 20%, 30%, and 50%.

> 📖 **A bug caught by common sense:** while Roosevelt Island was still in scope, the first version calculated the drive from Midtown to the island as **3.4 km**. That seemed too short, because you have to go through Queens. Tracing the route showed it ended **on the Queensboro Bridge**, which passes *over* Roosevelt Island. The bridge's midpoint fell inside the island's zone, so it was picked as a "pickup street". Nobody can be picked up on a bridge deck! The fix was to exclude bridges and tunnels, and later also bridge approach and exit ramps (such as "Queensboro Bridge Approach"). The island has since been taken out of scope, but the lesson, and the tests guarding against it, still apply to every zone.

#### Lesson learned, in detail: the Queensboro Bridge bug

| | |
|---|---|
| **What happened** | The route from Midtown to Roosevelt Island came out as 3.4 km. |
| **Why it happened** | The mapping rule only asked "is the street's midpoint inside the zone?" On a flat 2-D map, the Queensboro Bridge deck passes directly over Roosevelt Island, so its midpoint *is* inside zone 202's polygon. The rule had no idea the bridge is high above the island. |
| **How it was found** | Not by an error message (there was none). The landmark route output looked **too short** for a trip that must go through Queens. Printing the route's street names showed it ended on the Queensboro Bridge. |
| **The fix** | (1) Re-import the network with `--osm.all-attributes --osm.extra-attributes bridge,tunnel`, which tagged 297 bridge and 90 tunnel edges in that original build (the current trimmed Manhattan network has 232 bridge and 67 tunnel edges); (2) exclude those edges from pickups. After the fix the route was 7.8 km, via the bridge and Queens, which is realistic. (3) Later, a name check found land-side ramps such as "Queensboro Bridge Approach/Exit" and "145th Street Bridge" that OSM tags `bridge=no` (because they're on land). These are now excluded by name with `is_bridge_ramp`, which keeps ordinary streets like "Bridge Street". |
| **General takeaway** | A rule that works in 2-D can fail in a 3-D world. **Sanity-check outputs against what you know about reality** (here: "you must go through Queens, so it can't be that short"). And when you fix a bug, add a **regression test** so it can never come back silently. |

> 🧠 **Background: regression tests**
> A **regression** is when something that used to work breaks again. A **regression test** is written right after fixing a bug, to check the bug stays fixed. Here, `tests/test_phase3.py:test_no_pickups_on_bridges_or_bridge_ramps` checks that no pickup edge name looks like a bridge ramp, and that `is_bridge_ramp` treats "Queensboro Bridge Approach" and "Bridge Street" correctly. `test_zone_edges_are_valid_pickup_edges` checks the bridge/tunnel tags of every pickup edge.

#### What can go wrong

| Symptom | Likely cause | Fix |
|---|---|---|
| `skip zone_edges.json (exists)` | Idempotent skip; it still prints the summary | Use `--force` after rebuilding the network |
| `zones with < 5 edges: {...}` and exit code 1 | A zone lost its streets (network changed, filter too strict) | Look at that zone on the chart; check the filters |
| Edge IDs in `zone_edges.json` not found in the network | You rebuilt the network but not the mapping | `python -m src.simulation.zone_edges --force` |

#### What to check

- [ ] The output says `zones: 65`, with a minimum of at least 11 edges per zone (median about 97). The real run: min 11, median 97, max 346. (The zone with only 11 is Battery Park, zone 12, which is small and mostly park.)
- [ ] Open `results/charts/network_zone_edges.png`. Every zone's streets should be coloured inside its boundary. Highways, bridges, tunnels, and bridge ramps should be grey. Check the small zones at the edges, such as Randalls Island (east of East Harlem), Marble Hill (at the very top), and Battery Park (at the southern tip): each should have coloured streets. Roosevelt Island should not appear.
- [ ] `edge_zone.json` was saved with 11,575 edges (one per network edge).

> 🧪 **Try it yourself:** which zones have the fewest pickup streets?
> ```python
> import json
> m = json.load(open("sumo_projects/manhattan/net/zone_edges.json"))
> counts = sorted((len(v["edges"]), int(z)) for z, v in m.items())
> print(counts[:5], counts[-3:])
> ```
> Then look up the zone names in `data/raw/zones/taxi_zone_lookup.csv`. Do the smallest ones make sense geographically?

---

### Step 6: Prove the network works (Gate G2)

#### What to do

```bash
python -m src.simulation.validate_network --net midtown
python -m src.simulation.validate_network
```

> 🧠 **Background: what is a "gate"?**
> The project plan has **gates** (G1–G4): go/no-go checkpoints. You don't continue past a gate until its conditions are met. **Gate G2** asks: "does the full Manhattan network route reliably, and does every zone have streets?" If not, the fallback was to shrink the study to Midtown. Gates stop you from building weeks of work on a broken foundation.

#### What happens inside (read `validate_network.py`)

1. **Random pairs.** From all edges that allow cars and pedestrians, it picks random (start, end) pairs: 50 for Midtown, 200 for Manhattan. The random generator uses the config's `seed` (42), so the same pairs are chosen every time (**determinism**: anyone can reproduce the check).
2. **Tool 1: sumolib** (on the host). `route_km` asks `net.getShortestPath(a, b, vClass="passenger")` for the shortest drivable path. If it returns nothing, the pair failed.
3. **Tool 2: duarouter** (in Docker). `duarouter_check` writes all pairs as `<trip>` lines in an XML file, runs SUMO's own router `duarouter` on them, and counts how many `<vehicle>` routes come out. `--ignore-errors` means a failed trip is skipped rather than crashing, so the count reveals failures. Leftover files are deleted afterwards.
4. **All zone pairs** (Manhattan only). For each zone, `representative_edges` picks its **longest pickup edge**. Then it routes from every zone to every other zone: 65 × 64 = 4,160 routes. (Why 64? A zone isn't routed to itself.)
5. **Landmark routes.** It prints the length of some memorable trips (Battery Park ↔ Inwood, and Midtown Center ↔ Randalls Island, Marble Hill, Battery Park) for a common-sense check.
6. It prints `RESULT: PASS` and exits with code 0 only if **everything** routed; otherwise `RESULT: FAIL` and code 1.

#### What it tests

| Test | Why |
|---|---|
| 200 random street pairs, routed by **two different tools** (sumolib and SUMO's duarouter) | Two independent tools agreeing is strong evidence |
| **Every zone to every other zone**: 65 × 64 = 4,160 routes | No zone can be unreachable |
| Landmark routes with distances | Common-sense check of the lengths |

> 🧠 **Why two tools?** Each tool could have its own bug or its own way of reading the network (for example, handling turn restrictions differently). If only sumolib were used and it had a bug that ignored one-way rules, every route might "succeed" while being impossible in SUMO. When two independently written tools agree on all 200 pairs, it's much less likely that both are wrong in the same way. Scientists call this **triangulation** or independent verification.

#### Lesson learned, in detail: the landmark in the park

| | |
|---|---|
| **What happened** | The first landmark check failed with "no edge within 200 m" for Randalls Island. |
| **Why it happened** | The landmark was a hand-picked latitude/longitude point, which turned out to be inside a park, more than 200 m from any drivable street. |
| **How it was found** | The validation script failed loudly. |
| **The fix** | Instead of typing coordinates, use a **representative edge per zone**: the longest pickup edge from the zone mapping. This also made it easy to add the much stronger all-pairs zone-to-zone check. |
| **General takeaway** | Hand-typed inputs are fragile. Derive test inputs from your own data where possible, and when a check fails, ask whether the *check* is wrong before assuming the *thing being checked* is. |

#### What can go wrong

| Symptom | Likely cause |
|---|---|
| `FileNotFoundError: … zone_edges.json` on Manhattan | Run Step 5 first (the zone check needs the mapping) |
| sumolib passes but duarouter is lower | The tools disagree; one of them sees a restriction the other doesn't. Investigate before passing the gate. |
| A landmark distance is wildly off (much shorter or longer than a map app) | Possible mis-mapped edge, like the bridge bug. Print the route's street names. |

#### What to check

- [ ] Midtown: `50/50` routed in both tools, and `RESULT: PASS`.
- [ ] Manhattan: `200/200` in both, `4160/4160` zone pairs, and `RESULT: PASS`.
- [ ] The distances make sense. Compare with a map app if you like:

| Route | Expected |
|---|---|
| Battery Park → Inwood (the full length of Manhattan) | about 16 km |
| Midtown → Battery Park | about 6 km |
| Midtown → Marble Hill | about 13 km |

The exact values from the real run (each direction): Battery Park ↔ Inwood **16.3 / 16.7 km**, Midtown ↔ Battery Park **5.8 / 6.0 km**, Midtown ↔ Marble Hill **12.8 / 12.9 km**, Midtown ↔ Randalls Island **9.3 / 8.7 km**.

> 🤔 **Why aren't the two directions equal?** One-way streets. Going north you might use one avenue, going south a different one, and the turn options differ too. In Manhattan, "there and back" is often not the same distance.

🎉 **Gate G2 passed:** the network routes reliably and every zone has streets.

---

### Step 7: Run all tests

```bash
pytest -q
```

- [ ] **35 passed.** `tests/test_phase3.py` checks the evidence labels, the emissions ordering, that all six charts exist, that the network is strongly connected, that every zone has valid pickup streets, that Roosevelt Island is out of scope, and that the bridge bug stays fixed.

Notes:
- **35 was the total at the end of Phase 3.** If you run this after Phase 4 or 5, you'll see more tests, because later phases added their own. What matters is that they all pass. To run only the Phase 3 tests: `pytest -q tests/test_phase3.py tests/test_emissions.py`, which gives **18 passed** (8 + 10).
- The file `test_traci.py` in the repo root is an old setup check that connects to a SUMO server on port 8813 as soon as it's loaded. If no SUMO server is listening, `pytest -q` from the root may show a collection error for that file. Running `pytest -q tests/` avoids it.

What the 8 tests in `tests/test_phase3.py` check:

| Test | Checks |
|---|---|
| `test_every_metric_is_observed` | Every row of `observed_baseline.csv` is labelled Observed |
| `test_lower_bound_is_estimated_and_ordered` | The emissions rows are labelled Estimated, and gasoline > hybrid > electric |
| `test_six_charts` | Exactly six `baseline_*.png` files exist |
| `test_network_strongly_connected` | Running Kosaraju on the final network keeps 100% of edges |
| `test_every_zone_has_edges` | The mapping's zones are exactly the 65 study zones, each with ≥ 5 edges and a length for every edge |
| `test_zone_edges_are_valid_pickup_edges` | Every pickup edge allows cars and pedestrians and is not a bridge or tunnel |
| `test_roosevelt_island_out_of_scope` | Zone 202 isn't in the mapping |
| `test_no_pickups_on_bridges_or_bridge_ramps` | The bridge-ramp regression test (see Step 5) |

The baseline tests are **skipped** (not failed) if `observed_baseline.csv` doesn't exist yet, and the network tests are skipped if `manhattan.net.xml` doesn't exist. If you see "skipped", run the earlier steps.

---

## All the lessons from Phase 3, in one place

| # | Lesson | What happened | Why | How found | Fix | Takeaway |
|---|---|---|---|---|---|---|
| 1 | **Hidden crash behind a pipe** | After changing a map title, the charts silently stopped updating | Sorting a GeoDataFrame by its `geometry` column with a key function isn't supported, so `baseline.py` crashed; the traceback was cut off by `\| tail` | Chart timestamps were old | Sort by an explicit latitude column (see `chart_zone_map`); check exit codes | **Always check exit codes when piping.** No error on screen doesn't mean no error. |
| 2 | **Chart layout problems** | Titles overlapped subtitles, map labels covered zones, a title ran off the edge, an axis said "1000k" | Default matplotlib layout | Only by **looking** at the PNGs | `finish()` helper; labels moved into the water with leader lines; axis "Trips (thousands)" | Layout bugs produce no errors. Open every chart. |
| 3 | **Ambiguous name "Manhattan"** | The boundary search returned six places, including towns in Kansas, Montana, and Illinois | Names aren't unique | Inspecting the query results | Use relation ID 8398124 | Identify things by unique IDs. |
| 4 | **Landmark in a park** | "No edge within 200 m" for Randalls Island | Hand-typed coordinate in a park | Validation failed | Representative edge per zone; added the all-pairs check | Derive test inputs from data; question the check, too. |
| 5 | **Queensboro Bridge bug** | Midtown → Roosevelt Island = 3.4 km, too short | Bridge midpoint inside the island's polygon | Common sense about the distance; printing street names | Exclude bridges, tunnels, and bridge ramps; regression tests | Sanity-check against reality; guard fixes with tests. |
| 6 | **Re-scope (Roosevelt Island out)** | Reaching the island needed a strip of Queens streets in the network | Its only car bridge is from Queens | Planning the network | Exclude zone 202 (0.003% of pickups), logged in the protocol change log (v1.1) before any forecasting or simulation | Scope changes are allowed if made **before seeing results** and **written down with a reason**. |

---

## Phase 3 summary checklist

| ✔ | Item | Expected result |
|---|---|---|
| ☐ | Emissions module | 10 tests pass; you can explain the EV energy chain |
| ☐ | Baseline numbers | 101k trips/day; peak hour 11,545 |
| ☐ | Six charts | Each one opened and understood |
| ☐ | Emissions lower bound | Gasoline 355, hybrid 198, EV 136 g CO₂ per passenger-mile |
| ☐ | Baseline report | Read; every number labelled |
| ☐ | Networks | Midtown 2,661 and Manhattan 11,575 edges, 100% strongly connected |
| ☐ | Zone mapping | 65 zones, at least 11 streets each; map checked |
| ☐ | Validation | All routes pass, including 4,160 zone pairs |
| ☐ | Tests | 35 passed (at the end of Phase 3; more after later phases) |

## Write it down (for your paper)

1. **The grid emission factor** and its exact source (eGRID2023 rev2, NYCW, 864.469 lb/MWh), plus the losses you included.
   - *Tip:* include the unit conversion and the reason for CO₂ rather than CO₂e. Put the charging efficiency (0.90) in your assumptions list, since it's an assumption, not a measurement.
2. **Three findings about demand** that surprised you, with the chart that shows each.
   - *Tip:* state each as a finding with its evidence label, e.g. "*Observed:* …". Choose findings that matter for the later phases.
3. **Why the EV advantage over hybrids is only about 31%** in NYC.
   - *Tip:* connect it to the 98% natural-gas generation mix and to H3b.
4. **How you built the road network:** the data source, why Roosevelt Island is out of scope, the strongly-connected trimming, and the validation results.
   - *Tip:* a methods section should let someone else rebuild it: OSM relation ID, the snapshot file, the netconvert options, and the numbers (11,575 edges, 339 removed, 200/200 and 4,160/4,160 routes).
5. **The Queensboro Bridge bug.** Judges love hearing how you caught and fixed a mistake.
   - *Tip:* tell it in the order: symptom → investigation → cause → fix → test.

Remember the project's authorship rule: the paper's words must be **yours**. Use these notes as raw material, not as finished text.

## Review questions

1. Why is the emissions table a *lower bound*? Which missing miles would make it higher?
2. Fleet size depends on the peak hour, not the average. Why? What would happen with a fleet sized for the average?
3. What does "strongly connected" mean, and what would go wrong in the simulation without it?
4. Why must pickup streets exclude bridges and highways? Give a real-world reason, not just "the code says so".
5. We checked routing with two different tools. Why is agreement between two independent methods stronger evidence than one?
6. The NYC grid is 98% natural gas. How would the EV-vs-hybrid result change in a city with a cleaner grid, and how could you test this in Experiment E?

### Hints (not full answers: write your own)

1. Think about what a taxi does between trips. List at least three kinds of driving that have no passenger. Which data source *doesn't* record them, and which phase will provide them?
2. Use the numbers 11,545 and 4,221. What happens to the passengers at 21:00 if the fleet can only handle about 4,000 trips an hour? Which service targets (protocol) would fail?
3. Draw the small arrow diagram from Step 4. What happens to a taxi sent to edge F? To a passenger placed on edge E? Would a simulation crash, or quietly give wrong numbers?
4. Think about safety and law (stopping on the FDR Drive), physical reality (a bridge deck is above the zone, not in it), and what the Queensboro Bridge bug did to a distance.
5. What kinds of mistakes could one tool make? Would two separately written programs be likely to make the *same* mistake on all 200 pairs?
6. Look at the formula: which single number in the EV chain represents "how clean the grid is"? What happens to the EV g/mile if it halves? The hybrid number doesn't involve electricity at all. Experiment E is the energy-sensitivity experiment in the protocol: what would you vary, and what would you compare?

---

## Glossary

| Term | Meaning |
|---|---|
| **Baseline** | The reference you compare results against |
| **Choropleth** | A map with areas coloured by a value |
| **CO₂ / CO₂e** | Carbon dioxide / CO₂ plus other greenhouse gases expressed as CO₂ |
| **Container** | A running, sealed instance of a Docker image; here it runs SUMO |
| **CRS / EPSG code** | Coordinate reference system: how map coordinates are defined. EPSG:4326 = longitude/latitude; EPSG:2263 = a New York projection in feet |
| **Determinism / seed** | Using a fixed random **seed** (42) so "random" choices are the same every run |
| **Docker / Docker Compose** | Software for running programs in containers / a tool that starts containers from `docker-compose.yml` |
| **duarouter** | SUMO's command-line route calculator |
| **Edge** | One direction of a road segment between two junctions |
| **eGRID** | EPA's database of power-grid emission rates by US region; NYC is subregion NYCW |
| **Emission factor** | CO₂ per unit of fuel or energy (8.887 kg/gallon; 0.39212 kg/kWh generated) |
| **Evidence label** | Observed, Estimated, or Simulated: where a number came from |
| **Exit code** | The number a program returns when it ends; 0 = success |
| **Gate** | A go/no-go checkpoint in the plan (G2 = network works) |
| **GIS** | Geographic information systems: software and methods for maps and spatial data |
| **Grid gross loss** | Share of generated electricity lost in transmission and distribution (4.2% for NYCW) |
| **Heatmap** | A grid of coloured cells, darker = larger value |
| **Histogram** | A bar chart of how many values fall in each range ("bin") |
| **Idempotent** | Safe to run twice: the second run skips work that's already done |
| **Junction (node)** | A point where roads meet |
| **Kosaraju's algorithm** | A classic method to find strongly connected components in a directed graph |
| **kWh / MWh** | Units of energy; 1 MWh = 1,000 kWh |
| **Lane** | One lane of an edge; lane 0 is the rightmost (often a sidewalk in this network) |
| **Lower bound** | A value the truth cannot be below |
| **Mean / median / percentile** | Average / middle value / value that a given share of data is below |
| **netconvert** | SUMO's tool that converts map data (OSM) into a SUMO network |
| **OD pair** | Origin–destination pair: "from zone A to zone B" |
| **OpenStreetMap (OSM)** | Free, volunteer-built world map; data made of nodes, ways, and relations |
| **One-way stub** | A road piece you can enter but not leave (or leave but never reach) |
| **Overpass API** | A web service for querying OSM data |
| **Parquet** | A fast, compressed file format for large tables |
| **Passenger-mile** | One mile driven with a passenger on board |
| **Pipe (`\|`)** | Sends one command's output into another command |
| **Polygon** | A closed shape of coordinates, e.g. a taxi-zone boundary |
| **Port** | A numbered "door" for network connections. TraCI uses ports 8813–8836 (used from Phase 5) |
| **Regression test** | A test that makes sure a fixed bug stays fixed |
| **Relation (OSM)** | A group of OSM elements with a meaning, e.g. a boundary or a turn restriction |
| **Spatial join** | Matching rows by location, e.g. "which zone polygon contains this point?" |
| **Strongly connected component** | A group of points in a directed graph where each can reach every other |
| **sumolib** | SUMO's Python library for reading networks and computing routes |
| **SUMO / sumo-gui** | The traffic simulator / its graphical viewer |
| **Taxi zone** | One of the TLC's numbered areas (`LocationID`); 65 are in this study |
| **TraCI** | "Traffic Control Interface": lets a Python program control a running SUMO simulation over a port (used from Phase 5) |
| **Turn restriction** | A rule like "no left turn", imported from OSM (931 in the download) |
| **Virtual environment (`.venv`)** | A private Python installation with this project's packages |
| **Volume mount** | A folder shared between host and container (`sumo_projects/` ↔ `/projects`) |

---

## Next: Phase 4

Phase 4 trains the machine-learning models that forecast demand in each zone 30 minutes ahead. See `plan/robotaxi_project_plan.md` (Phase 4), `docs/tutorial-p4.md`, and its detailed companion if one exists.
