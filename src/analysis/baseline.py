"""T3.1 / T3.2: observed baseline metrics and charts for Manhattan yellow-taxi demand.

Outputs
  results/tables/observed_baseline.csv       headline metrics, all labelled Observed
  results/tables/emissions_lower_bound.csv   CO2 of passenger miles only, labelled Estimated
  results/charts/baseline_1_zone_hour_heatmap.png
  results/charts/baseline_2_zone_map.png
  results/charts/baseline_3_hourly_profile.png
  results/charts/baseline_4_day_of_week.png
  results/charts/baseline_5_trip_distance.png
  results/charts/baseline_6_top_od_pairs.png

Usage:  python -m src.analysis.baseline
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from src.config import CHARTS, PROCESSED, RAW_ZONES, TABLES, load_config  # noqa: E402
from src.data.zones import load_zones  # noqa: E402
from src.metrics import emissions as em  # noqa: E402

# --- chart style: validated default palette (dataviz skill), light surface -------------
BLUE, ORANGE = "#257de0", "#f47230"          # categorical slots 1, 2
INK, INK2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"
BLUE_RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
SEQ = LinearSegmentedColormap.from_list("seq_blue", BLUE_RAMP)

plt.rcParams.update({
    "figure.dpi": 130, "savefig.dpi": 130, "font.size": 9,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "axes.titlecolor": INK,
    "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "axes.axisbelow": True,
})


def finish(fig, title: str, sub: str, top_in: float = 0.75):
    """Lay out the figure, then put the title and subtitle at the top-left of the figure."""
    h = fig.get_figheight()
    fig.tight_layout(rect=(0, 0, 1, 1 - top_in / h))
    fig.text(0.015, 1 - 0.12 / h, title, ha="left", va="top", color=INK, fontsize=11, fontweight="bold")
    fig.text(0.015, 1 - 0.40 / h, sub, ha="left", va="top", color=INK2, fontsize=8.5)
    return fig


def load_inputs():
    cfg = load_config()
    trips = pd.read_parquet(PROCESSED / "trips_clean.parquet", columns=[
        "pickup_time", "PULocationID", "DOLocationID", "trip_distance",
        "trip_duration_min", "passenger_count", "cbd_congestion_fee"])
    hourly = pd.read_csv(PROCESSED / "zone_hourly_demand.csv", parse_dates=["hour"])
    names = pd.read_csv(RAW_ZONES / "taxi_zone_lookup.csv", index_col="LocationID")["Zone"]
    holidays = pd.to_datetime(cfg["forecast"]["holidays"])
    return cfg, trips, hourly, names, holidays


def is_weekend(ts: pd.Series, holidays) -> pd.Series:
    return (ts.dt.day_of_week >= 5) | ts.dt.normalize().isin(holidays)


# --- T3.1 metrics --------------------------------------------------------------------

def observed_metrics(trips, hourly, holidays) -> pd.DataFrame:
    days = trips["pickup_time"].dt.normalize()
    n_days = days.nunique()
    daily = trips.groupby(days).size()
    wk = is_weekend(pd.Series(daily.index), holidays).to_numpy()
    city_hourly = hourly.groupby("hour")["pickups"].sum()
    by_zone = trips.groupby("PULocationID").size().sort_values(ascending=False)
    known_pax = trips["passenger_count"].dropna()
    rows = [
        ("Study period", f"{days.min().date()} to {days.max().date()}", ""),
        ("Days", n_days, "days"),
        ("Trips (Manhattan-internal)", len(trips), "trips"),
        ("Trips per day, mean", daily.mean(), "trips/day"),
        ("Trips per day, weekday mean", daily[~wk].mean(), "trips/day"),
        ("Trips per day, weekend/holiday mean", daily[wk].mean(), "trips/day"),
        ("Trips per hour, mean", city_hourly.mean(), "trips/hour"),
        ("Trips per hour, maximum", city_hourly.max(), "trips/hour"),
        ("Busiest hour", str(city_hourly.idxmax()), ""),
        ("Passenger-carrying hours", trips["trip_duration_min"].sum() / 60, "vehicle-hours"),
        ("Passenger-carrying miles", trips["trip_distance"].sum(), "miles"),
        ("Trip duration, mean", trips["trip_duration_min"].mean(), "min"),
        ("Trip duration, median", trips["trip_duration_min"].median(), "min"),
        ("Trip distance, mean", trips["trip_distance"].mean(), "miles"),
        ("Trip distance, median", trips["trip_distance"].median(), "miles"),
        ("Share of trips with passenger count recorded", len(known_pax) / len(trips), "fraction"),
        ("Passengers per trip, mean (where recorded)", known_pax[known_pax > 0].mean(), "passengers"),
        ("Share of trips charged CBD congestion fee", (trips["cbd_congestion_fee"] > 0).mean(), "fraction"),
        ("Share of pickups in top 10 zones", by_zone.head(10).sum() / len(trips), "fraction"),
        ("Busiest pickup zone (LocationID)", int(by_zone.index[0]), ""),
    ]
    df = pd.DataFrame(rows, columns=["metric", "value", "unit"])
    df["value"] = df["value"].map(lambda v: round(v, 3) if isinstance(v, (float, np.floating)) else v)
    df["evidence"] = "Observed"
    return df


def emissions_lower_bound(trips, cfg) -> pd.DataFrame:
    """CO2 of observed passenger miles only. Empty miles come from simulation later,
    so these are LOWER BOUNDS on fleet emissions."""
    e = cfg["energy"]
    miles = trips["trip_distance"].sum()
    n_days = trips["pickup_time"].dt.normalize().nunique()
    rows = [
        ("Gasoline taxi", f"{e['ice_gasoline_mpg']} mpg", em.ice_co2_kg(miles, e["ice_gasoline_mpg"])),
        ("Hybrid taxi", f"{e['ice_hybrid_mpg']} mpg", em.ice_co2_kg(miles, e["ice_hybrid_mpg"])),
        ("Electric taxi (NYC grid)", f"{e['ev_kwh_per_mile_assumed']} kWh/mi, eGRID2023 NYCW",
         em.ev_co2_kg_from_miles(miles)),
    ]
    df = pd.DataFrame(rows, columns=["vehicle", "assumption", "co2_kg_total"])
    df["passenger_miles"] = round(miles)
    df["co2_tonnes_total"] = (df["co2_kg_total"] / 1000).round(1)
    df["co2_tonnes_per_day"] = (df["co2_kg_total"] / 1000 / n_days).round(2)
    df["co2_g_per_passenger_mile"] = (1000 * df["co2_kg_total"] / miles).round(1)
    df["co2_kg_per_trip"] = (df["co2_kg_total"] / len(trips)).round(3)
    df["evidence"] = "Estimated (lower bound: passenger miles only, empty miles excluded)"
    return df.drop(columns="co2_kg_total")


# --- T3.2 charts ---------------------------------------------------------------------

def chart_heatmap(hourly, names, n_days):
    avg = hourly.assign(h=hourly["hour"].dt.hour).groupby(["zone", "h"])["pickups"].sum() / n_days
    mat = avg.unstack("h")
    mat = mat.loc[mat.sum(axis=1).sort_values(ascending=False).index]
    top = mat.head(30)
    fig, ax = plt.subplots(figsize=(8, 7.5))
    im = ax.imshow(top.to_numpy(), aspect="auto", cmap=SEQ, interpolation="nearest")
    ax.set_yticks(range(len(top)), [f"{names[z]} ({z})" for z in top.index], fontsize=7.5)
    ax.set_xticks(range(0, 24, 2), [f"{h:02d}" for h in range(0, 24, 2)])
    ax.set_xlabel("Hour of day")
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.02)
    cb.set_label("Average pickups per hour", color=INK2)
    cb.outline.set_visible(False)
    return finish(fig, "When and where taxis are hailed",
                  f"Top 30 of {len(mat)} Manhattan zones by pickups · 5 Jan – 31 Mar 2025 · Observed")


def chart_zone_map(trips, n_days):
    zones = load_zones()
    zones["daily"] = trips.groupby("PULocationID").size() / n_days
    fig, ax = plt.subplots(figsize=(7, 7.2))
    zones.plot(column="daily", cmap=SEQ, ax=ax, edgecolor=SURFACE, linewidth=0.8, legend=True,
               legend_kwds={"label": "Average pickups per day", "shrink": 0.5})
    ax.set_axis_off()
    # Label the top 3 zones in the open water west of the island, with leader lines.
    top = zones.sort_values("daily", ascending=False).head(3)
    label_x = -74.115
    top = top.assign(lat=top.geometry.representative_point().y).sort_values("lat", ascending=False)
    for i, (zid, row) in enumerate(top.iterrows()):
        p = row.geometry.representative_point()
        ax.annotate(f"{row['zone']}\n{row['daily']:,.0f} per day", (p.x, p.y),
                    xytext=(label_x, p.y + 0.012 * (1 - i)), textcoords="data",
                    fontsize=7.5, color=INK, va="center", ha="left",
                    arrowprops={"arrowstyle": "-", "color": INK2, "linewidth": 0.6})
    ax.set_xlim(-74.12, -73.90)
    return finish(fig, "Pickups concentrate in Midtown and the Upper East Side",
                  "Average daily pickups per taxi zone · Observed")


def chart_hourly_profile(trips, holidays):
    t = trips["pickup_time"]
    days = t.dt.normalize()
    wk = is_weekend(t, holidays)
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    for mask, color, label in [(~wk, BLUE, "Weekday"), (wk, ORANGE, "Weekend / holiday")]:
        prof = t[mask].dt.hour.value_counts().sort_index() / days[mask].nunique()
        ax.plot(prof.index, prof.values, color=color, linewidth=2)
        ax.text(23.3, prof.iloc[-1], label, color=INK, fontsize=8.5, va="center")
    ax.set_xlim(0, 23)
    ax.set_xticks(range(0, 24, 3), [f"{h:02d}:00" for h in range(0, 24, 3)])
    ax.set_ylim(bottom=0)
    ax.set_xlabel("Hour of day")
    ax.set_ylabel("Average pickups per hour")
    return finish(fig, "Weekdays peak at 6 pm; weekends run late into the night",
                  "Average pickups per hour, all Manhattan-internal trips · Observed")


def chart_day_of_week(trips):
    days = trips["pickup_time"].dt.normalize()
    daily = trips.groupby(days).size()
    by_dow = daily.groupby(daily.index.day_of_week).mean()
    labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    fig, ax = plt.subplots(figsize=(6.5, 3.4))
    bars = ax.bar(labels, by_dow.values / 1000, color=BLUE, width=0.6, edgecolor=SURFACE, linewidth=2)
    ax.bar_label(bars, labels=[f"{v / 1000:.0f}k" for v in by_dow.values], color=INK, fontsize=8, padding=2)
    ax.set_ylabel("Average trips per day (thousands)")
    ax.grid(axis="x", visible=False)
    return finish(fig, "Saturday is the busiest day, Monday the quietest",
                  "Average Manhattan-internal trips per day · Mondays include MLK Day and Presidents' Day · Observed")


def chart_distance(trips):
    d = trips["trip_distance"]
    fig, ax = plt.subplots(figsize=(7, 3.4))
    ax.hist(d[d <= 10], bins=np.arange(0, 10.25, 0.25), color=BLUE, edgecolor=SURFACE, linewidth=0.8)
    med = d.median()
    ax.axvline(med, color=INK, linewidth=1, linestyle="--")
    ax.text(med + 0.15, ax.get_ylim()[1] * 0.92, f"median {med:.2f} mi", color=INK, fontsize=8.5)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v / 1e3:,.0f}"))
    ax.set_xlabel("Trip distance (miles)")
    ax.set_ylabel("Trips (thousands)")
    ax.grid(axis="x", visible=False)
    share = (d > 10).mean()
    return finish(fig, "Most Manhattan taxi trips are short",
                  f"Passenger trip distance in 0.25-mile bins; {share:.1%} of trips over 10 mi not shown · Observed")


def chart_top_od(trips, names, n_days):
    od = trips.groupby(["PULocationID", "DOLocationID"]).size().sort_values(ascending=False).head(20) / n_days
    od = od.iloc[::-1]
    labels = [f"{names[o]} → {names[d]}" if o != d else f"Within {names[o]}" for o, d in od.index]
    fig, ax = plt.subplots(figsize=(7.5, 6))
    bars = ax.barh(labels, od.values, color=BLUE, height=0.65, edgecolor=SURFACE, linewidth=1.5)
    ax.bar_label(bars, labels=[f"{v:,.0f}" for v in od.values], color=INK, fontsize=7.5, padding=3)
    ax.set_xlabel("Average trips per day")
    ax.tick_params(axis="y", labelsize=7.5)
    ax.grid(axis="y", visible=False)
    return finish(fig, "The busiest routes are short hops between neighbouring zones",
                  "Top 20 origin–destination zone pairs by average daily trips · Observed")


def main() -> None:
    cfg, trips, hourly, names, holidays = load_inputs()
    n_days = trips["pickup_time"].dt.normalize().nunique()
    TABLES.mkdir(parents=True, exist_ok=True)
    CHARTS.mkdir(parents=True, exist_ok=True)

    metrics = observed_metrics(trips, hourly, holidays)
    metrics.to_csv(TABLES / "observed_baseline.csv", index=False)
    print(metrics[["metric", "value", "unit"]].to_string(index=False))

    lb = emissions_lower_bound(trips, cfg)
    lb.to_csv(TABLES / "emissions_lower_bound.csv", index=False)
    print("\n" + lb.drop(columns="evidence").to_string(index=False))

    charts = {
        "baseline_1_zone_hour_heatmap": chart_heatmap(hourly, names, n_days),
        "baseline_2_zone_map": chart_zone_map(trips, n_days),
        "baseline_3_hourly_profile": chart_hourly_profile(trips, holidays),
        "baseline_4_day_of_week": chart_day_of_week(trips),
        "baseline_5_trip_distance": chart_distance(trips),
        "baseline_6_top_od_pairs": chart_top_od(trips, names, n_days),
    }
    for name, fig in charts.items():
        fig.savefig(CHARTS / f"{name}.png", facecolor=SURFACE)
        plt.close(fig)
    print(f"\nsaved  {len(charts)} charts to {CHARTS}")


if __name__ == "__main__":
    main()
