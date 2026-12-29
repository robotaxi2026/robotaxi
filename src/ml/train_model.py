"""T4.3: train and tune the demand forecasting models.

Models
  A historical_average  mean pickups by zone x day-of-week x half-hour slot (no tuning)
  B ridge               one-hot zone/slot/dow + scaled numeric features; alpha tuned
  C random_forest       max_depth tuned
  D xgboost             depth x learning rate x objective (squared error vs count:poisson),
                        early stopping on validation

Procedure: tune on train -> validation MAE, then refit the chosen configuration on
train + validation (XGBoost uses the early-stopped number of trees), and save it.
The test split is never touched here.

Outputs: models/demand_xgb.json, models/{historical_average.parquet, ridge.joblib,
random_forest.joblib}, models/model_meta.json, results/tables/model_tuning.csv

Usage:  python -m src.ml.train_model
"""
from __future__ import annotations

import itertools
import json
import time

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.config import ROOT, TABLES, load_config
from src.ml.feature_engineering import FEATURES, TARGET, load_features

MODELS = ROOT / "models"
N_JOBS = 16
NUMERIC = [f for f in FEATURES if f not in ("zone", "slot", "dow", "hour")]


# --- model wrappers -------------------------------------------------------------------

class HistoricalAverage:
    """Mean pickups per (zone, dow, slot); falls back to the zone mean."""

    def fit(self, df):
        self.table = df.groupby(["zone", "dow", "slot"])[TARGET].mean().rename("pred")
        self.zone_mean = df.groupby("zone")[TARGET].mean()
        return self

    def predict(self, df):
        key = pd.MultiIndex.from_frame(df[["zone", "dow", "slot"]])
        pred = self.table.reindex(key).to_numpy()
        fallback = df["zone"].map(self.zone_mean).to_numpy()
        return np.where(np.isnan(pred), fallback, pred)


def ridge_model(alpha):
    pre = ColumnTransformer([
        ("onehot", OneHotEncoder(handle_unknown="ignore"), ["zone", "slot", "dow"]),
        ("num", StandardScaler(), NUMERIC),
    ])
    return make_pipeline(pre, Ridge(alpha=alpha))


def rf_model(max_depth, seed):
    return RandomForestRegressor(n_estimators=200, max_depth=max_depth, min_samples_leaf=5,
                                 max_features=0.5, n_jobs=N_JOBS, random_state=seed)


def xgb_model(params, seed, n_estimators=3000, early_stopping=True):
    return xgb.XGBRegressor(
        n_estimators=n_estimators, max_depth=params["max_depth"],
        learning_rate=params["learning_rate"], objective=params["objective"],
        subsample=0.8, colsample_bytree=0.8, tree_method="hist", enable_categorical=True,
        max_cat_to_onehot=1, n_jobs=N_JOBS, random_state=seed,
        early_stopping_rounds=100 if early_stopping else None, eval_metric="mae")


def xgb_frame(df, zones):
    X = df[FEATURES].copy()
    X["zone"] = pd.Categorical(X["zone"], categories=zones)
    return X


def predict(name, model, df, zones=None):
    """Predict with any saved model; predictions are clipped at 0 (counts)."""
    if name == "historical_average":
        p = model.predict(df)
    elif name == "xgboost":
        p = model.predict(xgb_frame(df, zones))
    else:
        p = model.predict(df[FEATURES])
    return np.clip(p, 0, None)


def load_models():
    meta = json.loads((MODELS / "model_meta.json").read_text())
    ha = HistoricalAverage()
    tbl = pd.read_parquet(MODELS / "historical_average.parquet")
    ha.table = tbl.set_index(["zone", "dow", "slot"])["pred"]
    ha.zone_mean = pd.Series(meta["ha_zone_mean"]).rename(int)
    ha.zone_mean.index = ha.zone_mean.index.astype(int)
    booster = xgb.XGBRegressor()
    booster.load_model(MODELS / "demand_xgb.json")
    return {
        "historical_average": ha,
        "ridge": joblib.load(MODELS / "ridge.joblib"),
        "random_forest": joblib.load(MODELS / "random_forest.joblib"),
        "xgboost": booster,
    }, meta


# --- training ---------------------------------------------------------------------------

