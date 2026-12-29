> **Note:** this is the detailed, beginner-friendly companion to [`tutorial-p4.md`](tutorial-p4.md). It has the same steps, commands, and checklists, with much more explanation.

# Phase 4 Tutorial (Detailed): Forecasting Taxi Demand with Machine Learning

In this phase you teach a computer to answer one question:

> **How many taxi pickups will happen in each Manhattan zone during the next 30 minutes?**

Why this matters for the project: in Phase 5, the robotaxi dispatcher uses these forecasts to send idle cars to busy zones *before* passengers ask for a ride. If the forecasts are poor, the cars go to the wrong places and predictive dispatch cannot beat reactive dispatch. So Phase 4 is the foundation of hypotheses H2 and H3a. Phase 4 also makes your project's first formal hypothesis decision, **H1**.

You don't need a background in machine learning to follow this guide. Every new word is explained the first time it appears, and the [glossary](#glossary) at the end collects all of them.

> **Time needed:** about 4–6 hours if you read everything, open the code, and try the exercises. The computer work is short: training takes about 3 minutes, and everything else takes a few seconds.

### How to read this guide

Each step has the same parts:

| Part | What it gives you |
|---|---|
| **What to do** | The exact commands to type |
| **Background** boxes | The idea behind the step, in plain words |
| **What the code does** | A walk through the real code, with `file:function` pointers so you can open it |
| **Illustrative example** | A tiny made-up example to make the idea concrete. ⚠️ These are **illustrative, not real results**, and are always labelled that way |
| **What can go wrong** | Symptoms and what they mean |
| **What to check** | A checklist with the numbers from the real run |
| **Try it yourself** | Optional mini-exercises using files that really exist |

Numbers that are **not** marked "illustrative" come from the real Phase 4 run (`results/tables/`, `plan/chat-history-p4.md`) or from reading the real output files.

---

## Before you start

- Phases 2 and 3 are complete (`python -m src.data.pipeline` has run, and `pytest` passes).
- Activate the environment:

```bash
cd /mnt/c/github/robotaxi
source .venv/bin/activate
```

**Check:** your prompt starts with `(.venv)`. Every `python` command below assumes this. (If you prefer, write `.venv/bin/python` instead of `python`.)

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

In words:

1. **Start** with the table Phase 2 built: `data/processed/zone_demand_30min.parquet`. It has one row per zone per 30-minute window, with the number of `pickups` and `dropoffs`. It covers 5 Jan – 31 Mar 2025 (268,320 rows = 65 zones × 4,128 windows).
2. **Build features**: extra columns that describe each row's recent past and its time of day.
3. **Train** four models of increasing complexity and pick the best settings for each.
4. **Evaluate** the models on days they have never seen, and decide H1.
5. **Export** the forecasts into a file that the Phase 5 simulator will read.

> **Background: what is machine learning here, really?**
> Forget robots. In this project, machine learning means **finding a formula that turns known numbers into a good guess of an unknown number**, by looking at many past examples. You give the computer thousands of past rows where you know both the clues and the answer, and it searches for a rule that gets the answers right as often as possible. Then you use that rule on new rows where you know only the clues.
>
> - The **clues** are called **features** (or inputs).
> - The **answer** is called the **target** (or label). Here the target is `pickups`: how many trips started in zone *z* during window *t*.
> - The learned rule is called the **model**.
> - Using the model on new rows is called **predicting** or **forecasting**.
>
> This kind of learning, where every training example has a known answer, is called **supervised learning**. Because the answer is a number (not a category like "busy"/"quiet"), it is a **regression** problem.

---

## Step 1: Build the features (T4.1)

### What to do

```bash
python -m src.ml.feature_engineering
```

(If `features.parquet` already exists the script prints `skip` and does nothing. Add `--force` to rebuild it. This "skip unless forced" behaviour is a project rule: every pipeline script is **idempotent**, meaning running it twice gives the same result as running it once.)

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

That is **15 features** in total. Let's go through the families one at a time.

> **Background: lag features.**
> A **lag** is simply "the value of the target some number of steps ago". `lag_1` is the value 1 step (30 min) ago, `lag_48` is 48 steps (24 h) ago, and `lag_336` is 336 steps (7 days × 48) ago. Lags let a model use the past to predict the future, which is the core idea of **time-series forecasting**.

> **Background: rolling means.**
> A **rolling mean** (also "moving average") is the average of the last *k* values, recalculated at every step as the window "rolls" forward. One window can be noisy (a concert lets out, a rainstorm starts). Averaging over 3, 6, or 48 windows smooths that noise and shows the underlying level.

> **Background: calendar features.**
> `hour` is 0–23. `slot` is the half-hour of the day, 0–47 (so 07:30 is slot 15). `dow` is the day of the week, with Monday = 0 and Sunday = 6. `is_holiday` is 1 on MLK Day (20 Jan 2025) and Presidents' Day (17 Feb 2025), taken from `forecast.holidays` in the config. `is_weekend` is 1 on Saturdays, Sundays, **and** holidays, because holidays behave like days off.

> **Background: zone features.**
> `zone` is the TLC zone ID. It is a **categorical** feature: zone 161 is not "bigger" than zone 79, it is just a different place. Different models handle categories differently (see Step 3). `zone_mean_train` is that zone's average pickups per window, calculated **only from the training period**, so the model gets a quick sense of "how busy is this place normally".

### A real example of the features

Here are five real rows for zone 161 (Midtown Center) on Monday 10 March 2025, read from `data/processed/features.parquet`:

| time_window | pickups (target) | lag_1 | lag_2 | roll_mean_3 | lag_48 | lag_336 |
|---|---:|---:|---:|---:|---:|---:|
| 07:00 | 30 | 16 | 8 | 8.67 | 13 | 40 |
| 07:30 | 50 | 30 | 16 | 18.00 | 16 | 61 |
| 08:00 | 58 | 50 | 30 | 32.00 | 20 | 54 |
| 08:30 | 67 | 58 | 50 | 46.00 | 13 | 78 |
| 09:00 | 51 | 67 | 58 | 58.33 | 27 | 73 |

Follow the diagonal: the 30 pickups at 07:00 become `lag_1` at 07:30 and `lag_2` at 08:00. And `roll_mean_3` at 08:00 = (16 + 30 + 50) ÷ 3 = 32.00, the average of the three windows **before** 08:00, not including 08:00's own 58. Notice also that `lag_48` (Sunday morning) is much lower than `lag_336` (last Monday morning): that's why the model needs both a daily and a weekly clue.

### The most important rule: no peeking at the future

To predict window *t*, a feature may only use data from **before** *t*. If a feature accidentally included the demand we are trying to predict, the model would look brilliant in testing and fail in real life. This mistake is called **data leakage**, and it is one of the most common errors in machine learning.

That's why every rolling mean is computed on a series **shifted by one window** (`.shift(1)`): the average of "the last 3 windows" never includes window *t* itself.

