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
- When a phase finishes, update the status table in `README.md`.
