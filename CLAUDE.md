# CLAUDE.md

High-school science research project: does ML demand forecasting plus predictive repositioning let a robotaxi fleet serve Manhattan taxi demand with fewer vehicles and less CO₂? Uses NYC TLC 2025 yellow-taxi data, XGBoost forecasting, and a SUMO simulation driven over TraCI.

## Source-of-truth documents

- `plan/robotaxi_project_plan.md` is the executable plan, organized into phases with task IDs (T2.3, T5.7, …), outputs, and acceptance checks. Work task by task, and a task is done only when its acceptance check passes. Gates (G1–G4) are go/no-go decision points.
- `reports/research_protocol.md` is the pre-registered hypotheses (H1–H3b), scenarios S0–S4, service targets, metrics, and stats plan. **Do not change these silently.** Any change goes in the protocol change log (§9) with a reason.
- `config/experiment_config.yaml` holds all parameters. Scripts read from it. Never hard-code dates, thresholds, fleet sizes, or energy factors.
- `plan/robotaxi_project_plan.draft.md` is the original draft, kept for reference only.

## Architecture

- **SUMO runs in Docker** (the `sumo` Compose service, SUMO 1.29). Do not install SUMO on the host.
- **Python runs on the host** in `.venv`: data processing, ML, and the TraCI controller. Use `.venv/bin/python`.
- `sumo_projects/` on the host is `/projects` in the container. SUMO command-line paths must be container paths. Use `src/simulation/sumo_server.py` (`to_container_path`, `start_sumo`).
- TraCI ports 8813–8836 are forwarded, one per parallel run.
- The dispatch logic in `src/dispatch/` is **pure Python with no TraCI calls**, so it can be unit-tested with mock state. Only `src/simulation/` touches TraCI.

## Commands

```bash
docker compose up -d                              # start SUMO container
.venv/bin/python -m src.data.pipeline             # Phase 2 data pipeline (idempotent; --force rebuilds)
.venv/bin/python -m src.analysis.baseline          # Phase 3 baseline metrics + charts
.venv/bin/python -m src.simulation.build_network   # SUMO networks (OSM -> netconvert in Docker -> SCC trim)
.venv/bin/python -m src.simulation.zone_edges      # zone -> pickup/drop-off edges
.venv/bin/python -m src.simulation.validate_network  # routing acceptance checks
.venv/bin/python -m src.ml.feature_engineering     # Phase 4 features + split
.venv/bin/python -m src.ml.train_model             # tune + train (~3 min, 16 threads)
.venv/bin/python -m src.ml.evaluate_model          # test metrics, H1, ml_* charts
.venv/bin/python -m src.ml.export_forecasts        # data/processed/forecasts_test.parquet
.venv/bin/python -m src.simulation.calibrate_speed # T5.4 speed factors -> config
.venv/bin/python -m src.simulation.fit_eta         # T5.4 dispatcher ETA correction (validation day) -> config
.venv/bin/python -m src.run_experiments pilot      # T5.6 pilot batch (parallel, cached)
.venv/bin/python -m src.dispatch.fleet_optimizer S2 S3 --days pilot   # T5.8 F_min
.venv/bin/python -m src.simulation.validate_dispatch --fleet 350      # T5.3 / T5.7 checks
.venv/bin/python -m src.simulation.sumo_controller --gui              # watch one short run (7-8 h, pilot day) in sumo-gui
.venv/bin/python -m pytest -q                     # tests
.venv/bin/python -m src.simulation.smoke_taxi     # SUMO/TraCI end-to-end check
docker compose exec -T sumo <cmd>                 # run SUMO tools (netconvert, duarouter, ...)
# SUMO Python tools inside container: PYTHONPATH=$SUMO_HOME/tools python3 $SUMO_HOME/tools/<tool>.py
```

Run modules with `python -m src.<pkg>.<module>` from the repo root.

## Gotchas

- **Docker port proxy race:** the host accepts a TCP connection before SUMO is listening inside the container, then drops it. Always connect through `start_sumo()`, which retries until a `getVersion()` handshake succeeds.
- **Orphaned SUMO servers:** a SUMO server waiting for a client ignores SIGTERM. After a crashed controller, call `sumo_server.stop_all_sumo()` (`pkill -9 -x sumo` in the container). Only kill SUMO processes this session started.
- **Container Python is broken for data work** (numpy 2 vs pandas). Do not run pandas or ML code in the container.
- **`traci`/`sumolib` must match the container's SUMO version** (currently 1.29.0). If the image updates, re-pin them.
- Never enable `--fcd-output` on full Manhattan runs, because the output is huge.
- The networks are trimmed to one strongly connected component. Keep it that way after any rebuild (`largest_scc_edges`), or taxis get trapped on one-way stubs.
- Pickup edges exclude bridges and tunnels (OSM tags imported via `--osm.extra-attributes bridge,tunnel`) and bridge approach/exit ramps (by name, `is_bridge_ramp`). Without this, bridge decks get mapped to zones they pass over.
- **Scope: 65 Manhattan zones.** Roosevelt Island (202) is excluded along with 103–105, 264, and 265 (`data.exclude_zones`). No Queens streets are downloaded; Roosevelt Island's streets are dropped by the strongly-connected trimming.
- When running scripts through a pipe, check the exit code. A traceback can be hidden by `| tail`.
- **Forecasts are for full demand.** `forecasts_test.parquet` must be scaled by `simulation.demand_sample_frac` in the simulator. It deliberately has no actual-demand column, so don't add one. Perfect-forecast experiments read `zone_demand_30min.parquet`.
- The XGBoost model uses `count:poisson`, so its SHAP values (`pred_contribs`) are in log(expected pickups). Don't present them as pickups.
- `models/random_forest.joblib` is about 129 MB and gitignored; `train_model` rebuilds it.
- **Simulation runs (Phase 5):**
  - One run = `RunSpec` → `run_simulation(spec, port)`. Batches go through `run_batch` (cached by `run_id` in `results/experiments/*.json`). Change code that affects results → archive or delete the stale JSONs, or the cache silently reuses them.
  - Scripts that call `run_batch` must have an `if __name__ == "__main__":` guard (spawned workers re-import the main module).
  - `max_parallel: 6` is RAM-bound (about 1–1.5 GB per run; other containers use part of the 24 GB). A full day takes 20–50 min with 6 in parallel; small fleets are slowest.
