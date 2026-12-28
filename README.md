# Can Fewer Robotaxis Serve the Same Demand?

**Predictive Demand Forecasting and Fleet Optimization for Sustainable Robotaxi Transportation: A Data-Driven Simulation Study of Manhattan**

This research project tests whether machine-learning demand forecasting and predictive vehicle repositioning let a fleet of electric robotaxis serve Manhattan's taxi demand with **fewer vehicles, fewer empty miles, and lower CO₂ emissions** than a conventional, reactive taxi fleet, without making service worse.

## Approach

1. **Data:** NYC TLC yellow taxi trips for January–March 2025 (starting 5 Jan 2025, when congestion pricing began), restricted to Manhattan taxi zones.
2. **Forecasting:** predict 30-minute pickup demand in each zone (historical average, Ridge, Random Forest, and XGBoost).
3. **Simulation:** replay real trip requests in **SUMO** on an OpenStreetMap road network of Manhattan. A Python controller dispatches and repositions taxis through **TraCI** using SUMO's taxi device.
4. **Experiments:** compare five scenarios on identical demand, each isolating one effect:

| Scenario | Dispatch | Vehicle | Effect isolated |
|---|---|---|---|
| S0 Conventional taxi | Reactive, cruises when idle | Gasoline (plus hybrid estimate) | Baseline |
| S1 Electric taxi | Reactive, cruises when idle | EV | Electrification |
| S2 Electric robotaxi | Reactive, parks when idle | EV | Autonomous idle behaviour |
| S3 Predictive robotaxi | ML-predictive repositioning | EV | Predictive dispatch |
| S4 Optimized robotaxi | Predictive, minimum fleet | EV | Fleet reduction |

The research protocol in `reports/research_protocol.md` has the full hypotheses, metrics, and service targets. The task-by-task plan is in `plan/robotaxi_project_plan.md`.

## Project status

| Phase | Status |
|---|---|
| 1. Research foundation (protocol, literature, environment, SUMO smoke test) | ✅ Done |
| 2. Data pipeline (2025 TLC data → 8.7M cleaned Manhattan trips, demand grid, travel-time matrix) | ✅ Done |
| 3. Baseline analysis and SUMO Manhattan network | ⏳ Next |
| 4. Demand forecasting | ☐ |
| 5. SUMO robotaxi simulation and dispatch | ☐ |
| 6. Experiments | ☐ |
| 7. Reporting | ☐ |

## Setup

Requirements: Windows 11 with WSL2 (or Linux), Docker with Compose, and Python 3.12.

```bash
# 1. Start SUMO (runs in Docker; TraCI ports 8813-8836 are forwarded to the host)
docker compose up -d

# 2. Python environment (runs on the host)
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. Check that everything works
python -m src.data.pipeline               # download + build all processed data (~1 min after download)
pytest -q                                  # config and data tests
python -m src.simulation.smoke_taxi        # SUMO taxi smoke test: all checks should PASS
```

More about SUMO, including the GUI through WSLg, is in `docs/sumo-setup.md`. To open the smoke-test scenario in the GUI:

```bash
docker compose exec sumo sumo-gui -c /projects/taxi_hello/taxi.sumocfg
```

## How it fits together

```
NYC TLC trips ──> src/data ──> cleaned trips, zone demand, travel-time matrix
                                   │
                                   ├──> src/ml ──> demand forecasts
                                   │
                                   └──> src/simulation ──> SUMO scenario files (sumo_projects/)
                                                              │
         host: Python controller (src/simulation, src/dispatch) ◄── TraCI ──► SUMO (Docker)
                                                              │
                                        src/metrics ──> results/ (tables, charts)
```

- **SUMO runs in the `sumo` Docker container.** The `sumo_projects/` directory is mounted there as `/projects`.
- **Data processing, machine learning, and the dispatch controller run on the host** in `.venv`. The host `traci` and `sumolib` packages are pinned to the container's SUMO version (1.29).
- **All parameters live in `config/experiment_config.yaml`**, including dates, cleaning thresholds, fleet sizes, service targets, and energy factors.

## Repository layout

```
config/            experiment_config.yaml (single source of truth for parameters)
data/              raw/ and processed/ (not in git; rebuilt by the pipeline)
docs/              environment setup notes (SUMO, Docker)
models/            trained forecasting models
notebooks/         exploration and results analysis
plan/              project plan (draft and executable versions)
reports/           research protocol, literature review, baseline report, paper
results/           experiments/ (per-run JSON), charts/, tables/
src/
  data/            download, cleaning, aggregation, travel-time matrix
  ml/              features, training, evaluation
  dispatch/        reactive and predictive dispatch (pure Python, unit-tested)
  simulation/      SUMO scenario generation and TraCI controller
  metrics/         performance, energy, and emissions
sumo_projects/     SUMO networks and scenarios (mounted into the container)
tests/             pytest suite
```

## Data sources

- NYC TLC Trip Record Data: https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page
- NYC taxi zones: https://www.nyc.gov/site/tlc/about/taxi-zone-maps.page
- OpenStreetMap: https://www.openstreetmap.org/
- EPA eGRID (grid emission factors): https://www.epa.gov/egrid
- SUMO: https://eclipse.dev/sumo/