> **Background: what `.shift(1)` does, with a tiny table.**
> ⚠️ *Illustrative, not real data.* Imagine one zone with these pickups:
>
> | window | pickups | `.shift(1)` ("past") | wrong rolling mean of 3 (no shift) | correct rolling mean of 3 (after shift) |
> |---|---:|---:|---:|---:|
> | 10:00 | 4 | — | — | — |
> | 10:30 | 6 | 4 | — | — |
> | 11:00 | 8 | 6 | 6.0 = (4+6+8)/3 | — |
> | 11:30 | 20 | 8 | 11.3 = (6+8+**20**)/3 | 6.0 = (4+6+8)/3 |
> | 12:00 | 10 | 20 | 12.7 | 11.3 |
>
> `.shift(1)` moves every value down one row, so each row sees only the value from the window before it. Look at 11:30: the **wrong** version includes 20, the very number we are trying to predict. A model trained with that feature would learn "the answer is hidden inside this column" and score amazingly, but in real life, at 11:30 you can't know the 11:30 count yet. The **correct** version uses only 10:00–11:00.

The first 7 days are dropped because `lag_336` (one week ago) doesn't exist for them.

### What the code does

Open `src/ml/feature_engineering.py`. The work happens in `build_features`:

1. **Sort** the table by zone, then by time, so each zone's windows are in order.
2. **Calendar columns** are computed straight from the timestamp (`hour`, `slot = hour × 2 + minute ÷ 30`, `dow`, `is_holiday`, `is_weekend`).
3. **Group by zone** (`df.groupby("zone")`). This is essential: without it, the first window of zone 4 would get its `lag_1` from the last window of zone 3, which is nonsense.
4. **Lags:** `g["pickups"].shift(k)` for k = 1, 2, 48, 336. Shifting by *k* already looks only into the past, so lags are automatically safe.
5. **Rolling means:** first `past = g["pickups"].shift(1)` (demand strictly before *t*), then a rolling mean of 3, 6, or 48 windows over `past`, per zone, with `min_periods=k` (a value is only produced when all *k* past windows exist).
6. **`dropoffs_lag_1`:** drop-offs shifted by one window.
7. **Split label:** `split_of` labels each row `train`, `val`, or `test` by its date, using `split.train_end` and `split.val_end` from the config (never hard-coded).
8. **`zone_mean_train`:** the mean pickups per zone, computed from rows labelled `train` only, then copied onto every row of that zone (including validation and test rows).
9. **Drop incomplete rows:** any row where a lag or rolling mean is missing is removed. That removes exactly the first 7 days (5–11 Jan), because `lag_336` needs a full week of history.

`main` saves the result to `data/processed/features.parquet` and prints the row count and the date span of each split.

> 💡 **A detail worth knowing:** `zone_mean_train` is computed *before* the first week is dropped, so it averages the whole training period from 5 Jan to 28 Feb. That's still training data only, so there is no leakage. The test in Step 2 checks exactly this.

### The chronological split

```
  5 Jan   12 Jan                               28 Feb  1 Mar   7 Mar  8 Mar                    31 Mar
    |-------|------------------------------------|-------|--------|-------|--------------------------|
    dropped  TRAIN  (48 days, 149,760 rows)        VALIDATION (7 days,    TEST (24 days, 74,880 rows)
    (no lag_336)                                    21,840 rows)
    ──────────────────────────── time flows this way ───────────────────────────────────────────►
         model learns here                     settings chosen here      sealed until Step 4;
                                                                         Phase 5 simulates only here
```

Check the arithmetic: one day has 48 windows, and there are 65 zones.
- Train: 48 days × 48 × 65 = 149,760 rows.
- Validation: 7 × 48 × 65 = 21,840 rows.
- Test: 24 × 48 × 65 = 74,880 rows.
- Total: 79 days = 3,792 windows, × 65 = 246,480 rows.

(The protocol lists train as starting 5 Jan. The first week is in the training period, but it only provides history for the lags and for `zone_mean_train`; it has no feature rows of its own.)

### What can go wrong

| Symptom | Likely cause |
|---|---|
| `skip features.parquet (exists)` but you changed the code | Idempotent skip. Re-run with `--force` |
| Row count is not 246,480 | The Phase 2 grid changed (e.g. different zones in `data.exclude_zones`), or rows with missing values were not dropped |
| Feature values look "too good" (model MAE near 0 later) | Leakage: a feature contains the target. The Step 2 test is designed to catch this |
| `FileNotFoundError` for `zone_demand_30min.parquet` | Phase 2 wasn't run. Run `python -m src.data.pipeline` |

### What to check

- [ ] The output says **246,480 rows** (65 zones × 3,792 windows) and **15 features**.
- [ ] The splits:
  - train **12 Jan – 28 Feb**;
  - validation **1–7 Mar**;
  - test **8–31 Mar**.

### Try it yourself

Print the real rows from the table above, and check the diagonal pattern with your own eyes:

```bash
python -c "
import pandas as pd
f = pd.read_parquet('data/processed/features.parquet')
z = f[(f.zone == 161) & (f.time_window >= '2025-03-10 07:00')].head(5)
print(z[['time_window','pickups','lag_1','lag_2','roll_mean_3','lag_48','lag_336']])
"
```

Then pick another zone (for example 79, East Village) and a Saturday night. Can you predict `lag_1` of the next row before you look?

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

### What the code does

Open `tests/test_ml.py`. There are 6 tests:

