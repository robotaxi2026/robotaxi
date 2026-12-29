# Phase 4 Tutorial: Forecasting Taxi Demand with Machine Learning

In this phase you train machine-learning models to answer one question:

> **How many taxi pickups will happen in each Manhattan zone during the next 30 minutes?**

Later, in Phase 5, the robotaxi dispatcher uses these forecasts to move idle cars *before* passengers appear. You will also make your project's first formal hypothesis decision: **H1**.

> **Time needed:** about 3–4 hours with reading and checks. Training takes about 3 minutes.

---

## Before you start

- Phases 2 and 3 are complete (`python -m src.data.pipeline` has run, and `pytest` passes).
- Activate the environment:

```bash
cd /mnt/c/github/robotaxi
source .venv/bin/activate
```

### The big picture

```
zone_demand_30min.parquet ──► feature_engineering.py ──► features.parquet (train / val / test)
                                                              │
                                    train_model.py ◄──────────┘  tune on val, refit on train+val
                                          │
                                          ▼
                     models/ (historical average, ridge, random forest, XGBoost)
                                          │
              evaluate_model.py ──► test metrics, H1 decision, charts
              export_forecasts.py ──► forecasts_test.parquet ──► (Phase 5 simulator)
```

---

## Step 1: Build the features (T4.1)

### What to do

```bash
python -m src.ml.feature_engineering
```

### Why: what is a "feature"?

A model can't look at a calendar or a map. It only sees numbers. **Features** are the numbers we give it to make a prediction. For each zone and each 30-minute window, we compute:

| Feature | Meaning | Why it helps |
|---|---|---|
| `lag_1` | Pickups in the previous 30 minutes | Demand changes smoothly; the recent past is the best clue |
| `lag_2` | Pickups 60 minutes ago | Shows whether demand is rising or falling |
| `lag_48` | Same time **yesterday** | Daily rhythm |
| `lag_336` | Same time **last week** | Weekly rhythm (a Friday looks like last Friday) |
| `roll_mean_3/6/48` | Average of the last 1.5 h / 3 h / 24 h | Smooths out random noise |
| `dropoffs_lag_1` | Drop-offs in the previous 30 minutes | People who arrive often leave again |
| `hour`, `slot`, `dow` | Hour, half-hour of day, day of week | Time patterns |
| `is_weekend`, `is_holiday` | Weekend or holiday flags | Different behaviour on days off |
| `zone`, `zone_mean_train` | Which zone, and its average demand | Midtown is always busier than Inwood |

(48 windows = 24 hours; 336 windows = 7 days.)

### The most important rule: no peeking at the future

To predict window *t*, a feature may only use data from **before** *t*. If a feature accidentally included the demand we are trying to predict, the model would look brilliant in testing and fail in real life. This mistake is called **data leakage**, and it is one of the most common errors in machine learning.

That's why every rolling mean is computed on a series **shifted by one window** (`.shift(1)`): the average of "the last 3 windows" never includes window *t* itself.

The first 7 days are dropped because `lag_336` (one week ago) doesn't exist for them.

### What to check

- [ ] The output says **246,480 rows** (65 zones × 3,792 windows) and **15 features**.
- [ ] The splits:
  - train **12 Jan – 28 Feb**;
  - validation **1–7 Mar**;
  - test **8–31 Mar**.

---

## Step 2: Prove there is no leakage (T4.1, T4.2)

### What to do

```bash
pytest -q tests/test_ml.py
```

### How the leakage test works

The test picks **50 random rows**. For each one, it goes back to the raw demand table, takes only the data **strictly before** that row's time window, and recomputes every feature by hand. Every value must match exactly.

It also checks that:
- `zone_mean_train` was computed from the training period only;
- no date appears in two splits, and train < validation < test in time.

### Why split by time, not randomly?

If you shuffled rows randomly, the model could train on Friday 3 pm and be "tested" on Friday 2:30 pm. It would effectively see the answer. In real life you only ever know the past, so the test set must be **later** than everything the model learned from.

### What to check

- [ ] All tests pass. The two forecast-file tests are skipped until Step 5.

---

