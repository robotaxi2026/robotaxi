"""T4.4 / T4.5: evaluate the forecasting models on the TEST split, decide H1, draw charts.

Metrics: MAE, RMSE, R² (plus WAPE = sum|error| / sum actual, a scale-free MAE).
Segments: time of day (night 0-6, AM peak 7-10, midday 10-16, PM peak 16-20, evening),
weekday vs weekend/holiday, high- and low-demand zones (top/bottom quartile of the
train-period zone mean).

H1 (protocol §2): XGBoost test MAE is at least 10% lower than the historical average's.

Outputs
  results/tables/model_comparison.csv, model_segments.csv, h1_decision.csv
  results/charts/ml_1_pred_vs_actual.png, ml_2_prediction_heatmap.png,
                 ml_3_feature_importance.png, ml_4_mae_by_segment.png

Usage:  python -m src.ml.evaluate_model
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import xgboost as xgb  # noqa: E402
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score  # noqa: E402

from src.analysis.baseline import BLUE, GRID, INK, INK2, ORANGE, SEQ, SURFACE, finish  # noqa: E402
from src.config import CHARTS, RAW_ZONES, TABLES  # noqa: E402
from src.ml.feature_engineering import FEATURES, TARGET, load_features  # noqa: E402
from src.ml.train_model import load_models, predict, xgb_frame  # noqa: E402

LABELS = {"historical_average": "Historical average", "ridge": "Ridge regression",
          "random_forest": "Random Forest", "xgboost": "XGBoost"}
FEATURE_LABELS = {
    "zone": "Zone", "hour": "Hour", "slot": "Half-hour of day", "dow": "Day of week",
    "is_weekend": "Weekend/holiday", "is_holiday": "Holiday", "lag_1": "Demand 30 min ago",
    "lag_2": "Demand 60 min ago", "lag_48": "Same time yesterday", "lag_336": "Same time last week",
    "roll_mean_3": "Mean of last 1.5 h", "roll_mean_6": "Mean of last 3 h",
    "roll_mean_48": "Mean of last 24 h", "dropoffs_lag_1": "Drop-offs 30 min ago",
    "zone_mean_train": "Zone's average demand",
}


def metrics(y, p) -> dict:
    return {"mae": mean_absolute_error(y, p), "rmse": mean_squared_error(y, p) ** 0.5,
            "r2": r2_score(y, p), "wape": np.abs(y - p).sum() / y.sum(), "n": len(y)}


def segments(test: pd.DataFrame) -> dict[str, pd.Series]:
    h = test["hour"]
    q = test["zone_mean_train"]
    hi, lo = q.quantile(0.75), q.quantile(0.25)
    return {
        "all": pd.Series(True, index=test.index),
        "night (00-06)": h < 6,
        "AM peak (07-10)": h.between(7, 9),
        "midday (10-16)": h.between(10, 15),
        "PM peak (16-20)": h.between(16, 19),
        "evening (20-24)": h >= 20,
        "weekday": test["is_weekend"] == 0,
        "weekend/holiday": test["is_weekend"] == 1,
        "high-demand zones (top 25%)": q >= hi,
        "low-demand zones (bottom 25%)": q <= lo,
    }


# --- charts -------------------------------------------------------------------------------

def chart_pred_vs_actual(test, preds, names):
    zones = [161, 79, 74]           # high (Midtown Center), nightlife (East Village), lower (East Harlem North)
    week = (test["time_window"] >= "2025-03-10") & (test["time_window"] < "2025-03-17")
    fig, axes = plt.subplots(len(zones), 1, figsize=(9, 7), sharex=True)
    for ax, z in zip(axes, zones):
        d = test[week & (test["zone"] == z)]
        ax.plot(d["time_window"], d[TARGET], color=BLUE, linewidth=1.4)
        ax.plot(d["time_window"], preds["xgboost"][d.index], color=ORANGE, linewidth=1.4)
        mae = mean_absolute_error(d[TARGET], preds["xgboost"][d.index])
        ax.text(0.005, 0.95, f"{names[z]} ({z}) · MAE {mae:.1f}", transform=ax.transAxes,
                va="top", fontsize=8.5, color=INK, fontweight="bold")
        ax.set_ylim(bottom=0)
        ax.set_ylabel("Pickups / 30 min")
    axes[0].legend(["Actual", "XGBoost forecast"], frameon=False, loc="upper right", ncol=2,
                   labelcolor=INK, fontsize=8.5)
    axes[-1].xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%a %d %b"))
    return finish(fig, "The forecast tracks daily peaks in very different zones",
                  "Actual vs XGBoost forecast, 30-minute pickups, test week Mon 10 – Sun 16 Mar 2025 · model forecast vs Observed demand",
                  top_in=0.8)


def chart_heatmap(test, preds, names):
    t = test.assign(pred=preds["xgboost"])
    act = t.groupby(["zone", "hour"])[TARGET].mean().unstack()
    prd = t.groupby(["zone", "hour"])["pred"].mean().unstack()
    order = act.sum(axis=1).sort_values(ascending=False).index[:25]
    vmax = max(act.loc[order].max().max(), prd.loc[order].max().max())
    fig = plt.figure(figsize=(10, 6.5))
    axes = [fig.add_axes((0.2, 0.09, 0.32, 0.76))]
    axes.append(fig.add_axes((0.54, 0.09, 0.32, 0.76), sharey=axes[0]))
    cax = fig.add_axes((0.885, 0.25, 0.015, 0.45))
    plt.setp(axes[1].get_yticklabels(), visible=False)
    for ax, mat, title in [(axes[0], act, "Actual"), (axes[1], prd, "XGBoost forecast")]:
        im = ax.imshow(mat.loc[order].to_numpy(), aspect="auto", cmap=SEQ, vmin=0, vmax=vmax)
        ax.set_title(title, fontsize=9.5, color=INK, loc="left")
        ax.set_xticks(range(0, 24, 3), [f"{h:02d}" for h in range(0, 24, 3)])
        ax.set_xlabel("Hour of day")
        ax.grid(False)
        for s in ax.spines.values():
            s.set_visible(False)
    axes[0].set_yticks(range(len(order)), [names[z] for z in order], fontsize=7.5)
    cb = fig.colorbar(im, cax=cax)
    cb.set_label("Average pickups per 30 min", color=INK2)
    cb.outline.set_visible(False)
    fig.text(0.015, 0.985, "Forecast and actual demand patterns match across zones and hours",
             fontsize=11, fontweight="bold", color=INK, va="top")
    fig.text(0.015, 0.95, "Average per zone and hour over the 24 test days · top 25 zones · same colour scale",
             fontsize=8.5, color=INK2, va="top")
    return fig


def chart_importance(shap_mean: pd.Series):
    s = shap_mean.sort_values()
    fig, ax = plt.subplots(figsize=(7, 5))
    bars = ax.barh([FEATURE_LABELS[f] for f in s.index], s.values, color=BLUE, height=0.65,
                   edgecolor=SURFACE, linewidth=1.5)
    ax.bar_label(bars, labels=[f"{v:.3f}" for v in s.values], color=INK, fontsize=7.5, padding=3)
    ax.set_xlabel("Mean |SHAP value| (log of expected pickups)")
    ax.grid(axis="y", visible=False)
    return finish(fig, "Recent demand drives the forecast most",
                  "Mean absolute TreeSHAP contribution per feature, 5,000 test rows · log scale (Poisson model)")


def chart_segments(seg: pd.DataFrame):
    order = [s for s in seg["segment"].unique() if s != "all"]
    ha = seg[seg.model == "historical_average"].set_index("segment").loc[order, "mae"]
    xg = seg[seg.model == "xgboost"].set_index("segment").loc[order, "mae"]
    y = np.arange(len(order))
    fig, ax = plt.subplots(figsize=(8, 5.2))
    ax.barh(y + 0.19, ha.values, height=0.36, color=BLUE, edgecolor=SURFACE, linewidth=1, label="Historical average")
    ax.barh(y - 0.19, xg.values, height=0.36, color=ORANGE, edgecolor=SURFACE, linewidth=1, label="XGBoost")
    for yi, (a, b) in enumerate(zip(ha.values, xg.values)):
        ax.text(max(a, b) + 0.15, yi, f"−{100 * (a - b) / a:.0f}%", va="center", fontsize=7.5, color=INK)
    ax.set_yticks(y, order)
    ax.invert_yaxis()
    ax.set_xlabel("Mean absolute error (pickups per 30 min)")
    ax.grid(axis="y", visible=False)
    ax.legend(frameon=False, loc="lower right", labelcolor=INK, fontsize=8.5)
    return finish(fig, "XGBoost beats the historical average in every segment",
                  "Test-split MAE by segment; label = XGBoost's error reduction vs historical average")


def main() -> None:
    feats = load_features()
    test = feats[feats["split"] == "test"].reset_index(drop=True)
    models, meta = load_models()
    zones = meta["zones"]
    names = pd.read_csv(RAW_ZONES / "taxi_zone_lookup.csv", index_col="LocationID")["Zone"]
    preds = {n: predict(n, m, test, zones) for n, m in models.items()}

    rows, seg_rows = [], []
    segs = segments(test)
    for n, p in preds.items():
        rows.append({"model": n, **metrics(test[TARGET], p),
                     "chosen_config": str(meta["chosen"].get(n, {})), "val_mae": meta["val_mae"][n]})
        for s, mask in segs.items():
            seg_rows.append({"model": n, "segment": s, **metrics(test.loc[mask, TARGET], p[mask.to_numpy()])})
    comp = pd.DataFrame(rows).round(4)
    seg = pd.DataFrame(seg_rows).round(4)
    comp.to_csv(TABLES / "model_comparison.csv", index=False)
    seg.to_csv(TABLES / "model_segments.csv", index=False)
    print(comp[["model", "mae", "rmse", "r2", "wape", "val_mae"]].to_string(index=False))

    ha_mae = comp.set_index("model").loc["historical_average", "mae"]
    xgb_mae = comp.set_index("model").loc["xgboost", "mae"]
    reduction = (ha_mae - xgb_mae) / ha_mae
    best = comp.sort_values("mae").iloc[0]["model"]
    h1 = pd.DataFrame([{
        "hypothesis": "H1: XGBoost test MAE >= 10% lower than historical average",
        "historical_average_mae": ha_mae, "xgboost_mae": xgb_mae,
        "reduction_pct": round(100 * reduction, 2), "threshold_pct": 10.0,
        "decision": "SUPPORTED" if reduction >= 0.10 else "REJECTED",
        "best_model": best, "evidence": "Observed demand vs model forecast (test split)",
    }])
    h1.to_csv(TABLES / "h1_decision.csv", index=False)
    print(f"\nH1: MAE reduction {100 * reduction:.1f}% (threshold 10%) -> {h1['decision'][0]}; best model: {best}")

    # Exact TreeSHAP from XGBoost itself (pred_contribs) on a sample of test rows.
    sample = test.sample(5000, random_state=meta["seed"])
    dm = xgb.DMatrix(xgb_frame(sample, zones), enable_categorical=True)
    contribs = models["xgboost"].get_booster().predict(dm, pred_contribs=True)[:, :-1]
    # count:poisson -> contributions are additive in log(expected pickups); report them as-is.
    shap_mean = pd.Series(np.abs(contribs).mean(axis=0), index=FEATURES)
    shap_mean.sort_values(ascending=False).rename("mean_abs_shap_log").rename_axis("feature").round(4) \
        .to_csv(TABLES / "feature_importance_shap.csv")

    charts = {
        "ml_1_pred_vs_actual": chart_pred_vs_actual(test, preds, names),
        "ml_2_prediction_heatmap": chart_heatmap(test, preds, names),
        "ml_3_feature_importance": chart_importance(shap_mean),
        "ml_4_mae_by_segment": chart_segments(seg),
    }
    for name, fig in charts.items():
        fig.savefig(CHARTS / f"{name}.png", facecolor=SURFACE)
        plt.close(fig)
    print(f"saved  {len(charts)} charts")


if __name__ == "__main__":
    main()