- **SUMO taxi pitfalls found in Phase 5:**
  - SUMO's `stop` idle mode cannot be repositioned (it re-parks every step). The controller parks robotaxis itself (`park`/`unpark`), and SUMO runs `randomCircling`.
  - Lane 0 is often a sidewalk (`--sidewalks.guess`). Stops must use the rightmost lane that allows taxis (`stop_lane`).
  - SUMO's taxi device ends service 8 h after start by default (`device.taxi.end`), removing cruising taxis. The vType sets it to 1e7. The controller raises if any taxi disappears.
  - `vehicle.getDistance` returns −2³⁰ (invalid) while teleporting. The ledger skips negative readings.
  - `findRoute` travel times underestimate real pickup times. ETAs are multiplied by `sumo.eta_correction` (fitted on a validation day, never a test day).
  - Opening a run's `run.sumocfg` directly in sumo-gui shows no service: `dispatch-algorithm traci` means only the Python controller dispatches (and cancels). Use `sumo_controller --gui`, which tags the run `gui` so it never mixes with result runs. Riders are drawn inside the vehicle, not as separate people.
  - Battery: use net energy = `totalEnergyConsumed − totalEnergyRegenerated` from tripinfo.

## Research rules (important)

- **No data leakage.** Lag and rolling features use `.shift(1)` per zone. The split is chronological: train ≤ 2025-02-28, validation ≤ 2025-03-07, test 2025-03-08 to 03-31. **SUMO simulations run only on test days.**
- **Evidence labels.** Every reported number is tagged **Observed** (taken directly from TLC records), **Estimated** (calculated from observed data plus assumptions), or **Simulated** (produced by SUMO runs). TLC data has no vehicle IDs or GPS, so empty miles and idle time are never "observed".
- **No fabricated numbers.** Example values in docs must be clearly marked as illustrative. Results tables contain only real outputs.
- **Cleaning is logged.** Every filtering rule records how many rows it removed (`results/tables/cleaning_log.csv`).
- **Determinism.** Use `seed` from the config for sampling, edge selection, and model training.
- **Student authorship.** This is a student's science project. The literature review and paper prose must be written by the student. Help with scaffolding, code, analysis, and feedback, but flag citations as needing verification and don't present generated prose as final.

## Conventions

- Python 3.12, pandas and pyarrow, Parquet for intermediate data, CSV for small result tables.
- Large or regenerable outputs are not in git: `data/raw`, `data/processed`, `sumo_projects/manhattan/runs`, `results/experiments`.
- Each pipeline script is idempotent: it skips work whose outputs already exist unless forced.
- Tests go in `tests/`, and every task's acceptance check should be a pytest where practical.

## End-of-phase documentation (required)

When a phase is finished, before reporting it done, do all of the following (N = phase number):

1. **Chat history → `plan/chat-history-pN.md`.** A chronological record of the phase's session:
   - each user request;
   - what was done (files created or changed, commands run);
   - problems found and how they were fixed;
   - decisions and their reasons;
   - key numbers, exact, copied from real outputs.

   End with the state at the end of the phase and the open items. Follow the format of `plan/chat-history-p3.md`. (Phases 1–2 and the planning sessions are in `plan/history.md`.)
2. **Tutorial → `docs/tutorial-pN.md`.** A step-by-step tutorial for the student. For each task:
   - **What to do:** the exact commands.
   - **Why:** the concept behind it.
   - **What to check:** a checklist with the expected numbers from the real run.

   Include the lessons learned from bugs found during the phase, a summary checklist, a "write it down for your paper" list, and review questions. Follow the format of `docs/tutorial-p2.md` and `docs/tutorial-p3.md`.
3. **Status updates:**
   - In `plan/robotaxi_project_plan.md`, add "**Done:** …" with results to each finished task, and mark the gate.
   - In `README.md`, update the phase status table and the commands.
   - In this file, add new commands and gotchas.
   - Add a short summary entry to `plan/history.md`.

Only use numbers that came from actual runs. Re-check derived claims (percentages, ratios) before writing them.