## Step 3: Train and tune four models (T4.3)

### What to do

```bash
python -m src.ml.train_model
```

This takes about **3 minutes**.

### The four models, from simple to complex

| Model | Idea |
|---|---|
| **A. Historical average** | "Predict the average for this zone at this time on this weekday." No learning, just a lookup table. **This is the baseline to beat.** |
| **B. Ridge regression** | A straight-line (linear) combination of the features |
| **C. Random Forest** | Hundreds of decision trees, each voting; captures non-linear patterns |
| **D. XGBoost** | Trees built one after another, each fixing the previous ones' mistakes ("gradient boosting") |

### Tuning with the validation set

Each model has settings (**hyperparameters**) such as tree depth or learning rate. We try several, train on the **training** data, and score each on the **validation** week. The best setting wins. Then we **refit** the winner on train + validation, so the final model has seen everything up to 7 March and nothing after.

**The test set is never used for any of this.** It is kept sealed until Step 4.

### What you should see (validation MAE)

| Model | Best validation MAE |
|---|---:|
| Historical average | 6.357 |
| Ridge | 6.155 |
| Random Forest | 5.666 |
| **XGBoost** (depth 6, learning rate 0.03, **Poisson**, 2,204 trees) | **5.294** |

> **MAE (mean absolute error)** is the average size of the mistake. An MAE of 5.3 means the forecast is off by about 5 pickups per zone per half-hour on average.

> 💡 **A finding worth noting:** XGBoost was tried with two "objectives". The default assumes errors are normally distributed; **Poisson** is designed for **counts** (0, 1, 2, …), which is exactly what pickups are. Poisson won in **all 6** settings tried. Choosing a method that matches the nature of the data matters.

### What to check

- [ ] `results/tables/model_tuning.csv` lists all 20 tried configurations.
- [ ] `models/` contains `demand_xgb.json`, `historical_average.parquet`, `ridge.joblib`, `random_forest.joblib`, and `model_meta.json`.

---

## Step 4: Evaluate on the test set and decide H1 (T4.4, T4.5)

### What to do

```bash
python -m src.ml.evaluate_model
echo "exit code: $?"          # must be 0
```

### Results on the 24 unseen test days

| Model | MAE | RMSE | R² |
|---|---:|---:|---:|
| Historical average | 6.372 | 12.229 | 0.929 |
| Ridge | 6.123 | 10.995 | 0.942 |
| Random Forest | 5.611 | 10.417 | 0.948 |
| **XGBoost** | **5.313** | **10.102** | **0.951** |

- **MAE:** average error. Lower is better, and it's the main metric.
- **RMSE:** like MAE, but punishes big misses more.
- **R²:** share of the variation explained, where 1.0 is perfect. It looks high here because zones differ so much from each other. Treat it as supplementary.

### The hypothesis decision

> **H1:** XGBoost's test MAE is at least 10% lower than the historical average's.

(6.372 − 5.313) ÷ 6.372 = **16.6%** reduction → **H1 is SUPPORTED** (`results/tables/h1_decision.csv`).

Also notice that the test MAE (5.31) is almost the same as the validation MAE (5.29). That means our tuning didn't just get lucky on the validation week.

### What to check: the charts

| Chart | What you should see |
|---|---|
| `ml_1_pred_vs_actual` | The orange forecast follows the blue actual line closely for Midtown (busy), East Village (nightlife peaks on Fri/Sat nights), and East Harlem North (small and noisy) |
| `ml_2_prediction_heatmap` | The actual and forecast heatmaps look almost identical |
| `ml_3_feature_importance` | "Demand 30 min ago" is by far the most important, then "same time last week" |
| `ml_4_mae_by_segment` | XGBoost beats the baseline in **every** segment; the biggest gains (about 20%) are in the PM peak and evening |

> 🔍 **Look closely at chart 1:** around 03:00 on Sunday 16 March, East Village demand drops suddenly. The forecast drops **one step later**. Because "demand 30 min ago" is the model's strongest clue, it is always slightly behind sudden changes. This is a real **limitation**; write it in your paper. Experiment A in Phase 6 tests how much forecast errors hurt the robotaxi fleet.