| Test | What it proves |
|---|---|
| `test_leakage_hand_recomputed` | For 50 random rows (random generator seeded with 0, so it's always the same 50), it takes the raw series for that zone from `zone_demand_30min.parquet`, keeps only windows **strictly before** *t*, and recomputes each lag (by time: *t* − *k* × 30 min), each rolling mean (mean of the last *k* values before *t*), and `dropoffs_lag_1`. It also checks the target equals the raw count at *t* |
| `test_first_week_dropped` | The first feature row is exactly 7 days after `data.start_date`, and there are no missing values anywhere |
| `test_zone_mean_uses_train_only` | Recomputes each zone's mean from raw data up to `train_end` and compares |
| `test_split_chronological_no_shared_dates` | No calendar date is in two splits, and the latest train time < earliest validation time ≤ latest validation time < earliest test time |
| `test_model_comparison_has_all_models` | (Step 4) All four models are in `model_comparison.csv` |
| `test_forecasts_cover_test_period` | (Step 5) The forecast file covers every zone and window, has no missing or negative values, and has **no `pickups` column** |

> **Background: why recompute "by hand"?**
> The feature code uses one method (shifting rows by position within each zone). The test uses a *different* method (looking up timestamps and slicing "before *t*"). If two independent methods agree on 50 random rows, it is very unlikely that both contain the same mistake. This is a general testing trick: **check a result by a second, independent route**.

### Why split by time, not randomly?

If you shuffled rows randomly, the model could train on Friday 3 pm and be "tested" on Friday 2:30 pm. It would effectively see the answer. In real life you only ever know the past, so the test set must be **later** than everything the model learned from.

> **Background: train, validation, and test sets.**
> Think of a student preparing for an exam.
> - The **training set** is the textbook exercises with answers in the back. The model learns from these.
> - The **validation set** is a practice exam. You use it to decide *how* to study (which settings work best), but you don't learn the answers from it directly.
> - The **test set** is the real exam. You only take it once, at the end. If you peeked at it while studying, your grade would no longer show what you really know.
>
> For time-series data, the three sets must also be in **time order** (train, then validation, then test). That's a **chronological split**. A random split leaks future information, because neighbouring half-hours are very similar: if 14:30 is in training and 15:00 is in testing, `lag_1` of the test row *is* a training target.

```
Random split (wrong for time series):     Chronological split (right):
 time ─►  T V T T X T V X T T X ...        time ─►  T T T T T T T | V V | X X X X
          (T=train, V=val, X=test mixed)            past ─────────────────► future
```

### What can go wrong

| Symptom | Likely cause |
|---|---|
| All 6 tests are **skipped** | `features.parquet` doesn't exist yet; run Step 1 |
| `test_leakage_hand_recomputed` fails on a rolling mean | The rolling mean was computed without `.shift(1)`, or without grouping by zone |
| `test_zone_mean_uses_train_only` fails | `zone_mean_train` was computed on all data (leaks validation/test into training) |

### What to check

- [ ] All tests pass. Two tests are skipped until later steps: the model-comparison test (needs Step 4) and the forecast-file test (needs Step 5).

---

## Step 3: Train and tune four models (T4.3)

### What to do

```bash
python -m src.ml.train_model
```

This takes about **3 minutes** (on 16 CPU threads). Unlike Step 1, this script does **not** skip existing outputs: it always retrains.

### The four models, from simple to complex

| Model | Idea |
|---|---|
| **A. Historical average** | "Predict the average for this zone at this time on this weekday." No learning, just a lookup table. **This is the baseline to beat.** |
| **B. Ridge regression** | A straight-line (linear) combination of the features |
| **C. Random Forest** | Hundreds of decision trees, each voting; captures non-linear patterns |
| **D. XGBoost** | Trees built one after another, each fixing the previous ones' mistakes ("gradient boosting") |

Let's open each one up.

#### A. Historical average: the baseline

> **Background: what is a baseline and why do we need one?**
> A **baseline** is a simple, honest method you must beat to show that the fancy method is worth it. If XGBoost only matched "the usual Monday 8 am demand for this zone", all the machine learning would be pointless. H1 is literally a comparison against this baseline.

**What the code does** (`src/ml/train_model.py:HistoricalAverage`): `fit` groups the training rows by (zone, day of week, half-hour slot) and stores the mean pickups for each group. That's 65 × 7 × 48 = 21,840 averages. `predict` looks up the row's group; if a group were missing, it falls back to the zone's overall mean.

⚠️ *Illustrative:* if zone X had 40, 44, and 48 pickups on the last three Mondays at 08:00, the historical average forecast for next Monday 08:00 is 44, no matter what happened in the last hour.

Its weakness: it ignores today. If it's raining, or a concert just ended, it can't react.

#### B. Ridge regression: a weighted sum

> **Background: linear regression.**
> A **linear model** predicts with a weighted sum: forecast = *w₀* + *w₁* × `lag_1` + *w₂* × `lag_336` + … The computer picks the weights (*w*) that make the training errors as small as possible. **Ridge** regression adds a penalty for large weights, controlled by a number called **alpha (α)**. A bigger α keeps the weights smaller and the model more cautious, which helps when features are similar to each other (like `lag_1` and `roll_mean_3`).

**What the code does** (`ridge_model`): categories (`zone`, `slot`, `dow`) are **one-hot encoded**: each category becomes its own 0/1 column ("is this zone 161? yes = 1, no = 0"), so the model doesn't treat zone IDs as quantities. The numeric features are **standardised** (rescaled to mean 0 and spread 1) so that big numbers like `lag_336` don't dominate small ones like `is_holiday` just because of their units. Then a Ridge model is fitted. (`hour` isn't passed to Ridge, because `slot` already contains it.)

Its weakness: the real world isn't a straight line. "Friday *and* 11 pm *and* East Village" is much busier than the three effects added together.

#### C. Random Forest: many trees voting

> **Background: decision trees.**
> A **decision tree** predicts by asking a series of yes/no questions about the features, like a game of 20 Questions. Each final box (a **leaf**) holds a prediction: the average target of the training rows that ended up there.
>
> ⚠️ *Illustrative tree, not the real model:*
> ```
>                     lag_1 < 50 ?
>                    /            \
>                 yes              no
>                 /                  \
>          slot < 14 ?            lag_336 < 120 ?
>          /       \               /         \
>       yes         no          yes           no
>   predict 3   predict 22   predict 70   predict 140
> ```
> The **depth** is how many questions deep the tree goes (2 here). Deeper trees can capture finer patterns, but they can also memorise noise.

> **Background: overfitting.**
> A model **overfits** when it memorises the training data, including its random noise, instead of learning the general pattern. It then does great on training data and worse on new data. Like a student who memorises last year's exam answers instead of understanding the subject. Validation data exists to catch this.

A **Random Forest** grows many trees (here 200), each on a random resample of the training rows and considering a random half of the features at each question (`max_features=0.5`). Each tree makes different mistakes, and averaging all 200 predictions cancels much of the noise. Leaves must hold at least 5 training rows (`min_samples_leaf=5`). The code is `rf_model`; only `max_depth` is tuned.

#### D. XGBoost: trees that fix each other's mistakes

> **Background: gradient boosting.**
> Random Forest builds trees *side by side* and averages them. **Boosting** builds trees *one after another*. Each new tree is trained to predict what the previous trees **got wrong** (the **residuals**, i.e. actual − prediction so far), and its correction is added to the total, scaled down by the **learning rate**.
>
> ⚠️ *Illustrative, not real numbers:*
> ```
> actual demand for one row:              60
> tree 1 predicts:                        40     → still wrong by +20
> tree 2 learns the +20, adds 0.1 × 20:   +2     → total 42, wrong by +18
> tree 3 learns the +18, adds 0.1 × 18:   +1.8   → total 43.8 ...
> ... after many trees the total approaches 60
> ```
> A small learning rate means many small, careful steps (more trees needed, usually better results). **XGBoost** ("eXtreme Gradient Boosting") is a fast, popular software library that does this. "Gradient" refers to the maths used to compute the corrections.

**What the code does** (`xgb_model`, `xgb_frame`):
- Up to 3,000 trees, each looking at a random 80% of the rows (`subsample=0.8`) and 80% of the features (`colsample_bytree=0.8`). The randomness is controlled by the seed.
- `zone` is passed as a true **categorical** feature, so a tree can ask "is the zone in {161, 162, 230}?" directly.
- **Early stopping:** after each new tree, the validation MAE is checked. If it hasn't improved for 100 trees in a row, training stops and the best tree count is remembered. This stops the model from overfitting by adding endless trees.

### Tuning with the validation set

Each model has settings (**hyperparameters**) such as tree depth or learning rate. We try several, train on the **training** data, and score each on the **validation** week. The best setting wins. Then we **refit** the winner on train + validation, so the final model has seen everything up to 7 March and nothing after.

**The test set is never used for any of this.** It is kept sealed until Step 4.

> **Background: parameters vs hyperparameters.**
> **Parameters** are what the model learns by itself from data (Ridge's weights, a tree's questions). **Hyperparameters** are the settings *you* choose before training (α, depth, learning rate). Trying combinations of hyperparameters and keeping the best is called **hyperparameter tuning**; trying every combination from a list is a **grid search**.

The grid that was searched (20 configurations in total):

| Model | Hyperparameters tried | Count |
|---|---|---:|
| Historical average | none | 1 |
| Ridge | α ∈ {0.1, 1, 10, 100} | 4 |
| Random Forest | max depth ∈ {12, 20, unlimited} | 3 |
| XGBoost | depth {4, 6, 8} × learning rate {0.03, 0.1} × objective {squared error, Poisson} | 12 |

**What the code does** (`train_model.py:main`):

```
for each model family:
    for each hyperparameter combination:
        fit on TRAIN rows (12 Jan – 28 Feb)
        predict VALIDATION rows (1 – 7 Mar), clip negatives to 0
        record validation MAE  →  results/tables/model_tuning.csv
    remember the combination with the lowest validation MAE

for each family's winner:
    refit on TRAIN + VALIDATION (12 Jan – 7 Mar)
    save to models/
```

For XGBoost, the refit uses exactly the number of trees that early stopping found (best iteration + 1), with early stopping turned off, because there's no separate validation week left to stop on.

> **Background: why refit on train + validation?**
> Validation was only needed to *choose* settings. Once they're chosen, throwing away the most recent week of data would be wasteful, and for forecasting the most recent data is the most valuable. So the final model learns from everything up to 7 March. It still has never seen a single test day.

### What you should see (validation MAE)

| Model | Best validation MAE |
|---|---:|
| Historical average | 6.357 |
| Ridge | 6.155 |
| Random Forest | 5.666 |
| **XGBoost** (depth 6, learning rate 0.03, **Poisson**, 2,204 trees) | **5.294** |

> **MAE (mean absolute error)** is the average size of the mistake. An MAE of 5.3 means the forecast is off by about 5 pickups per zone per half-hour on average.

> **Background: MAE with a tiny calculation.**
> ⚠️ *Illustrative, not real data.* Three windows:
>
> | actual | forecast | error | absolute error |
> |---:|---:|---:|---:|
> | 10 | 12 | −2 | 2 |
> | 30 | 25 | +5 | 5 |
> | 0 | 2 | −2 | 2 |
>
> MAE = (2 + 5 + 2) ÷ 3 = **3.0** pickups. "Absolute" means we ignore the sign, so over- and under-forecasts don't cancel out. MAE is in the same units as the target (pickups per 30 minutes), which makes it easy to explain.
>
> For scale: the average test window has about 33.3 pickups (computed from `features.parquet`), so an MAE of 5.3 is roughly 16% of a typical window. That's the WAPE metric in Step 4.

Looking inside `results/tables/model_tuning.csv`, a few things stand out:

- **Ridge barely cares about α:** 6.1584 (α = 0.1 and 1), 6.1577 (α = 10), 6.1549 (α = 100). The data set is so large that the penalty hardly matters.
- **Random Forest prefers deep trees:** depth 12 → 5.7449, depth 20 → 5.6704, unlimited → 5.6656.
- **XGBoost: Poisson beats squared error every time** (next box).

> 💡 **A finding worth noting:** XGBoost was tried with two "objectives". The default assumes errors are normally distributed; **Poisson** is designed for **counts** (0, 1, 2, …), which is exactly what pickups are. Poisson won in **all 6** settings tried. Choosing a method that matches the nature of the data matters.

The six head-to-head pairs, from `model_tuning.csv` (validation MAE):

| Depth | Learning rate | Squared error | Poisson |
|---:|---:|---:|---:|
| 4 | 0.03 | 5.4899 | **5.3392** |
| 4 | 0.1 | 5.4842 | **5.3635** |
| 6 | 0.03 | 5.3791 | **5.2937** |
| 6 | 0.1 | 5.4372 | **5.3368** |
| 8 | 0.03 | 5.3881 | **5.3260** |
| 8 | 0.1 | 5.4546 | **5.3741** |

> **Background: what is an "objective", and why Poisson for counts?**
> The **objective** (or **loss function**) is the score the model tries to minimise while training.
> - **Squared error** (`reg:squarederror`) punishes (actual − forecast)². It quietly assumes errors are equally spread at every demand level, and it can even produce negative forecasts.
> - **Poisson** (`count:poisson`) comes from the **Poisson distribution**, the standard model for counts of random events in a fixed time (pickups in 30 minutes, emails per hour). Two properties fit taxi demand well:
>   1. **Counts can't be negative.** The Poisson model predicts the *logarithm* of the expected count, and turns it back with the exponential function, so forecasts are always above zero.
>   2. **Bigger counts are noisier.** In a Poisson process, a zone averaging 300 pickups swings by much more (in pickups) than a zone averaging 3. Poisson loss expects that, so it doesn't let the busiest zones dominate training the way squared error does.
>
> ⚠️ *Illustrative:* a quiet zone with expected 4 pickups might see 2–6; a busy zone with expected 400 might see 360–440. Same "kind" of randomness, very different spread in pickups.

Because the Poisson model works on a log scale internally, effects become **multiplicative**: "Friday night makes demand ×1.5" rather than "+20 pickups". That's also why SHAP values in Step 4 are on a log scale.

### What can go wrong

| Symptom | Likely cause |
|---|---|
| Takes much longer than 3 minutes | Fewer CPU cores than 16, or another heavy job running. It will still finish |
| `MemoryError` | The Random Forest is memory-hungry. Close other programs |
| Validation MAE far below 5 for every model | Suspect leakage. Re-run Step 2 |
| `random_forest.joblib` missing after cloning the repo | It's about 129 MB and gitignored. Running `train_model` rebuilds it |

> 💡 **A small caveat to notice:** the depth-4, learning-rate-0.03, squared-error run stopped at iteration 2,985, close to the 3,000-tree cap, so it might have improved slightly with more trees. It's still far behind its Poisson twin (5.4899 vs 5.3392), so it doesn't change the conclusion. Noticing details like this is part of reading results critically.

### What to check

- [ ] `results/tables/model_tuning.csv` lists all 20 tried configurations.
- [ ] `models/` contains `demand_xgb.json`, `historical_average.parquet`, `ridge.joblib`, `random_forest.joblib`, and `model_meta.json`.

### Try it yourself

```bash
python -c "
import pandas as pd
t = pd.read_csv('results/tables/model_tuning.csv')
print(t.sort_values('val_mae')[['model','config','val_mae','best_iteration']].to_string(index=False))
"
```

Which learning rate needed more trees? (Compare `best_iteration` for 0.03 and 0.1 at the same depth.) Explain why in one sentence using the "small careful steps" idea.

Also open `models/model_meta.json` and find `fit_period`. Does it end on 7 March?

---

## Step 4: Evaluate on the test set and decide H1 (T4.4, T4.5)

### What to do

```bash
python -m src.ml.evaluate_model
echo "exit code: $?"          # must be 0
```

> ⚠️ **Always check the exit code.** 0 means success; anything else means an error. If you pipe output through `| tail`, a crash can scroll out of view.

### What the code does

`src/ml/evaluate_model.py:main`:

1. Loads the test rows (8–31 March, 74,880 rows) and the four saved models (`train_model.py:load_models`).
2. Predicts every test row with every model. Predictions are clipped at 0 (`train_model.py:predict`), since negative pickups are impossible.
3. Computes MAE, RMSE, R², and WAPE (`metrics`) overall and for each segment (`segments`). Saves `model_comparison.csv` and `model_segments.csv`.
4. Computes the H1 decision and saves `h1_decision.csv`.
5. Computes SHAP values on 5,000 random test rows (seeded) and saves `feature_importance_shap.csv`.
6. Draws the four `ml_*` charts into `results/charts/`.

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

The file also has **WAPE**: 19.1% (historical average), 18.4% (Ridge), 16.9% (Random Forest), **16.0%** (XGBoost).

> **Background: the four metrics, with one tiny example.**
> ⚠️ *Illustrative, not real data.* Four windows with errors of 1, 1, 1, and 9 pickups, and actual values summing to 100:
>
> | Metric | Formula in words | Value here |
> |---|---|---|
> | **MAE** | average of \|error\| | (1+1+1+9) ÷ 4 = **3.0** |
> | **RMSE** (root mean squared error) | square each error, average, then square root | √((1+1+1+81) ÷ 4) = √21 ≈ **4.58** |
> | **WAPE** (weighted absolute percentage error) | sum of \|error\| ÷ sum of actual | 12 ÷ 100 = **12%** |
> | **R²** (coefficient of determination) | 1 − (model's squared error ÷ squared error of always guessing the overall average) | depends on the spread of the actuals |
>
> RMSE is bigger than MAE because the single miss of 9 counts as 81 once squared. So **when RMSE is much bigger than MAE, the model makes some large misses**.
>
> **Why not MAPE** (mean absolute *percentage* error)? MAPE divides each error by the actual value. About 13% of test windows have **zero** pickups (computed from `features.parquet`), and dividing by zero is undefined. WAPE avoids this by dividing the *total* error by the *total* demand.

> **Background: why R² looks so high.**
> R² compares the model to a "dumb" forecast that always predicts the overall average (about 33 pickups) for every zone and time. Since Midtown has hundreds of pickups and some zones have almost none, that dumb forecast is terrible, so **any** model that knows which zone it's in looks great. Even the historical average scores 0.929. That's why MAE, which says directly "how many pickups off", is the main metric.

### The hypothesis decision

> **H1:** XGBoost's test MAE is at least 10% lower than the historical average's.

(6.372 − 5.313) ÷ 6.372 = **16.6%** reduction → **H1 is SUPPORTED** (`results/tables/h1_decision.csv`).

Also notice that the test MAE (5.31) is almost the same as the validation MAE (5.29). That means our tuning didn't just get lucky on the validation week.

> **Background: how H1 is decided, and why there's no p-value here.**
> H1 was **pre-registered** in `reports/research_protocol.md` §2 *before* any model was trained: it's rejected if XGBoost's MAE is not at least 10% below the baseline's. The decision is a simple **threshold rule** on one number, computed on the sealed test set. No significance test (like the Wilcoxon signed-rank test used for H2) is part of the H1 protocol. The protocol's stats plan (§7) asks for MAE and RMSE overall and by segment instead.
>
> Pre-registering the threshold matters: if you chose "10%" *after* seeing 16.6%, you could be accused of moving the goalposts. Writing the rule down first makes the result credible whichever way it goes. (Statistics does have formal tests for comparing two forecasters, such as the Diebold–Mariano test. *Needs verification* if you want to mention it; it is not part of this project's protocol.)

> **Background: what does "evidence label" mean for these numbers?**
> The actual pickups are **Observed** (straight from TLC records). The forecasts are model outputs, never **Simulated** (that label is reserved for SUMO runs). `h1_decision.csv` records the evidence as "Observed demand vs model forecast (test split)". Use the same wording in your paper.

### Results by segment

A single average can hide where a model is good or bad, so `model_segments.csv` breaks the test MAE down (historical average → XGBoost):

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

How the segments are defined (`evaluate_model.py:segments`):
- **Time of day** uses the hour: night = hours 0–5, AM peak = 7–9, midday = 10–15, PM peak = 16–19, evening = 20–23. ⚠️ Notice that **hour 6 (06:00–06:59) belongs to no time-of-day segment**. The labels like "07–10" mean "from 07:00 up to 10:00".
- **High/low-demand zones** are the rows whose `zone_mean_train` is in the top or bottom quarter (19,584 rows each, i.e. 17 zones × 1,152 windows).

Things to notice in the full file:
- **Low-demand zones have a small MAE but a large percentage error.** XGBoost's WAPE there is 39.5%, versus 13.5% for high-demand zones. Missing by 1 pickup when the actual is 2 is a big relative miss.
- **At night, RMSE barely improves** (historical average 9.588, XGBoost 9.508), even though MAE improves by 12%. Night has some very large misses that neither model avoids. (See the daylight-saving box below for one cause.)

### What to check: the charts

Open each PNG in `results/charts/`:

| Chart | What you should see |
|---|---|
| `ml_1_pred_vs_actual` | The orange forecast follows the blue actual line closely for Midtown (busy), East Village (nightlife peaks on Fri/Sat nights), and East Harlem North (small and noisy) |
| `ml_2_prediction_heatmap` | The actual and forecast heatmaps look almost identical |
| `ml_3_feature_importance` | "Demand 30 min ago" is by far the most important, then "same time last week" |
| `ml_4_mae_by_segment` | XGBoost beats the baseline in **every** segment; the biggest gains (about 20%) are in the PM peak and evening |

More detail on reading each one:

- **Chart 1** shows one test week (Mon 10 – Sun 16 March) for zones 161 (Midtown Center, MAE 10.5), 79 (East Village, MAE 10.0), and 74 (East Harlem North, MAE 2.8). The MAEs differ because the zones' volumes differ; compare each one with the height of its line.
- **Chart 2** shows the average per zone and hour over the 24 test days, for the 25 busiest zones. Both panels share one colour scale, so equal colours mean equal values. (An unshared scale could make two very different panels look the same.)
- **Chart 3** is the SHAP ranking (see below).
- **Chart 4** shows paired bars per segment, labelled with XGBoost's percentage reduction.

> 🔍 **Look closely at chart 1:** around 03:00 on Sunday 16 March, East Village demand drops suddenly. The forecast drops **one step later**. Because "demand 30 min ago" is the model's strongest clue, it is always slightly behind sudden changes. This is a real **limitation**; write it in your paper. Experiment A in Phase 6 tests how much forecast errors hurt the robotaxi fleet.

Here are the real numbers behind that part of the chart (zone 79, Sunday 16 March; actual from `zone_demand_30min.parquet`, forecast from `forecasts_test.parquet`):

| Time | Actual | XGBoost forecast | `lag_1` | `lag_336` |
|---|---:|---:|---:|---:|
| 01:30 | 333 | 339.1 | 346 | 463 |
| 02:00 | 305 | **69.7** | 333 | **0** |
| 02:30 | 202 | **63.5** | 305 | **0** |
| 03:00 | 201 | 157.6 | 202 | 365 |
| 03:30 | 140 | 158.3 | 201 | 301 |
| 04:00 | 91 | 113.8 | 140 | 218 |
| 04:30 | 25 | 48.0 | 91 | — |

From 03:30 to 04:30 you can see the lag effect: demand is falling, and each forecast stays above the actual because it is anchored on the higher value from 30 minutes earlier.

> ⚠️ **Something we noticed while writing this guide: daylight saving time.** At 02:00 and 02:30 the forecast collapses to about 70 and 64 while about 300 and 200 people actually took taxis. The cause is in the `lag_336` column: it is **0**. One week earlier, Sunday **9 March 2025**, was the day US clocks jumped from 02:00 to 03:00 (daylight saving time; the date is general knowledge, *verify it*). The 02:00 and 02:30 windows did not exist that night, so the demand table records 0 pickups for them in every zone. The model reads "same time last week = 0" and forecasts a collapse.
>
> The same gap affects a few other test windows:
>
> | Window | Actual (all zones) | XGBoost (all zones) | Why |
> |---|---:|---:|---|
> | Sun 9 Mar 02:00 | 0 | 2,606 | The window doesn't exist; the model can't know that |
> | Sun 9 Mar 02:30 | 0 | 278 | Same |
> | Sun 16 Mar 02:00 | 2,268 | 978 | `lag_336` = 0 |
> | Sun 16 Mar 02:30 | 1,586 | 880 | `lag_336` = 0 |
>
> (Monday 10 March 02:00/02:30 also has `lag_48` = 0, but demand is small then.) These numbers come from a quick check of the real output files done while writing this guide. They are **not** part of the official results tables and have not been reviewed yet. In that same check, leaving out the six affected windows (390 rows) moved XGBoost's MAE from 5.313 to 5.273 and the baseline's from 6.372 to 6.339, a reduction of about 16.8% instead of 16.6%. So **H1 does not depend on this**, but it's a real data quirk worth one sentence in your limitations, and a reason to re-check the 16 March part of chart 1 yourself. Ask your mentor whether to log it as a known issue.

### What is SHAP?

**SHAP** values measure how much each feature pushed a single prediction up or down. Averaging their absolute size over many predictions gives a fair ranking of importance. With the Poisson model the values are on a **log scale**, so compare them with each other, not as numbers of pickups.

> **Background: SHAP in more detail.**
> SHAP (SHapley Additive exPlanations) splits one prediction into a starting value plus one contribution per feature:
>
> ```
> prediction = base value + contribution(lag_1) + contribution(lag_336) + ... + contribution(is_holiday)
> ```
>
> The idea comes from game theory (Shapley values: how to split a prize fairly among team members; *needs verification* if you cite the origin). A positive contribution pushed this prediction up; a negative one pushed it down. To rank features overall, we take the **absolute** value of each contribution (so pushes up and down both count) and average over 5,000 test rows. XGBoost can compute exact SHAP values for its own trees (`pred_contribs=True`, the "TreeSHAP" method), so no approximation is involved.
>
> **Why the log scale?** The Poisson model adds up contributions on the **log** of expected pickups, and then takes the exponential. So a contribution of +0.7 means "multiply the expected count by e^0.7 ≈ 2.0", not "+0.7 pickups".
>
> ⚠️ *Illustrative, not from the real model:* base value = log(20) ≈ 3.0. If `lag_1` contributes +0.7 and `slot` contributes −0.2, the sum is 3.5, and the forecast is e^3.5 ≈ 33 pickups. On its own, the same +0.7 would add about 20 pickups to a base of 20 (20 → 40), but about 66 pickups to a base of 66 (66 → 133): doubling either way. That's why a log-scale SHAP value **cannot** be turned into one fixed number of pickups.

The real ranking (`results/tables/feature_importance_shap.csv`, mean |SHAP|, log scale):

| Feature | Mean \|SHAP\| |
|---|---:|
| `lag_1` | 0.717 |
| `lag_336` | 0.435 |
| `zone` | 0.164 |
| `slot` | 0.126 |
| `lag_2` | 0.125 |
| `dropoffs_lag_1` | 0.122 |
| `roll_mean_3` | 0.122 |
| `roll_mean_48` | 0.088 |
| `lag_48` | 0.079 |
| `hour` | 0.062 |
| `roll_mean_6` | 0.056 |
| `dow` | 0.036 |
| `zone_mean_train` | 0.015 |
| `is_weekend` | 0.013 |
| `is_holiday` | 0.002 |

How to read it:
- **`lag_1` dominates.** The best guess for the next half-hour starts from the last half-hour.
- **`lag_336` beats `lag_48`.** Last week's same time is a better clue than yesterday's, because yesterday may be a different kind of day (Sunday vs Monday).
- **`zone_mean_train` and `is_holiday` look unimportant.** That doesn't mean they're useless. `zone` already tells the model which zone it is (so `zone_mean_train` is redundant), and there are no holidays in the test period at all, so `is_holiday` is always 0 there.
- **Importance is not cause.** SHAP tells you what the model *relies on*, not what *causes* demand. Drop-offs don't "cause" pickups, but they're a useful clue.

> 📖 **A lesson from building this:** the first version converted the log-scale SHAP values into "pickups" with a shortcut that was only approximately right, and labelled the axis as exact. We changed it to show the true values with an honest label. **Never let a chart claim more precision than the method gives.**

### What to check

- [ ] Exit code 0.
- [ ] `h1_decision.csv` says **SUPPORTED** with **16.62%**.
- [ ] You opened all four charts and can explain each title.

### Try it yourself

1. Re-derive H1 from the CSV, without trusting the script:

   ```bash
   python -c "
   import pandas as pd
   c = pd.read_csv('results/tables/model_comparison.csv').set_index('model')
   ha, xg = c.loc['historical_average','mae'], c.loc['xgboost','mae']
   print(f'reduction = {100*(ha-xg)/ha:.2f}%')
   "
   ```

   You should get 16.62%.

2. In `results/tables/model_segments.csv`, compare **MAE** and **WAPE** for the low-demand zones. Write one sentence explaining why a "small" MAE can still be a poor forecast.

3. Find the 16 March 02:00 rows yourself:

   ```bash
   python -c "
   import pandas as pd
   f = pd.read_parquet('data/processed/features.parquet')
   print(f[(f.zone==79) & (f.time_window>='2025-03-16 01:00') & (f.time_window<='2025-03-16 04:00')][['time_window','pickups','lag_1','lag_48','lag_336']])
   "
   ```

---

## Step 5: Export forecasts for the simulator (T4.6)

### What to do

```bash
python -m src.ml.export_forecasts
pytest -q
```

### What it creates

`data/processed/forecasts_test.parquet` has **74,880 rows**, one per zone per half-hour from 8 to 31 March. The columns are `forecast_xgboost` and `forecast_historical_average`.

(Plus `time_window` and `zone`, so the simulator can look up "zone 161 at 08:00 on 19 March".)

### What the code does

`src/ml/export_forecasts.py:main` loads the test rows and the saved models, predicts with XGBoost and the historical average (clipped at 0), and writes one row per (time window, zone), sorted by time then zone. The baseline forecast is exported too, so that Phase 5 can test whether a predictive dispatcher with a *worse* forecast still helps.

> **Background: what is a "one-step-ahead" forecast?**
> Each forecast for window *t* uses features known at the start of *t*, i.e. real demand up to the end of window *t* − 1. That's what a real dispatcher would know at that moment: the counts so far, but not the future. It's called a **one-step-ahead** forecast (`forecast.horizon_windows: 1` in the config). The file is computed in advance for convenience, but each value only uses information that would have been available in real time.

**Two design choices to understand:**
1. **No actual demand in this file.** The simulator should only see what a real dispatcher would know: the forecast. Leaving the true counts out makes cheating impossible, and a test enforces it.
2. **Forecasts are for full demand.** The simulation replays a 10% sample of trips, so the simulator must multiply forecasts by 0.10.

More on each choice:

1. **No actuals, by design.** If the file had a `pickups` column, a single typo in Phase 5 (reading `pickups` instead of `forecast_xgboost`) would give the predictive dispatcher perfect knowledge of the future, and H2/H3a would look much better than reality. Instead of relying on care, the project makes the mistake **impossible**, and `test_forecasts_cover_test_period` fails if anyone adds the column. (Experiment A's "perfect forecast" reads actual counts separately from `zone_demand_30min.parquet`, on purpose and clearly labelled.)
2. **Scale by 0.10.** The model learned on all TLC trips. The SUMO simulation replays a 10% random sample (`simulation.demand_sample_frac: 0.10`). ⚠️ *Illustrative:* a forecast of 50 pickups means about 5 simulated requests. Forgetting to scale would make the dispatcher expect 10× more passengers than appear.

### What can go wrong

| Symptom | Likely cause |
|---|---|
| Fewer than 74,880 rows | Features or models out of date; re-run Steps 1 and 3 |
| `test_forecasts_cover_test_period` fails on `pickups` | Someone added the actual demand column. Remove it |
| Negative forecasts | Clipping at 0 was removed from `predict` |

### What to check

- [ ] The output says **74,880 rows (65 zones × 1,152 windows)**.
- [ ] `pytest -q` shows **41 passed**.

(41 was the total at the end of Phase 4. Later phases add more tests, so if you run this today the number will be higher. What matters is that nothing fails.)

### Try it yourself

```bash
python -c "
import pandas as pd
fc = pd.read_parquet('data/processed/forecasts_test.parquet')
print(fc.columns.tolist(), len(fc))
print(fc[(fc.zone==161) & (fc.time_window.between('2025-03-10 07:00','2025-03-10 09:00'))])
"
```

Compare these forecasts with the actual pickups in the Step 1 table (30, 50, 58, 67, 51). Which model, XGBoost or historical average, is closer at 07:30? What would the simulator use after scaling by 0.10?

---

## Step 6: Prove reproducibility

Run training, evaluation, and export again, and confirm you get the **identical** numbers:

```bash
cp results/tables/model_comparison.csv /tmp/before.csv
python -m src.ml.train_model && python -m src.ml.evaluate_model && python -m src.ml.export_forecasts
diff /tmp/before.csv results/tables/model_comparison.csv && echo "IDENTICAL"
```

> **Background: what makes ML results reproducible?**
> Several steps involve randomness: Random Forest resamples rows, XGBoost samples 80% of rows and features per tree, SHAP uses a random sample of 5,000 rows. Computers produce "random" numbers from a starting number called the **seed**. Same seed → same sequence of random numbers → same model. The project's seed is `seed: 42` in `config/experiment_config.yaml`, and every random step reads it. **Reproducibility** means anyone with the same data, code, and config gets exactly your numbers, which is a basic requirement of science.
>
> `diff` compares two files line by line and prints nothing if they're identical; `&&` runs the next command only if the previous one succeeded. So `IDENTICAL` appears only if the retrain matched exactly.

- [ ] Prints `IDENTICAL`. All random choices use the `seed` from the config, so anyone can reproduce your results.

🎉 **Gate G3 passed:** XGBoost is the best model and H1 is supported.

> **Background: what is a gate?** The plan has go/no-go checkpoints (G1–G4). G3 asks "is there a forecasting model good enough to drive predictive dispatch?" Had H1 failed, the fallback (in `plan/robotaxi_project_plan.md`) was to use the best model anyway and report H1 as rejected. A rejected hypothesis is still a valid result.

---

## Lessons learned, in detail

### Lesson 1: SHAP units (claiming more precision than the method gives)

- **What happened:** the first feature-importance chart showed SHAP values converted into "pickups", with the axis labelled as if exact.
- **Why it was wrong:** with the Poisson objective, contributions add up on the log scale. Multiplying them by the average prediction to get "pickups" is only an approximation, because the same log contribution is worth a different number of pickups in a busy zone than in a quiet one (see the SHAP box).
- **How it was found:** by reviewing what `pred_contribs` actually returns for a `count:poisson` model.
- **The fix:** show the exact log-scale values and label the axis "Mean |SHAP value| (log of expected pickups)". The CLAUDE.md gotcha now says never to present them as pickups.
- **General takeaway:** a chart's labels are claims. If the method gives an approximation, the label must say so, or use the exact quantity instead.

### Lesson 2: the wrong evidence label

- **What happened:** chart 1's subtitle labelled the forecast "Simulated".
- **Why it was wrong:** in this project "Simulated" means "produced by SUMO". A model forecast isn't a simulation.
- **The fix:** the subtitle now says "model forecast vs Observed demand".
- **General takeaway:** use your evidence labels consistently and exactly, or readers can't tell what kind of number they're looking at.

### Lesson 3: layout problems only visible by looking

- **What happened:** the heatmap's colour bar overlapped the right panel, and the importance chart's subtitle was cut off.
- **How it was found:** by opening the PNGs. Neither problem causes an error message.
- **The fix:** an explicit axes layout for the heatmap (`chart_heatmap` places each panel with `fig.add_axes`), and a shorter subtitle.
- **General takeaway:** always open every chart before using it.

### Lesson 4: the forecast lags behind sudden changes

- **What happened:** in chart 1, when East Village demand falls quickly in the early hours of Sunday 16 March, the forecast stays above the actual for several windows (03:30–04:30 in the table in Step 4).
- **Why:** `lag_1` is the strongest feature. A one-step-ahead model can only react after a change shows up in the data.
- **The fix:** none; it's a property of the method. It's recorded as a **limitation**, and Experiment A in Phase 6 measures how much forecast error hurts the fleet.
- **General takeaway:** a good average error can hide systematic behaviour. Look at individual time series, not only summary numbers.

### Lesson 5 (open): the daylight-saving gap

- **What happened:** on 16 March at 02:00–02:30 the forecast drops far below the actual demand (see the box in Step 4).
- **Why:** the 02:00 and 02:30 windows of 9 March don't exist on the clock, so they have 0 pickups, and that 0 becomes `lag_336` one week later.
- **How it was found:** while writing this detailed guide, by checking the real numbers behind chart 1.
- **Status:** not fixed. It changes the H1 reduction only slightly (about 16.8% instead of 16.6% if the affected windows are left out, based on an unofficial quick check). Discuss with your mentor whether to note it as a limitation or handle it (for example, by marking those windows as missing).
- **General takeaway:** calendars are full of traps (time-zone changes, holidays, leap days). When a forecast does something strange, check the input features for that exact row.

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

Tips for each item (the wording must be your own):

- For 2, a small diagram of the split timeline (like the one in Step 1) helps readers a lot.
- For 3, give the evidence wording: "Observed demand vs model forecast (test split)".
- For 4, mention that low-demand zones have a small MAE but a high WAPE.
- For 5, consider adding the daylight-saving quirk as a one-sentence limitation, after checking it with your mentor.
- For 6, cite the six head-to-head pairs from `model_tuning.csv`.
- Any background claims you add from outside sources (for example on Poisson regression or SHAP) need a real citation that you have checked yourself.

## Review questions

1. Why would a random train/test split give misleadingly good results for this problem?
2. `lag_1` is the most important feature. What does that tell you about how taxi demand behaves?
3. XGBoost improves most in the evening and least at night. Why might night-time demand be harder to improve on?
4. Why do we refit the final model on train + validation before predicting the test period?
5. The forecast file deliberately excludes actual demand. What could go wrong in Phase 5 if it were included?
6. R² is 0.93 even for the simple historical average. Why is R² a less useful metric than MAE here?

### Hints (not answers: write your own)

1. Think about two neighbouring half-hours, one in training and one in testing. What does `lag_1` of the test row equal? Would that be available in real life?
2. Think "smooth vs jumpy". If demand jumped randomly every half-hour, would the last half-hour be a good clue? Also consider what the lag means for *sudden* changes (Lesson 4).
3. Look at the night segment's MAE (3.404 → 2.995) compared with its average demand, and its RMSE (9.588 → 9.508). Consider small counts, randomness, rare big events (bars closing), and the daylight-saving gap.
4. Which data is most similar to the test period? What would you lose by leaving out the most recent week? Why is that still not leakage?
5. Imagine one wrong column name in the dispatcher. Which hypotheses (H2, H3a) would become unfairly favourable to predictive dispatch? Why is "make the mistake impossible" better than "be careful"?
6. R² compares against always guessing the overall average. What does a model gain just by knowing which zone it's in? Which metric tells a fleet operator "how many cars' worth" of error there is?

---

## Glossary

| Term | Plain-language meaning |
|---|---|
| **Baseline** | A simple method you must beat to show the complex one is worthwhile (here: historical average) |
| **Categorical feature** | A feature whose values are labels, not quantities (zone ID, day of week) |
| **Chronological split** | Dividing data by time: train on the past, validate and test on later periods |
| **Data leakage** | When a feature contains information that wouldn't be available at prediction time, often the answer itself. Makes test scores unrealistically good |
| **Decision tree** | A model that predicts by asking a sequence of yes/no questions about the features |
| **Early stopping** | Stop adding trees when validation error hasn't improved for a set number of rounds (100 here) |
| **Evidence label** | Observed (from TLC records), Estimated (calculated with assumptions), or Simulated (from SUMO) |
| **Feature** | An input number given to the model (a clue) |
| **Gradient boosting** | Building trees one after another, each correcting the previous ones' errors |
| **Grid search** | Trying every combination from a list of hyperparameter values |
| **Hyperparameter** | A setting chosen before training (depth, learning rate, α) |
| **Idempotent** | Running it twice gives the same result as running it once |
| **Lag feature** | The target's value *k* steps earlier (`lag_1` = 30 min ago) |
| **Learning rate** | How big a step each new boosting tree takes (0.03 = small, careful steps) |
| **Log scale** | Measuring by multiplication instead of addition; +1 on a natural log scale means ×e ≈ ×2.72 |
| **MAE** | Mean absolute error: average size of the mistake, in pickups |
| **MAPE** | Mean absolute percentage error; not used here because many actual values are zero |
| **Model** | The learned rule that turns features into a prediction |
| **Objective / loss function** | The score the model minimises during training (squared error or Poisson) |
| **One-hot encoding** | Turning a category into separate 0/1 columns, one per value |
| **One-step-ahead forecast** | A forecast for the next window using data up to the current one |
| **Overfitting** | Memorising training noise instead of the general pattern; looks good on training data, worse on new data |
| **Parameter** | Something the model learns from data (weights, tree splits) |
| **Poisson distribution** | The standard probability model for counts of random events in a fixed interval |
| **Pre-registration** | Writing down hypotheses and decision rules before seeing the results |
| **R²** | Share of variation explained compared with always guessing the overall average (1.0 = perfect) |
| **Random Forest** | Many decision trees on random subsets of data, averaged |
| **Regression** | Predicting a number (as opposed to a category) |
| **Residual** | Actual minus predicted |
| **Ridge regression** | A weighted-sum (linear) model with a penalty (α) that keeps weights small |
| **RMSE** | Root mean squared error; like MAE but big misses count more |
| **Rolling mean** | Average of the last *k* values, recomputed at each step |
| **Seed** | The starting number for a random number generator; same seed → same results |
| **Segment** | A subset of the test data (e.g. PM peak, low-demand zones) evaluated separately |
| **SHAP value** | How much one feature pushed one prediction up or down; here in log(expected pickups) |
| **`.shift(1)`** | Moving a column down one row, so each row sees only the previous window's value |
| **Standardising** | Rescaling a numeric feature to mean 0 and spread 1 |
| **Supervised learning** | Learning from examples where the correct answer is known |
| **Target** | The value being predicted (here `pickups` per zone per 30 min) |
| **Test set** | Data kept sealed until the final evaluation (8–31 Mar) |
| **Training set** | Data the model learns from (12 Jan – 28 Feb, plus validation for the final refit) |
| **Validation set** | Data used to choose hyperparameters (1–7 Mar) |
| **WAPE** | Weighted absolute percentage error: total \|error\| ÷ total actual demand |
| **XGBoost** | A fast software library for gradient-boosted trees |

## Next: Phase 5

Phase 5 builds the robotaxi simulation in SUMO: generating passengers from real trips, creating the taxi fleet, and writing the reactive and predictive dispatchers that use these forecasts. See `plan/robotaxi_project_plan.md` (Phase 5), and `docs/tutorial-p5.md`.