def main() -> None:
    cfg = load_config()
    seed = cfg["seed"]
    feats = load_features()
    zones = sorted(feats["zone"].unique().tolist())
    train = feats[feats["split"] == "train"]
    val = feats[feats["split"] == "val"]
    fit_all = feats[feats["split"].isin(["train", "val"])]
    y_tr, y_val = train[TARGET], val[TARGET]
    rows = []

    def record(model, config, mae, extra=None):
        rows.append({"model": model, "config": json.dumps(config), "val_mae": round(mae, 4), **(extra or {})})
        print(f"  {model:<20} {json.dumps(config):<70} val MAE {mae:.3f}")

    MODELS.mkdir(exist_ok=True)
    print("tuning on train -> validation")

    # A. historical average (no hyperparameters)
    ha = HistoricalAverage().fit(train)
    record("historical_average", {}, mean_absolute_error(y_val, predict("historical_average", ha, val)))

    # B. ridge
    best_ridge = None
    for alpha in [0.1, 1, 10, 100]:
        m = ridge_model(alpha).fit(train[FEATURES], y_tr)
        mae = mean_absolute_error(y_val, predict("ridge", m, val))
        record("ridge", {"alpha": alpha}, mae)
        if best_ridge is None or mae < best_ridge[1]:
            best_ridge = ({"alpha": alpha}, mae)

    # C. random forest
    best_rf = None
    for depth in [12, 20, None]:
        t0 = time.time()
        m = rf_model(depth, seed).fit(train[FEATURES], y_tr)
        mae = mean_absolute_error(y_val, predict("random_forest", m, val))
        record("random_forest", {"max_depth": depth}, mae, {"fit_seconds": round(time.time() - t0, 1)})
        if best_rf is None or mae < best_rf[1]:
            best_rf = ({"max_depth": depth}, mae)

    # D. xgboost
    best_xgb = None
    Xtr, Xval = xgb_frame(train, zones), xgb_frame(val, zones)
    for depth, lr, obj in itertools.product([4, 6, 8], [0.03, 0.1], ["reg:squarederror", "count:poisson"]):
        params = {"max_depth": depth, "learning_rate": lr, "objective": obj}
        m = xgb_model(params, seed).fit(Xtr, y_tr, eval_set=[(Xval, y_val)], verbose=False)
        mae = mean_absolute_error(y_val, np.clip(m.predict(Xval), 0, None))
        record("xgboost", params, mae, {"best_iteration": int(m.best_iteration)})
        if best_xgb is None or mae < best_xgb[1]:
            best_xgb = ({**params, "n_estimators": int(m.best_iteration) + 1}, mae)

    tuning = pd.DataFrame(rows)
    TABLES.mkdir(parents=True, exist_ok=True)
    tuning.to_csv(TABLES / "model_tuning.csv", index=False)

    # Refit chosen configurations on train + validation.
    print("\nrefit on train + validation")
    y_all = fit_all[TARGET]
    ha = HistoricalAverage().fit(fit_all)
    ha.table.reset_index().to_parquet(MODELS / "historical_average.parquet", index=False)
    joblib.dump(ridge_model(best_ridge[0]["alpha"]).fit(fit_all[FEATURES], y_all),
                MODELS / "ridge.joblib", compress=3)
    joblib.dump(rf_model(best_rf[0]["max_depth"], seed).fit(fit_all[FEATURES], y_all),
                MODELS / "random_forest.joblib", compress=3)
    xp = best_xgb[0]
    final_xgb = xgb_model(xp, seed, n_estimators=xp["n_estimators"], early_stopping=False)
    final_xgb.fit(xgb_frame(fit_all, zones), y_all, verbose=False)
    final_xgb.save_model(MODELS / "demand_xgb.json")

    meta = {
        "zones": zones, "features": FEATURES, "seed": seed,
        "fit_period": [str(fit_all["time_window"].min()), str(fit_all["time_window"].max())],
        "chosen": {"ridge": best_ridge[0], "random_forest": best_rf[0], "xgboost": best_xgb[0]},
        "val_mae": {"ridge": best_ridge[1], "random_forest": best_rf[1], "xgboost": best_xgb[1],
                    "historical_average": float(tuning.loc[tuning.model == "historical_average", "val_mae"].iloc[0])},
        "ha_zone_mean": {str(k): float(v) for k, v in ha.zone_mean.items()},
    }
    (MODELS / "model_meta.json").write_text(json.dumps(meta, indent=2))
    print("chosen:", json.dumps(meta["chosen"]))
    print("saved  models to", MODELS)


if __name__ == "__main__":
    main()
