# Phase 3 Tutorial: Baseline Analysis and the SUMO Road Network

Phase 3 has two halves:

1. **Baseline analysis:** describe Manhattan taxi demand with real numbers and charts, and set up the emissions calculations.
2. **SUMO road network:** turn OpenStreetMap into a road network that simulated robotaxis can drive on, and link every taxi zone to real streets.

The network is the riskiest part of the whole project, which is why we build it now, long before the simulation.

> **Time needed:** about 3–4 hours with reading and checks. The scripts run in about 2 minutes.

---

## Before you start

- Phase 2 is complete (`python -m src.data.pipeline` has run, and `pytest` passes).
- The SUMO container is running:

```bash
cd /mnt/c/github/robotaxi
source .venv/bin/activate
docker compose up -d
docker compose ps          # sumo-sim should be "Up"
```

### The big picture

```
 data/processed/ ──► src/analysis/baseline.py ──► results/tables + results/charts ──► reports/baseline_report.md
                                                                          ▲
 config (energy) ──► src/metrics/emissions.py ────────────────────────────┘

 OpenStreetMap ──► build_network.py ──► manhattan.net.xml ──► zone_edges.py ──► zone_edges.json
                   (Overpass + netconvert                       (zone → streets)
                    in Docker + trimming)       validate_network.py checks routing
```

---

## Part A: Baseline analysis

### Step 1: Set up the emissions calculations (T3.3)

#### What to do

Open `src/metrics/emissions.py` and the `energy:` section of `config/experiment_config.yaml`. Then run:

```bash
pytest -q tests/test_emissions.py
```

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

#### Where the NYC grid number comes from

- **Source:** the EPA publishes **eGRID**, which gives emission rates for each US grid region. New York City is subregion **NYCW**.
- **eGRID2023, Table 1:** NYCW emits **864.469 lb CO₂ per MWh** generated.
- **Convert units:** 864.469 lb/MWh × 0.4536 kg/lb ÷ 1000 kWh/MWh = **0.392 kg/kWh**.
- **Grid losses:** the same table gives NYCW's "grid gross loss" as 4.2%.
- **Generation mix:** Table 2 shows NYC's electricity is **98% natural gas**. Remember this; it matters later.

> 🔍 **Good practice:** we first read this number off EPA's web page, then **confirmed it in EPA's own spreadsheet**. Always trace a key number back to its original source, and write that source down. The config has a comment saying exactly where it came from.

#### What to check

- [ ] **10 passed.**
- [ ] You can explain why we use CO₂ and not CO₂e. (Hint: the gasoline factor is CO₂-only, and both sides of a comparison must measure the same thing.)
- [ ] Work one example by hand: 25 miles at 25 mpg = 1 gallon = **8.887 kg CO₂**. That's the first test.

---

### Step 2: Compute the baseline numbers and charts (T3.1, T3.2)

#### What to do

```bash
python -m src.analysis.baseline
echo "exit code: $?"          # must be 0
```

> ⚠️ **Always check the exit code.** During development, a crash was hidden because the output was piped through `| tail`: the charts silently stopped updating. An exit code of 0 means success; anything else means an error.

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

- [ ] About **101,304 trips per day**.
- [ ] Busiest hour: **11,545 trips**, almost 3× the average of 4,221. Fleet size will be decided by peaks like this, not by the average.
- [ ] Median trip: **10.9 minutes** and **1.54 miles**.
- [ ] **78%** of trips paid the new congestion fee.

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

- [ ] Hybrid is about **44%** lower than gasoline, and electric about **31%** lower than hybrid.
- [ ] You can explain why it's a **lower bound**: it counts only miles *with* a passenger. Empty miles (driving to pickups, cruising, repositioning) are missing from the data and will come from the simulation.

> 🤔 **Think about it:** EVs beat hybrids by only 31%, because NYC's electricity comes mostly from gas. If smart repositioning adds lots of empty miles, could an EV robotaxi fleet end up worse per trip than hybrid taxis? That is exactly what hypothesis **H3b** tests.

---

### Step 3: Read the baseline report (T3.7)

Open `reports/baseline_report.md`. It collects the numbers and charts and, most importantly, ends with **implications for later phases**: what each finding means for forecasting and simulation.

#### What to check

- [ ] Every number is labelled **Observed** or **Estimated**.
- [ ] Section 6, "What the data cannot tell us", lists empty miles, idle time, fleet size, and waiting time. You can explain why each one is missing: there are no vehicle IDs and no GPS between trips.

---

## Part B: The SUMO road network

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

#### What happens inside (read `build_network.py`)

1. **Download.** The **Overpass API** asks OpenStreetMap for all drivable roads inside the Manhattan borough boundary (OSM relation 8398124), plus turn restrictions.
   - Searching for "Manhattan" also finds towns in Kansas, Montana, and Illinois! We use the exact relation ID to be sure.