### What is SHAP?

**SHAP** values measure how much each feature pushed a single prediction up or down. Averaging their absolute size over many predictions gives a fair ranking of importance. With the Poisson model the values are on a **log scale**, so compare them with each other, not as numbers of pickups.

> 📖 **A lesson from building this:** the first version converted the log-scale SHAP values into "pickups" with a shortcut that was only approximately right, and labelled the axis as exact. We changed it to show the true values with an honest label. **Never let a chart claim more precision than the method gives.**

### What to check

- [ ] Exit code 0.
- [ ] `h1_decision.csv` says **SUPPORTED** with **16.62%**.
- [ ] You opened all four charts and can explain each title.

---

## Step 5: Export forecasts for the simulator (T4.6)

### What to do

```bash
python -m src.ml.export_forecasts
pytest -q
```

### What it creates

`data/processed/forecasts_test.parquet` has **74,880 rows**, one per zone per half-hour from 8 to 31 March. The columns are `forecast_xgboost` and `forecast_historical_average`.

**Two design choices to understand:**
1. **No actual demand in this file.** The simulator should only see what a real dispatcher would know: the forecast. Leaving the true counts out makes cheating impossible, and a test enforces it.
2. **Forecasts are for full demand.** The simulation replays a 10% sample of trips, so the simulator must multiply forecasts by 0.10.

### What to check

- [ ] The output says **74,880 rows (65 zones × 1,152 windows)**.
- [ ] `pytest -q` shows **41 passed**.

---

## Step 6: Prove reproducibility

Run training, evaluation, and export again, and confirm you get the **identical** numbers:

```bash
cp results/tables/model_comparison.csv /tmp/before.csv
python -m src.ml.train_model && python -m src.ml.evaluate_model && python -m src.ml.export_forecasts
diff /tmp/before.csv results/tables/model_comparison.csv && echo "IDENTICAL"
```

- [ ] Prints `IDENTICAL`. All random choices use the `seed` from the config, so anyone can reproduce your results.

🎉 **Gate G3 passed:** XGBoost is the best model and H1 is supported.

---

## Phase 4 summary checklist

| ✔ | Item | Expected result |
|---|---|---|
| ☐ | Features | 246,480 rows, 15 features |
| ☐ | Leakage tests | 50 hand-recomputed rows match; splits don't overlap |
| ☐ | Training | XGBoost best on validation (5.294), Poisson objective |
| ☐ | Test evaluation | XGBoost MAE 5.313 vs historical average 6.372 |
| ☐ | H1 | **SUPPORTED**: 16.6% reduction |
| ☐ | Charts | Four charts opened and understood |
| ☐ | Forecast export | 74,880 rows, no actual demand inside |
| ☐ | Reproducibility | Retrain gives identical results |
| ☐ | Tests | 41 passed |

## Write it down (for your paper)

1. **The features** you used and why each one helps. Include the table from Step 1.
2. **How you prevented leakage:** the shift, the chronological split, the train-only zone mean, and the hand-recomputation test.
3. **The model comparison table** and the **H1 decision** with the exact numbers.
4. **The segment results:** where XGBoost helps most (evening and PM peak) and least (night, low-demand zones).
5. **The one-step-lag limitation** seen in chart 1.
6. **Why Poisson** suits count data better.

## Review questions

1. Why would a random train/test split give misleadingly good results for this problem?
2. `lag_1` is the most important feature. What does that tell you about how taxi demand behaves?
3. XGBoost improves most in the evening and least at night. Why might night-time demand be harder to improve on?
4. Why do we refit the final model on train + validation before predicting the test period?
5. The forecast file deliberately excludes actual demand. What could go wrong in Phase 5 if it were included?
6. R² is 0.93 even for the simple historical average. Why is R² a less useful metric than MAE here?

## Next: Phase 5

Phase 5 builds the robotaxi simulation in SUMO: generating passengers from real trips, creating the taxi fleet, and writing the reactive and predictive dispatchers that use these forecasts. See `plan/robotaxi_project_plan.md` (Phase 5).
