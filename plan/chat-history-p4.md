# Chat History: Phase 4 (Demand Forecasting)

A chronological record of the Phase 4 working session: what was asked, what was done, the problems found, and the decisions made. Tool output is summarized; key numbers are exact.

Previous phases: `plan/history.md` (planning, Phases 1–2) and `plan/chat-history-p3.md` (Phase 3 and the 65-zone re-scope).

---

## Request 1: "now work on phase 4"

### 1.1 Feature engineering and split (T4.1, T4.2): `src/ml/feature_engineering.py`

**Target:** pickups in zone *z* during 30-minute window *t*.

**Features:** 15 in total, all using only information available at the start of window *t*.

| Group | Features |
|---|---|
| Calendar | `hour`, `slot` (half-hour of day 0–47, **added**: finer than hour), `dow`, `is_weekend` (weekends and holidays), `is_holiday` (MLK Day 2025-01-20, Presidents' Day 2025-02-17) |
| Lags | `lag_1`, `lag_2`, `lag_48` (same time yesterday), `lag_336` (same time last week) |
| Rolling means | `roll_mean_3`, `roll_mean_6`, `roll_mean_48`, computed per zone on a series **shifted by one window first** |
| Added | `dropoffs_lag_1` (drop-offs in the previous window) and `zone_mean_train` (the zone's mean over the **train split only**) |
| Zone | `zone`: categorical in XGBoost, one-hot in Ridge |

**Rows:** the first 7 days (5–11 Jan, where `lag_336` is missing) are dropped, leaving **246,480 rows** (65 zones × 3,792 windows).

| Split | Dates | Rows |
|---|---|---:|
| Train | 12 Jan – 28 Feb | 149,760 |
| Validation | 1 – 7 Mar | 21,840 |
| Test | 8 – 31 Mar | 74,880 |

**Leakage tests** (`tests/test_ml.py`):
- For 50 random rows, every lag, rolling mean, and drop-off feature was recomputed by hand from raw demand strictly before *t*. **All match.**
- `zone_mean_train` equals the train-only mean.
- No date appears in more than one split.

### 1.2 Model training (T4.3): `src/ml/train_model.py`

**Procedure:** tune each model family on train → validation MAE. Then **refit the chosen configuration on train + validation** (XGBoost uses its early-stopped tree count) and save it. The test split is never touched during training.

**Validation MAE** (pickups per 30 minutes):

| Model | Configurations tried | Best | Validation MAE |
|---|---|---|---:|
| A. Historical average (zone × dow × slot) | — | — | 6.357 |
| B. Ridge (one-hot zone/slot/dow plus scaled numerics) | α ∈ {0.1, 1, 10, 100} | α = 100 | 6.155 |
| C. Random Forest (200 trees, min leaf 5, max_features 0.5) | depth ∈ {12, 20, None} | None | 5.666 |
| D. XGBoost (hist, categorical zone, subsample 0.8, early stopping 100) | depth {4, 6, 8} × learning rate {0.03, 0.1} × objective {squared error, Poisson} | depth 6, lr 0.03, **count:poisson**, 2,204 trees | **5.294** |

- **Finding:** the Poisson objective beat squared error in **all 6** depth and learning-rate pairs. Demand is a count, so this is expected.
- Training took about 3 minutes on 16 threads.
- **Files:** `models/demand_xgb.json` (18 MB), `historical_average.parquet`, `ridge.joblib`, `random_forest.joblib` (129 MB, now **gitignored**), `model_meta.json`, and `results/tables/model_tuning.csv`.

### 1.3 Evaluation and H1 (T4.4): `src/ml/evaluate_model.py`

**Test-split results** (8–31 March, never used for fitting or tuning; metrics are on full demand):

| Model | MAE | RMSE | R² | WAPE |
|---|---:|---:|---:|---:|
| Historical average | 6.372 | 12.229 | 0.929 | 19.1% |
| Ridge | 6.123 | 10.995 | 0.942 | 18.4% |
| Random Forest | 5.611 | 10.417 | 0.948 | 16.9% |
| **XGBoost** | **5.313** | **10.102** | **0.951** | **16.0%** |

- **H1 SUPPORTED:** XGBoost's MAE is **16.6%** lower than the historical average's (threshold 10%). Recorded in `results/tables/h1_decision.csv`.
- Test MAE (5.31) is close to validation MAE (5.29), so tuning did not overfit the validation week.

**By segment** (MAE, historical average → XGBoost, with the reduction):

| Segment | Historical average | XGBoost | Reduction |
|---|---:|---:|---:|
| Night (00–06) | 3.404 | 2.995 | 12.0% |
| AM peak (07–10) | 5.082 | 4.517 | 11.1% |
| Midday (10–16) | 6.461 | 5.425 | 16.0% |
| PM peak (16–20) | 8.742 | 7.000 | 19.9% |
| Evening (20–24) | 10.229 | 8.240 | 19.4% |
| Weekday | 6.010 | 5.006 | 16.7% |
| Weekend/holiday | 7.096 | 5.928 | 16.5% |
| High-demand zones (top 25%) | 12.090 | 9.926 | 17.9% |
| Low-demand zones (bottom 25%) | 1.484 | 1.320 | 11.1% |

XGBoost wins **every** segment. The gains are largest in the PM peak and evening, which is when fleet capacity is tightest.

### 1.4 Charts (T4.5) and problems found

**Charts produced:**
1. `ml_1_pred_vs_actual`: one test week for Midtown Center (MAE 10.5), East Village (10.0), and East Harlem North (2.8).
2. `ml_2_prediction_heatmap`: actual vs forecast, zone × hour, on the same colour scale.
3. `ml_3_feature_importance`: exact TreeSHAP via XGBoost's `pred_contribs`.
4. `ml_4_mae_by_segment`.

**SHAP ranking** (mean |SHAP|, log scale):

| Feature | Mean \|SHAP\| |
|---|---:|
| `lag_1` | 0.717 |
| `lag_336` | 0.435 |
| `zone` | 0.164 |
| `slot` | 0.126 |
| `lag_2` | 0.125 |
| `dropoffs_lag_1` | 0.122 |
| `roll_mean_3` | 0.122 |
| … | |
| `is_holiday` | 0.002 |

Recent demand and the same time last week dominate.

**Problems found and fixed:**

| Problem | Fix |
|---|---|
| **SHAP units:** with the Poisson objective, SHAP values are additive in log(expected pickups). The first version multiplied them by the mean prediction to show "pickups", which is only an approximation | Show the exact log-scale values and label the axis accordingly |
| Chart 1's subtitle labelled the forecast "Simulated", a label reserved for SUMO outputs | Now says "model forecast vs Observed demand" |
| Heatmap colour bar overlapped the right panel | Explicit axes layout |
| Importance subtitle was cut off | Shortened |

**Limitation seen in chart 1:** when demand changes abruptly (East Village around 03:00 on Sunday 16 March), the forecast reacts one window late, because `lag_1` is its strongest input. Note this in the paper. It is also a reason to test forecast error in Experiment A.

### 1.5 Forecast export (T4.6): `src/ml/export_forecasts.py`

- **File:** `data/processed/forecasts_test.parquet`, **74,880 rows** (65 zones × 1,152 windows, 2025-03-08 00:00 to 03-31 23:30).
- **Columns:** `forecast_xgboost` and `forecast_historical_average`.
- **No NaNs, no negative values.**
- **Decision: actual demand is deliberately not included**, so the simulator cannot peek at the future. A test enforces this. Experiment A's perfect forecast reads actual counts separately.
- The forecasts are for **full** demand. The simulator must scale them by `demand_sample_frac` (0.10).

### 1.6 Reproducibility and gate

- Retrained everything from scratch: `model_comparison.csv` and the forecasts are **identical** to the first run. The fixed seed works.
- **41 tests pass**: config, data, emissions, Phase 3, and 6 new ML tests.
- **Gate G3: passed.** XGBoost is the best model and H1 is supported.

### 1.7 End-of-phase documentation (CLAUDE.md rule)

- This file; `docs/tutorial-p4.md`.
- Plan: T4.1–T4.6 "Done" notes and G3 passed.
- README: status table and commands.
- CLAUDE.md: commands and gotchas (Poisson SHAP scale, forecasts are full demand, no actuals in the forecast file).
- A `plan/history.md` entry.

## State at end of Phase 4

- **Phases 1–4 are done.** Next is Phase 5: the SUMO robotaxi simulation and dispatch.
- **Open items:**
  - `split.sim_days` and `simulation.fleet_sizes` are TBD (pilot run, T5.6).
  - The literature review still needs the student's verification and rewrite.