2. **Roosevelt Island is out of scope.** It is part of Manhattan, but **cars can only get there from Queens**, and it has just 0.003% of pickups. To keep the project simple, zone 202 is excluded (see the protocol change log). Its streets are still in the download, but the trimming step below removes them automatically because they can't be reached from Manhattan.
3. **netconvert** (run inside Docker) converts OSM into a SUMO network: it joins complex intersections, guesses traffic lights and sidewalks, and keeps the street names.
4. **Trimming.** Cutting the map at the borough boundary leaves bridge stubs and one-way dead ends. A car that drives in can never get out. We keep only the **largest strongly connected component**: the set of edges where *every edge can reach every other edge*. This removed 339 edges, including Roosevelt Island's streets.

> 🧠 **Strongly connected:** imagine the roads as one-way arrows. A group is "strongly connected" if you can drive from any road in it to any other road and back. The code finds it with **Kosaraju's algorithm**, a classic graph algorithm worth reading about.

#### What to check

- [ ] The output ends with `strongly connected: 12766/12766` for Manhattan, and `2661/2661` for Midtown.
- [ ] Open it in the SUMO GUI and zoom around (it appears as a window on your Windows desktop):

```bash
docker compose exec sumo sumo-gui -n /projects/manhattan/net/manhattan.net.xml
```

Find Central Park, the FDR Drive, Broadway's diagonal, and the bridges.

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

> 📖 **A bug caught by common sense:** while Roosevelt Island was still in scope, the first version calculated the drive from Midtown to the island as **3.4 km**. That seemed too short, because you have to go through Queens. Tracing the route showed it ended **on the Queensboro Bridge**, which passes *over* Roosevelt Island. The bridge's midpoint fell inside the island's zone, so it was picked as a "pickup street". Nobody can be picked up on a bridge deck! The fix was to exclude bridges and tunnels, and later also bridge approach and exit ramps (such as "Queensboro Bridge Approach"). The island has since been taken out of scope, but the lesson, and the tests guarding against it, still apply to every zone.

#### What to check

- [ ] The output says `zones: 65`, with a minimum of at least 11 edges per zone (median about 97).
- [ ] Open `results/charts/network_zone_edges.png`. Every zone's streets should be coloured inside its boundary. Highways, bridges, tunnels, and bridge ramps should be grey. Check the small zones at the edges, such as Randalls Island (east of East Harlem), Marble Hill (at the very top), and Battery Park (at the southern tip): each should have coloured streets. Roosevelt Island should not appear.

---

### Step 6: Prove the network works (Gate G2)

#### What to do

```bash
python -m src.simulation.validate_network --net midtown
python -m src.simulation.validate_network
```

#### What it tests

| Test | Why |
|---|---|
| 200 random street pairs, routed by **two different tools** (sumolib and SUMO's duarouter) | Two independent tools agreeing is strong evidence |
| **Every zone to every other zone**: 65 × 64 = 4,160 routes | No zone can be unreachable |
| Landmark routes with distances | Common-sense check of the lengths |

#### What to check

- [ ] Midtown: `50/50` routed in both tools, and `RESULT: PASS`.
- [ ] Manhattan: `200/200` in both, `4160/4160` zone pairs, and `RESULT: PASS`.
- [ ] The distances make sense. Compare with a map app if you like:

| Route | Expected |
|---|---|
| Battery Park → Inwood (the full length of Manhattan) | about 16 km |
| Midtown → Battery Park | about 6 km |
| Midtown → Marble Hill | about 13 km |

🎉 **Gate G2 passed:** the network routes reliably and every zone has streets.

---

### Step 7: Run all tests

```bash
pytest -q
```

- [ ] **35 passed.** `tests/test_phase3.py` checks the evidence labels, the emissions ordering, that all six charts exist, that the network is strongly connected, that every zone has valid pickup streets, that Roosevelt Island is out of scope, and that the bridge bug stays fixed.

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
| ☐ | Tests | 35 passed |

## Write it down (for your paper)

1. **The grid emission factor** and its exact source (eGRID2023 rev2, NYCW, 864.469 lb/MWh), plus the losses you included.
2. **Three findings about demand** that surprised you, with the chart that shows each.
3. **Why the EV advantage over hybrids is only about 31%** in NYC.
4. **How you built the road network:** the data source, why Roosevelt Island is out of scope, the strongly-connected trimming, and the validation results.
5. **The Queensboro Bridge bug.** Judges love hearing how you caught and fixed a mistake.

## Review questions

1. Why is the emissions table a *lower bound*? Which missing miles would make it higher?
2. Fleet size depends on the peak hour, not the average. Why? What would happen with a fleet sized for the average?
3. What does "strongly connected" mean, and what would go wrong in the simulation without it?
4. Why must pickup streets exclude bridges and highways? Give a real-world reason, not just "the code says so".
5. We checked routing with two different tools. Why is agreement between two independent methods stronger evidence than one?
6. The NYC grid is 98% natural gas. How would the EV-vs-hybrid result change in a city with a cleaner grid, and how could you test this in Experiment E?

## Next: Phase 4

Phase 4 trains the machine-learning models that forecast demand in each zone 30 minutes ahead. See `plan/robotaxi_project_plan.md` (Phase 4).
