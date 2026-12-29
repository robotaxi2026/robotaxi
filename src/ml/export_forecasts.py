"""T4.6: export test-period demand forecasts for the SUMO controller.

One row per (zone, 30-min window) in the test split (8-31 Mar 2025). The forecast for
window t uses only demand observed up to the end of window t-1, which a real dispatcher
would know in real time. Actual demand is deliberately NOT included, so the simulator
cannot accidentally use future information. (Experiment A's "perfect forecast" reads
the actual counts separately from zone_demand_30min.parquet.)

Forecasts are for FULL demand. The simulator, which replays a demand_sample_frac sample,
must scale them by that fraction.

Columns: time_window, zone, forecast_xgboost, forecast_historical_average

Usage:  python -m src.ml.export_forecasts
"""
from __future__ import annotations

import pandas as pd

from src.config import PROCESSED
from src.ml.feature_engineering import load_features
from src.ml.train_model import load_models, predict

OUT_PATH = PROCESSED / "forecasts_test.parquet"


def main() -> None:
    feats = load_features()
    test = feats[feats["split"] == "test"].reset_index(drop=True)
    models, meta = load_models()
    out = pd.DataFrame({
        "time_window": test["time_window"],
        "zone": test["zone"].astype("int16"),
        "forecast_xgboost": predict("xgboost", models["xgboost"], test, meta["zones"]).astype("float32"),
        "forecast_historical_average": predict("historical_average", models["historical_average"], test).astype("float32"),
    }).sort_values(["time_window", "zone"], ignore_index=True)
    out.to_parquet(OUT_PATH, index=False)
    print(f"saved  {OUT_PATH.name}: {len(out):,} rows ({out['zone'].nunique()} zones x "
          f"{out['time_window'].nunique()} windows, {out['time_window'].min()} .. {out['time_window'].max()})")


if __name__ == "__main__":
    main()
