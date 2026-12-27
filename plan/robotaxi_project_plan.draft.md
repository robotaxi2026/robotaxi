# Predictive Demand Forecasting and Fleet Optimization for Sustainable Robotaxi Transportation: A Data-Driven Simulation Study of Manhattan - Project Plan

## 1. Project overview

I recommend developing this project around **Manhattan, New York City**, using publicly available NYC taxi trip records as the foundation for demand analysis and SUMO (Simulation of Urban Mobility) as the transportation simulation environment.

This creates a coherent research project with real-world data, machine learning, mathematical optimization, and transportation simulation.

The project will investigate whether an intelligently managed fleet of electric robotaxis can serve approximately the same passenger demand as conventional taxis while using fewer vehicles, reducing empty driving, and lowering energy consumption and emissions.

### 1.1 Proposed research title

**Predictive Demand Forecasting and Fleet Optimization for Sustainable Robotaxi Transportation: A Data-Driven Simulation Study of Manhattan**

Alternative shorter title:

**Can Fewer Robotaxis Serve the Same Demand? Machine Learning-Based Fleet Optimization and Emissions Reduction in Manhattan**

### 1.2 Research question

Can machine learning-based demand forecasting and intelligent vehicle dispatching reduce the number of vehicles required to serve Manhattan's taxi demand while maintaining passenger service quality and reducing energy consumption and CO₂ emissions?

### 1.3 Research hypothesis

A robotaxi fleet using predictive demand forecasting and optimized vehicle repositioning will be able to serve the same passenger demand with fewer vehicles, higher utilization, fewer empty miles, and lower operational emissions than a conventional reactive taxi fleet.

The hypothesis will be tested through controlled simulations using historical Manhattan taxi demand.

### 1.4 Specific research objectives

| ID | Objective | Expected outcome |
|---|---|---|
| O1 | Analyze conventional taxi operations | Baseline utilization and emissions |
| O2 | Forecast passenger demand | Zone-level demand prediction model |
| O3 | Develop intelligent dispatching | Predictive vehicle allocation algorithm |
| O4 | Optimize fleet size | Minimum fleet needed for target service |
| O5 | Simulate transportation operations | Comparative SUMO simulation |
| O6 | Evaluate environmental impact | Energy and CO₂ reduction estimates |

## 2. Overall research methodology

The project should follow a seven-phase methodology.

1. **Phase 1 — Research foundation:** Literature review, research questions, assumptions, and experimental design.
2. **Phase 2 — Data acquisition and preparation:** Download NYC taxi data, prepare Manhattan geography, and construct demand datasets.
3. **Phase 3 — Baseline transportation analysis:** Calculate taxi utilization, empty mileage, idle time, energy consumption, and emissions.
4. **Phase 4 — Machine learning development:** Train and evaluate zone-level passenger demand forecasting models.
5. **Phase 5 — Robotaxi dispatching and optimization:** Develop reactive and predictive dispatching algorithms and optimize fleet size.
6. **Phase 6 — SUMO simulation and experiments:** Simulate different fleet configurations under identical passenger demand.
7. **Phase 7 — Results and scientific reporting:** Analyze findings, validate the hypothesis, and prepare the research paper.

The most important design principle is to separate three questions:

1. What inefficiencies exist in conventional taxi operations?
2. How much can predictive dispatching improve fleet operations?
3. How much additional improvement comes from replacing conventional vehicles with electric robotaxis?

This separation will help establish which technology or strategy actually produces the improvements.

## 3. Phase 1 — Research foundation and experimental design

**Estimated duration: 1 week**

### 3.1 Review related research

Research the following five areas:

| Research area | What to investigate |
|---|---|
| Taxi utilization | Empty mileage, waiting time, occupancy, fleet efficiency |
| Demand prediction | ML-based spatiotemporal passenger demand forecasting |
| Vehicle repositioning | Predictive positioning of idle vehicles |
| Fleet optimization | Minimum fleet size and dispatch algorithms |
| Transportation emissions | Energy consumption and vehicle-related emissions |

Look particularly for studies involving:

- NYC taxi demand forecasting.
- Autonomous mobility-on-demand systems.
- Shared autonomous vehicle fleet optimization.
- Electric vehicle fleet energy consumption.
- SUMO-based urban mobility simulation.

The literature review should identify what existing research has accomplished and what your experiment will independently investigate.

### 3.2 Define the experimental scenarios

I recommend five scenarios rather than only three. This allows you to isolate the impact of vehicle electrification and intelligent dispatching.

| Scenario | Vehicle type | Dispatch strategy | Purpose |
|---|---|---|---|
| S0 | Conventional gasoline taxi | Historical/reactive baseline | Establish reference |
| S1 | Electric taxi | Reactive | Measure electrification effect |
| S2 | Electric robotaxi | Reactive | Measure autonomous fleet assumptions |
| S3 | Electric robotaxi | ML predictive dispatch | Measure predictive dispatch benefit |
| S4 | Electric robotaxi | ML predictive + optimized fleet size | Measure combined optimization benefit |

Important: S0 should be treated as a calibrated conventional operating baseline, not as a claim that every real NYC taxi uses precisely the same dispatch system.

The S1 and S2 distinction is also important. If the simulation gives both identical travel and dispatch behavior, they can be combined. Otherwise, autonomous vehicle operating assumptions should be explicitly defined.

### 3.3 Establish controlled experimental conditions

All scenarios should use:

- The same historical passenger request records.
- The same geographic boundaries.
- The same passenger demand.
- The same road network.
- Comparable vehicle capacity.
- Consistent vehicle availability assumptions.
- Comparable passenger service requirements.

The primary experiment should hold demand constant and change the fleet-management strategy.

This makes the comparison scientifically meaningful.

### 3.4 Define service-level requirements

For example, establish an initial service target:

- At least 95% of passenger requests served.
- Average passenger waiting time below 5 minutes.
- Maximum passenger waiting time threshold defined in advance.
- No vehicle assigned to overlapping trips.
- Vehicles must be physically capable of reaching assigned pickup locations.

These are proposed experimental thresholds, not established facts about current NYC taxi performance. They should be tested for sensitivity.

**Deliverable:** A research protocol documenting the hypothesis, scenarios, metrics, and assumptions.

## 4. Phase 2 — Data acquisition and preparation

**Estimated duration: 2–3 weeks**

This is one of the most important phases. The quality of the research depends heavily on the quality of the underlying transportation data.

### 4.1 Select the primary dataset

**Primary dataset: NYC Taxi and Limousine Commission Trip Record Data**

Official source: https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page

This is the recommended foundation because it provides actual historical taxi trip records with timestamps, pickup/drop-off locations, and trip characteristics.

I recommend starting with **yellow taxi records**, rather than combining yellow taxis, green taxis, and for-hire vehicles immediately.

Reasons:

- Easier to manage the data.
- More consistent operating characteristics.
- Simpler research methodology.
- Easier to explain the experimental assumptions.

Start with three consecutive months of yellow taxi data, such as January–March of a selected year. You can later expand to six or twelve months to test seasonal effects.

The project should use a historical period with sufficiently complete and consistent data. Check the available schema and data quality before committing to a period.

### 4.2 Additional datasets

| Dataset | Source | Purpose |
|---|---|---|
| Taxi trips | NYC TLC | Passenger demand and historical operations |
| Road network | OpenStreetMap | Road distances and travel routes |
| Geographic zones | NYC TLC taxi zones | Spatial demand aggregation |
| Weather | NOAA or other public weather source | Optional demand features |
| Electricity emissions | EPA eGRID | Estimate grid-related emissions |
| Vehicle efficiency | Published EV specifications or research | Estimate electricity consumption |

Useful links:

- NYC TLC trip data: https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page
- NYC taxi zone maps: https://www.nyc.gov/site/tlc/about/taxi-zone-maps.page
- OpenStreetMap: https://www.openstreetmap.org/
- EPA eGRID: https://www.epa.gov/egrid
- NOAA climate data: https://www.ncei.noaa.gov/

### 4.3 Understand the important taxi fields

| Field | Meaning | Usage |
|---|---|---|
| `tpep_pickup_datetime` | Passenger pickup time | Demand timing |
| `tpep_dropoff_datetime` | Passenger drop-off time | Trip duration |
| `PULocationID` | Pickup taxi zone | Pickup demand |
| `DOLocationID` | Drop-off taxi zone | Destination demand |
| `trip_distance` | Recorded trip distance | Passenger mileage |
| `passenger_count` | Passenger count | Passenger volume |
| `fare_amount` | Fare amount | Optional economic analysis |

Note that TLC trip records do not normally provide the complete vehicle GPS trajectory or all periods when a vehicle was idle.

Therefore, distinguish between:

- Observed passenger trip time.
- Observed passenger trip distance.
- Estimated empty driving.
- Estimated idle time.

Do not treat the gap between two passenger trips as entirely idle time. The vehicle might have been driving empty, waiting, or performing another activity.

### 4.4 Download and clean the dataset

I recommend Python and Pandas.

Install the required libraries:

```bash
pip install pandas numpy pyarrow
pip install geopandas shapely
pip install matplotlib seaborn
pip install scikit-learn
```

**Step 1 — Download monthly files**

Download the selected monthly TLC Parquet files.

**Step 2 — Load the data**

```python
import pandas as pd

df = pd.read_parquet("yellow_tripdata.parquet")

print(df.shape)
print(df.columns)
print(df.head())
```

**Step 3 — Select relevant columns**

```python
columns = [
    "tpep_pickup_datetime",
    "tpep_dropoff_datetime",
    "PULocationID",
    "DOLocationID",
    "trip_distance",
    "passenger_count"
]

df = df[columns].copy()
```

**Step 4 — Clean the data**

Remove records with:

- Missing pickup or drop-off timestamps.
- Invalid pickup or drop-off zones.
- Zero or negative trip duration.
- Negative or zero trip distance, where inappropriate.
- Implausibly long trip duration or distance.
- Records outside the chosen geographic boundary.

Set defensible filtering thresholds and document them rather than arbitrarily deleting inconvenient records.

**Step 5 — Create trip duration**

```python
df["pickup_time"] = pd.to_datetime(
    df["tpep_pickup_datetime"]
)

df["dropoff_time"] = pd.to_datetime(
    df["tpep_dropoff_datetime"]
)

df["trip_duration_min"] = (
    df["dropoff_time"] - df["pickup_time"]
).dt.total_seconds() / 60
```

**Step 6 — Filter Manhattan trips**

Use NYC TLC taxi zone lookup data to identify Manhattan zones.

For the main Manhattan experiment, include trips with Manhattan pickups and drop-offs within your chosen study boundary. Decide separately how to treat trips crossing the boundary.

This is important because excluding trips that leave Manhattan could distort the demand distribution.

### 4.5 Construct geographic demand zones

Use the existing NYC taxi zone system initially.

I recommend starting with approximately 60–70 Manhattan taxi zones, subject to the exact zone lookup and boundary selection.

Do not start by dividing Manhattan into hundreds of small grid cells. Many cells may have insufficient historical observations.

Later, you can investigate alternative spatial resolutions as an extension.

For each zone, calculate:

- Total passenger pickups.
- Total passenger drop-offs.
- Average hourly demand.
- Weekday demand.
- Weekend demand.
- Peak-period demand.
- Average trip duration.
- Average trip distance.

### 4.6 Aggregate demand by time window

Start with 30-minute windows.

A sample aggregation:

```python
df["time_window"] = df["pickup_time"].dt.floor("30min")

demand = (
    df.groupby(["time_window", "PULocationID"])
      .size()
      .reset_index(name="pickup_demand")
)
```

Example structure (illustrative values, not actual measurements):

| Date | Hour | Zone | Passenger pickups |
|---|---:|---|---:|
| Jan 5 | 08:00 | Midtown | 125 |
| Jan 5 | 08:30 | Midtown | 142 |
| Jan 5 | 08:00 | Upper East Side | 65 |
| Jan 5 | 08:30 | Upper East Side | 72 |

### 4.7 Expected data outputs

| File | Contents |
|---|---|
| `trips_clean.parquet` | Cleaned passenger trips |
| `taxi_zones.geojson` | Geographic taxi zones |
| `zone_demand_30min.parquet` | Zone-level demand |
| `zone_hourly_demand.csv` | Hourly demand |
| `zone_daily_demand.csv` | Daily demand |
| `trip_statistics.csv` | Descriptive trip statistics |

**Deliverable:** A reproducible data preparation pipeline and a cleaned Manhattan taxi demand dataset.

## 5. Phase 3 — Baseline taxi utilization and emissions analysis

**Estimated duration: 2 weeks**

This phase answers the first major scientific question:

**How efficiently are conventional taxi vehicles being utilized, and how much vehicle activity is potentially wasted?**

### 5.1 Calculate passenger-carrying time

For each trip:

\[
T_{passenger}=T_{dropoff}-T_{pickup}
\]

Total passenger-carrying time:

\[
T_{total}=\sum_{i=1}^{N}T_{passenger,i}
\]

### 5.2 Calculate passenger-carrying mileage

\[
D_{passenger}=\sum_{i=1}^{N}D_i
\]

This gives you the observed passenger-carrying mileage in the dataset.

### 5.3 Estimate empty mileage

This is more challenging.

The TLC data does not provide all empty vehicle movements.

There are two approaches:

**Approach A — Direct trip-to-trip estimation**

For a vehicle with identifiable consecutive trips, estimate the distance between the previous drop-off location and the next pickup location using the road network.

However, standard public trip records generally do not include a stable vehicle identifier suitable for reliably reconstructing every vehicle's complete trip sequence.

**Approach B — Simulation-based estimation**

Use a dispatch simulator to estimate empty travel distances between passenger drop-offs and subsequent pickups.

I recommend Approach B as the main methodology.

It is more consistent with the later robotaxi simulation and allows you to compare different dispatch strategies.

### 5.4 Estimate idle time

Calculate the time between successive trips only where a valid vehicle identity and trip sequence are available.

If the dataset does not support that, estimate idle time within the simulation.

Avoid claiming that all time outside passenger trips represents idle time.

### 5.5 Define utilization metrics

Passenger-time utilization:

\[
U_t=\frac{T_{passenger}}{T_{available}}\times100\%
\]

Passenger-mile utilization:

\[
U_d=\frac{D_{passenger}}
{D_{passenger}+D_{empty}}\times100\%
\]

Empty mileage ratio:

\[
R_{empty}=\frac{D_{empty}}
{D_{passenger}+D_{empty}}\times100\%
\]

These metrics measure different aspects of fleet performance and should not be treated as interchangeable.

### 5.6 Calculate baseline emissions

For conventional gasoline taxis:

\[
E_{CO_2}=D_{total}\times EF_{gasoline}
\]

Where:

- \(D_{total}\) = total vehicle miles.
- \(EF_{gasoline}\) = fuel-related CO₂ emissions per mile.

For electric robotaxis:

\[
E_{electric}=D_{total}\times e_{vehicle}
\]

Where:

- \(e_{vehicle}\) = electricity consumption per mile in kWh/mile.

Then:

\[
E_{CO_2,EV}=E_{electric}\times EF_{grid}
\]

Where \(EF_{grid}\) is the applicable electricity emissions factor.

Use consistent units and clearly state whether your emissions estimate includes only operational emissions or also vehicle manufacturing and battery production.

### 5.7 Baseline analysis visualizations

Create these six charts:

1. **Demand heatmap:** Demand by zone and hour.
2. **Geographic demand:** Pickup density across Manhattan.
3. **Hourly demand:** Peak and off-peak patterns.
4. **Vehicle utilization:** Passenger versus empty mileage.
5. **Emissions:** Gasoline versus electric vehicle estimates.
6. **Temporal patterns:** Weekday and weekend differences.

**Deliverable:** A baseline report showing Manhattan taxi demand patterns, observed passenger activity, and clearly labeled estimates of empty driving, idle time, and emissions.

## 6. Phase 4 — Machine learning passenger demand prediction

**Estimated duration: 2–3 weeks**

This is the first major machine learning component.

The goal is to predict how many passenger pickup requests will occur in each Manhattan zone during a future time window.

### 6.1 Define the prediction problem

I recommend starting with:

- Geographic unit: NYC taxi zones.
- Prediction interval: 30 minutes.
- Prediction horizon: 30–60 minutes into the future.
- Prediction target: Number of passenger pickups in each zone.

The model should answer:

> Given historical passenger demand and current temporal conditions, how many new passenger requests are likely to occur in each zone during the next 30 minutes?

Mathematically:

\[
\hat{D}_{z,t+1}=f(X_{z,t})
\]

Where:

- \(z\) = geographic zone.
- \(t\) = current time window.
- \(\hat{D}\) = predicted demand.
- \(X\) = historical and contextual features.

### 6.2 Feature engineering

| Feature | Description |
|---|---|
| `zone_id` | Geographic zone identifier |
| `hour` | Hour of day |
| `day_of_week` | Day of week |
| `is_weekend` | Weekend indicator |
| `is_holiday` | Holiday indicator |
| `demand_previous_30min` | Demand in previous window |
| `demand_previous_60min` | Demand one hour ago |
| `demand_previous_24h` | Demand at the same time yesterday |
| `demand_previous_7d` | Demand at the same time last week |
| `rolling_mean_3` | Average demand over previous three windows |
| `rolling_mean_6` | Average demand over previous six windows |
| `rolling_mean_48` | Average demand over previous 24 hours |

Add weather conditions later if time permits.

Important: Features must only use information available at prediction time. Rolling averages must be shifted appropriately to avoid using the target period's demand.

### 6.3 Establish baseline models

Before using advanced ML, establish simple comparison models.

- **Model A — Historical average:** Predict demand based on the average demand for that zone and time of day.
- **Model B — Linear regression:** Model demand as a function of time and historical demand.
- **Model C — Random Forest:** Capture nonlinear relationships between time, location, and previous demand.
- **Model D — XGBoost:** Capture more complex patterns and interactions.

I recommend XGBoost as the primary model, with historical average and Random Forest as comparison models.

### 6.4 Train and evaluate the models

Use chronological splitting rather than random splitting.

| Dataset | Time period | Purpose |
|---|---|---|
| Training | First 70% of chronological observations | Model training |
| Validation | Next 15% | Hyperparameter selection |
| Testing | Final 15% | Final evaluation |

The exact periods should be adjusted based on the dataset coverage.

Mean Absolute Error:

\[
MAE=\frac{1}{N}\sum_{i=1}^{N}|y_i-\hat{y}_i|
\]

Root Mean Squared Error:

\[
RMSE=\sqrt{\frac{1}{N}\sum_{i=1}^{N}(y_i-\hat{y}_i)^2}
\]

Coefficient of determination:

\[
R^2=1-\frac{\sum(y_i-\hat{y}_i)^2}
{\sum(y_i-\bar{y})^2}
\]

For count-based demand prediction, MAE and RMSE should be the primary metrics. R² is supplementary.

Also evaluate performance separately during:

- Morning peak.
- Afternoon peak.
- Evening peak.
- Overnight periods.
- Weekdays.
- Weekends.
- High-demand zones.
- Low-demand zones.

### 6.5 Model implementation

Suggested Python libraries:

```bash
pip install scikit-learn xgboost joblib
```

Illustrative training code:

```python
from xgboost import XGBRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.metrics import mean_squared_error

model = XGBRegressor(
    n_estimators=300,
    max_depth=6,
    learning_rate=0.05,
    subsample=0.8,
    colsample_bytree=0.8,
    objective="reg:squarederror",
    random_state=42
)

model.fit(X_train, y_train)

predictions = model.predict(X_test)

mae = mean_absolute_error(y_test, predictions)
rmse = mean_squared_error(
    y_test, predictions
) ** 0.5

print("MAE:", mae)
print("RMSE:", rmse)
```

The hyperparameters above are starting values, not assumed optimal settings.

### 6.6 Analyze feature importance

Identify which factors contribute most to demand prediction.

For example:

- Historical demand.
- Time of day.
- Day of week.
- Geographic zone.
- Recent demand changes.

Use feature importance or SHAP analysis to explain model behavior.

This is valuable for a science project because it provides insight into why the model makes its predictions, not just how accurate they are.

### 6.7 Expected outputs

1. Trained demand forecasting model.
2. Model comparison table.
3. Prediction-versus-actual chart.
4. Demand prediction heatmap.
5. Feature importance chart.
6. Model performance analysis.

**Deliverable:** A validated ML model that predicts future passenger demand for each Manhattan taxi zone.

## 7. Phase 5 — Robotaxi dispatching and fleet optimization

**Estimated duration: 3 weeks**

This is arguably the most important technical component of the project.

A demand prediction model alone does not make transportation more efficient.

The project must demonstrate how predictions can change the actual allocation and movement of vehicles.

### 7.1 Design the robotaxi dispatching architecture

The proposed system will have four main components:

1. Demand prediction engine.
2. Vehicle availability and location manager.
3. Dispatching and repositioning optimizer.
4. Fleet performance and emissions tracker.

The demand prediction model periodically predicts future requests in each zone.

The optimization engine then determines how many idle vehicles should be moved to each zone.

### 7.2 Define the vehicle state

Each simulated robotaxi should have the following attributes:

```python
vehicle = {
    "vehicle_id": 1,
    "current_zone": 161,
    "status": "available",
    "battery_level": 0.85,
    "current_passenger": None,
    "next_available_time": None,
    "total_distance": 0,
    "passenger_distance": 0,
    "empty_distance": 0
}
```

Possible vehicle states:

- Available.
- Assigned to pickup.
- Traveling to pickup.
- Carrying passenger.
- Repositioning.
- Charging.

For the initial MVP, charging can be excluded or simplified, but the assumption should be explicit.

### 7.3 Develop a reactive dispatching algorithm

This will serve as the control group.

When a new passenger request arrives:

1. Identify all available vehicles.
2. Calculate travel time from each vehicle to the passenger.
3. Select the vehicle with the lowest feasible pickup travel time.
4. Assign the vehicle.
5. Update its availability after the passenger trip.
6. Record empty mileage and passenger waiting time.

Pseudocode:

```text
FOR each incoming passenger request:

    Find available vehicles

    Calculate travel time to pickup
    for each available vehicle

    Select vehicle with minimum travel time

    Assign vehicle to passenger

    Update vehicle state

    Record:
        pickup waiting time
        empty travel distance
        passenger travel distance
```

### 7.4 Develop predictive vehicle repositioning

For each future time window, the model predicts demand in each zone.

The dispatching system then estimates the number of vehicles required in each zone.

Illustrative demand forecast:

| Zone | Predicted requests | Available vehicles | Target allocation |
|---|---:|---:|---:|
| Midtown | 40 | 10 | 25 |
| Upper East Side | 15 | 20 | 12 |
| Lower Manhattan | 30 | 8 | 20 |
| Upper West Side | 10 | 15 | 8 |

These are hypothetical values for explaining the method, not predictions from the dataset.

The system identifies zones with insufficient vehicles and zones with excess idle vehicles.

It then repositions vehicles before demand arrives.

### 7.5 Calculate vehicle allocation

A simple initial allocation formula is:

\[
V_z=\frac{\hat{D}_z}{\sum_j\hat{D}_j}\times V_{available}
\]

Where:

- \(V_z\) = target number of vehicles in zone \(z\).
- \(\hat{D}_z\) = predicted demand in zone \(z\).
- \(V_{available}\) = number of available vehicles.

This provides a demand-proportional starting point.

However, it should not be your final algorithm because it ignores:

- Existing vehicle locations.
- Road-network travel times.
- Vehicles already committed to trips.
- Expected trip duration.
- Geographic accessibility.
- Passenger pickup waiting time.

A more advanced version should optimize assignments using road-network travel costs.

### 7.6 Develop a repositioning optimization model

Define:

\[
x_{ij}=\text{Number of idle vehicles moved from zone }i
\text{ to zone }j
\]

A simple objective function is:

\[
\min \sum_i\sum_j x_{ij}C_{ij}
\]

Where \(C_{ij}\) represents the repositioning cost from zone \(i\) to zone \(j\).

The cost could combine:

- Empty travel distance.
- Travel time.
- Estimated energy consumption.

For example:

\[
C_{ij}=\alpha D_{ij}+\beta T_{ij}
\]

Where:

- \(D_{ij}\) = road distance.
- \(T_{ij}\) = road travel time.
- \(\alpha,\beta\) = weighting parameters.

The optimizer must respect:

- Vehicle availability.
- Maximum number of vehicles that can move.
- Zone-level target allocation.
- Vehicle movement feasibility.

You can implement the initial optimizer using linear programming or a greedy allocation algorithm.

Suggested libraries:

```bash
pip install scipy pulp
```

I recommend beginning with a greedy allocation algorithm and adding linear programming only after the basic system works.

### 7.7 Optimize the fleet size

This should be a central research experiment.

Test different fleet sizes:

\[
F\in\{100,150,200,250,300,350,400\}
\]

These are example experiment values, not claims about the actual required Manhattan fleet.

For each fleet size, run the same demand simulation and record:

- Requests served.
- Requests rejected or unserved.
- Average waiting time.
- 90th percentile waiting time.
- Empty mileage.
- Passenger mileage.
- Energy consumption.
- Emissions.

Define the minimum feasible fleet size:

\[
F_{min}=\min\{F:\text{Service constraints are satisfied}\}
\]

For example, service constraints might require:

\[
ServiceRate\geq95\%
\]

and:

\[
AverageWaitingTime\leq5\text{ minutes}
\]

The resulting minimum fleet size is only meaningful relative to the demand period, geographic boundary, service requirements, and operating assumptions.

### 7.8 Important advanced extension: Battery management

An electric robotaxi has a constraint that conventional taxi simulations do not necessarily need to consider.

Vehicles must have sufficient battery energy to:

- Travel to the passenger.
- Complete the passenger trip.
- Reposition afterward.
- Reach a charging station when necessary.

A simplified battery model is:

\[
SOC_{new}=SOC_{old}-
\frac{E_{trip}}{E_{battery}}
\]

Where SOC is battery state of charge.

I recommend initially using a fixed energy consumption per mile and a minimum battery threshold.

Charging station location optimization can be an optional extension rather than a core requirement.

**Deliverable:** Two working dispatching strategies, a predictive repositioning algorithm, and a fleet-size optimization model.

## 8. Phase 6 — SUMO transportation simulation

**Estimated duration: 3–4 weeks**

I recommend using SUMO (Simulation of Urban Mobility) as the transportation simulation environment.

Official website: https://sumo.dlr.de/docs/

SUMO will allow you to model road networks, vehicle movements, traffic interactions, travel times, and emissions.

### 8.1 Generate the Manhattan road network

Use OpenStreetMap data to create the road network.

Recommended tool: SUMO's OSM import tools.

Official documentation: https://sumo.dlr.de/docs/Networks/Import/OpenStreetMap.html

Suggested steps:

1. Download the Manhattan road network from OpenStreetMap.
2. Import it into SUMO using `netconvert`.
3. Inspect the resulting network using SUMO-GUI.
4. Check intersections, traffic lights, and road connectivity.
5. Remove unsuitable roads or irrelevant network elements.
6. Validate representative routes between selected taxi zones.

Start with a smaller study area, such as Midtown Manhattan, before expanding to all of Manhattan.

### 8.2 Connect taxi zones to the SUMO road network

NYC taxi zones are geographic polygons, whereas SUMO vehicles operate on road edges and junctions.

You need a mapping between them.

Suggested method:

1. Load the taxi zone GeoJSON.
2. Load the SUMO network.
3. Find valid road edges within each zone.
4. Select representative pickup and drop-off edges.
5. Map each passenger request to a valid pickup and drop-off edge.

You should avoid simply placing vehicles at zone centroids because centroids may not lie on a valid road.

A representative road edge or a randomly selected valid edge within the zone is more realistic.

### 8.3 Generate passenger demand

Convert the cleaned taxi data into passenger requests.

Each request should contain:

```python
request = {
    "request_id": 10001,
    "request_time": "08:15:00",
    "pickup_zone": 161,
    "dropoff_zone": 237,
    "pickup_edge": "edge_123",
    "dropoff_edge": "edge_456",
    "passenger_count": 1
}
```

The pickup and drop-off edge values are illustrative placeholders.

For the initial simulation, use actual historical request times and origin/destination zones.

This is preferable to generating completely artificial demand.

### 8.4 Generate robotaxi vehicles

Create a fleet with configurable parameters.

| Parameter | Example initial assumption |
|---|---|
| Vehicle type | Electric passenger vehicle |
| Passenger capacity | 4 |
| Initial fleet size | Variable |
| Energy consumption | 0.25 kWh/mile |
| Battery capacity | 60 kWh |
| Initial SOC | 90% |
| Minimum SOC | 15% |

These are illustrative modeling assumptions. Conduct sensitivity tests rather than treating them as universal vehicle specifications.

### 8.5 Connect SUMO to Python

Use TraCI, the SUMO Traffic Control Interface.

Official documentation: https://sumo.dlr.de/docs/TraCI.html

TraCI allows Python to:

- Start and control the simulation.
- Insert vehicles.
- Retrieve vehicle positions.
- Retrieve vehicle speeds.
- Assign vehicle routes.
- Change vehicle states.
- Collect traffic and vehicle statistics.

Illustrative code:

```python
import traci

traci.start([
    "sumo",
    "-c", "manhattan.sumocfg"
])

while traci.simulation.getMinExpectedNumber() > 0:

    traci.simulationStep()

    vehicle_ids = traci.vehicle.getIDList()

    for vehicle_id in vehicle_ids:

        position = traci.vehicle.getPosition(
            vehicle_id
        )

        speed = traci.vehicle.getSpeed(
            vehicle_id
        )

        print(vehicle_id, position, speed)

traci.close()
```

This is only a basic connection example. The actual simulation needs an event-management layer to process passenger requests, assignments, and vehicle state changes.

### 8.6 Build the simulation controller

The architecture should look like this:

1. Historical taxi requests: pickup time, origin, destination.
2. Python simulation controller: request generator, fleet manager, dispatch algorithm.
3. SUMO and TraCI: road network, vehicle movement, traffic interactions.
4. Performance data collection: waiting time, mileage, energy, CO₂, utilization.
5. Experimental analysis: scenario comparisons, fleet size, emissions reduction.

The Python controller should be responsible for the robotaxi business logic. SUMO should be responsible for road-network movement and traffic simulation.

### 8.7 Configure SUMO emissions modeling

SUMO supports vehicle emission models, including electric vehicle energy modeling and conventional vehicle emissions.

Documentation:

- SUMO emission models: https://sumo.dlr.de/docs/Models/Emissions.html
- SUMO electric vehicle model: https://sumo.dlr.de/docs/Models/Electric.html

For conventional vehicles, configure an appropriate vehicle emission class.

For electric vehicles, collect energy consumption and convert electricity consumption into grid-related CO₂ emissions using an appropriate electricity emissions factor.

Be careful not to interpret zero tailpipe emissions as zero total operational emissions.

### 8.8 Validate the simulation

Before running the full experiment, verify:

- Passenger requests are generated at the correct times.
- Vehicles follow valid routes.
- Vehicles cannot accept two simultaneous trips.
- Passenger pickup and drop-off events occur correctly.
- Vehicle availability updates correctly.
- Empty mileage is recorded.
- Energy consumption is recorded.
- No impossible vehicle movements occur.

Start with 100 requests and 10 vehicles in a small study area.

Then expand to larger simulations.

**Deliverable:** A functioning Manhattan robotaxi simulation connected to historical demand and Python-based dispatching algorithms.

## 9. Phase 7 — Experimental design and hypothesis validation

**Estimated duration: 2 weeks**

This phase transforms the technical implementation into scientific research.

You are not simply demonstrating that a robotaxi simulation works. You are testing whether a specific optimization strategy produces measurable improvements.

### 9.1 Main experiment

Run all five scenarios using identical passenger demand.

For example:

| Fleet size | S0 | S1 | S2 | S3 | S4 |
|---:|---|---|---|---|---|
| 100 | Test | Test | Test | Test | Test |
| 150 | Test | Test | Test | Test | Test |
| 200 | Test | Test | Test | Test | Test |
| 250 | Test | Test | Test | Test | Test |
| 300 | Test | Test | Test | Test | Test |
| 350 | Test | Test | Test | Test | Test |

The fleet sizes should be adjusted after a pilot run so that they cover the range from insufficient capacity to adequate capacity.

### 9.2 Primary evaluation metrics

| Metric | Measurement | Desired direction |
|---|---|---|
| Minimum fleet size | Vehicles needed to meet service targets | Lower |
| Service rate | Percentage of requests served | Higher |
| Average waiting time | Minutes per passenger | Lower |
| P90 waiting time | 90th percentile waiting time | Lower |
| Empty mileage | Miles without passengers | Lower |
| Passenger mileage | Miles with passengers | Maintain |
| Vehicle utilization | Passenger-serving time / available time | Higher |
| Energy consumption | kWh per passenger trip | Lower |
| CO₂ emissions | kg CO₂ per passenger trip | Lower |

Use per-passenger-trip and total-system metrics together.

A smaller fleet might reduce total emissions while increasing emissions per passenger if it causes additional repositioning or inefficient service.

### 9.3 Secondary experiments

**Experiment A — Prediction accuracy**

Artificially introduce demand prediction errors.

Test what happens when predicted demand is:

- Accurate.
- 10% too high.
- 10% too low.
- 20% too high.
- 20% too low.

This determines how robust predictive dispatching is.

**Experiment B — Peak demand**

Compare performance during:

- Morning peak.
- Midday.
- Evening peak.
- Overnight.

Determine whether predictive positioning is especially useful during demand peaks.

**Experiment C — Repositioning frequency**

Compare repositioning decisions made every:

- 15 minutes.
- 30 minutes.
- 60 minutes.

Measure the trade-off between responsiveness and unnecessary empty movement.

**Experiment D — Fleet size sensitivity**

Gradually decrease the fleet until the service requirements are no longer met.

Determine the minimum fleet size for each dispatching strategy.

### 9.4 Statistical validation

Repeat experiments with multiple simulation seeds when stochastic behavior is present.

For each experiment, report:

- Mean.
- Standard deviation.
- 95% confidence interval where appropriate.

Use paired comparisons when scenarios share the same demand and comparable stochastic conditions.

For suitable paired observations, a paired t-test can be used; otherwise, consider a nonparametric alternative.

Do not rely solely on statistical significance. Report the actual magnitude of improvements.

### 9.5 Calculate improvement percentages

For an outcome where lower is better:

\[
Improvement=
\frac{Baseline-Optimized}{Baseline}
\times100\%
\]

For example, if a baseline system travels 10,000 empty miles and the optimized system travels 8,000:

\[
\frac{10000-8000}{10000}\times100
=20\%
\]

This would represent a 20% reduction in empty mileage.

Use actual experimental outputs in the final paper, not illustrative numbers.

**Deliverable:** A complete set of controlled experiments that can accept or reject the research hypothesis.

## 10. Project implementation schedule

I recommend a **16-week project schedule**. This is ambitious but achievable for a high school student with intermediate Python skills, provided the initial scope is kept manageable.

### 10.1 Sixteen-week timeline

| Phase | Weeks | Main tasks | Expected output |
|---|---|---|---|
| Phase 1: Research foundation | Week 1 | Literature review, hypothesis, research design | Research protocol |
| Phase 2: Data preparation | Weeks 2–4 | Download TLC data, clean records, create zone demand dataset | Cleaned dataset |
| Phase 3: Baseline analysis | Weeks 5–6 | Utilization, empty mileage estimates, energy and emissions | Baseline metrics |
| Phase 4: Machine learning | Weeks 7–9 | Feature engineering, model training, evaluation | Final forecasting model |
| Phase 5: Fleet optimization | Weeks 10–12 | Reactive dispatch, predictive repositioning, fleet sizing | Optimization results |
| Phase 6: SUMO simulation | Weeks 13–14 | Integrate network, vehicles, demand and dispatch algorithms | End-to-end simulation |
| Phase 7: Research reporting | Weeks 15–16 | Experiments, statistical analysis, paper and presentation | Final submission |

**Important scheduling advice:** Start developing a simple Python dispatch simulator before completing SUMO integration. SUMO integration can be technically demanding. A working Python-based simulator will ensure that the core research can still be completed if SUMO takes longer than expected.

### 10.2 Weekly milestones

| Week | Main tasks | Required milestone |
|---|---|---|
| 1 | Literature review and research design | Research protocol |
| 2 | Download NYC TLC data | Raw dataset |
| 3 | Clean data and identify Manhattan zones | Cleaned dataset |
| 4 | Aggregate demand by zone and time | Demand dataset |
| 5 | Calculate trip and utilization statistics | Baseline metrics |
| 6 | Estimate energy and emissions | Baseline report |
| 7 | Feature engineering and baseline models | ML training dataset |
| 8 | Train Random Forest and XGBoost | Trained models |
| 9 | Evaluate model and visualize predictions | Final forecasting model |
| 10 | Develop reactive dispatch | Working baseline simulator |
| 11 | Develop predictive repositioning | Predictive dispatch algorithm |
| 12 | Optimize fleet size | Fleet optimization results |
| 13 | Import Manhattan network into SUMO | Working SUMO network |
| 14 | Integrate dispatch and run scenarios | End-to-end simulation |
| 15 | Run experiments and analyze results | Results and charts |
| 16 | Write paper and prepare presentation | Final research submission |

## 11. Recommended software architecture and project structure

Organize the project into separate modules. This makes debugging easier and helps demonstrate that the research follows a reproducible methodology.

### 11.1 Recommended technology stack

| Component | Recommended technology |
|---|---|
| Programming | Python |
| Data processing | Pandas, NumPy |
| Geographic analysis | GeoPandas, Shapely |
| Road network | OSMnx, SUMO |
| Machine learning | Scikit-learn, XGBoost |
| Optimization | SciPy, PuLP |
| Transportation simulation | SUMO, TraCI |
| Visualization | Matplotlib, Plotly |
| Statistical analysis | SciPy, Statsmodels |
| Development | Jupyter Notebook, VS Code |
| Optional dashboard | Streamlit |

### 11.2 Suggested directory structure

```text
robotaxi-research/
│
├── data/
│   ├── raw/
│   │   ├── taxi_trips/
│   │   ├── weather/
│   │   └── road_network/
│   │
│   ├── processed/
│   │   ├── trips_clean.parquet
│   │   ├── zone_demand.parquet
│   │   └── taxi_zones.geojson
│   │
│   └── external/
│
├── notebooks/
│   ├── 01_data_exploration.ipynb
│   ├── 02_data_cleaning.ipynb
│   ├── 03_utilization_analysis.ipynb
│   ├── 04_emissions_analysis.ipynb
│   ├── 05_demand_forecasting.ipynb
│   └── 06_results_analysis.ipynb
│
├── src/
│   ├── data/
│   │   ├── download_data.py
│   │   ├── clean_data.py
│   │   └── demand_aggregation.py
│   │
│   ├── ml/
│   │   ├── feature_engineering.py
│   │   ├── train_model.py
│   │   └── evaluate_model.py
│   │
│   ├── dispatch/
│   │   ├── reactive_dispatch.py
│   │   ├── predictive_dispatch.py
│   │   └── fleet_optimizer.py
│   │
│   ├── simulation/
│   │   ├── demand_generator.py
│   │   ├── vehicle_manager.py
│   │   ├── simulation_controller.py
│   │   └── sumo_controller.py
│   │
│   └── metrics/
│       ├── utilization.py
│       ├── emissions.py
│       └── performance.py
│
├── sumo/
│   ├── network/
│   ├── routes/
│   ├── vehicle_types/
│   └── manhattan.sumocfg
│
├── models/
│   └── demand_model.json
│
├── results/
│   ├── experiments/
│   ├── charts/
│   └── tables/
│
├── config/
│   └── experiment_config.yaml
│
├── reports/
│   ├── literature_review.md
│   └── research_paper.md
│
├── requirements.txt
└── README.md
```

### 11.3 Make experiments reproducible

Create a configuration file that controls:

- Simulation dates.
- Geographic boundaries.
- Fleet size.
- Vehicle specifications.
- Dispatching strategy.
- Demand prediction interval.
- Repositioning interval.
- Energy consumption assumptions.
- Random seed.

This allows you to run the same experiment repeatedly and compare results without manually changing code.

## 12. Define the minimum viable project versus advanced research

I strongly recommend not trying to implement every advanced component at once.

### Minimum viable research project — Essential

- [ ] NYC yellow taxi data acquisition.
- [ ] Manhattan zone-level demand analysis.
- [ ] Historical taxi utilization analysis.
- [ ] Empty mileage and emissions estimation with documented assumptions.
- [ ] Historical average demand forecasting baseline.
- [ ] XGBoost demand forecasting model.
- [ ] Reactive robotaxi dispatch algorithm.
- [ ] Predictive vehicle repositioning.
- [ ] Fleet-size sensitivity experiments.
- [ ] Python-based discrete-event fleet simulation.
- [ ] Comparison of service quality, energy, and emissions.

### Advanced research extensions — Optional

- [ ] SUMO microscopic traffic integration.
- [ ] Road-network-aware travel-time prediction.
- [ ] Linear programming fleet repositioning.
- [ ] SHAP model interpretability.
- [ ] Weather and special-event demand features.
- [ ] Battery charging optimization.
- [ ] Traffic congestion feedback.
- [ ] Reinforcement learning dispatching.
- [ ] Sensitivity analysis of electricity emissions.
- [ ] Interactive Streamlit demonstration.

My recommendation is to make the Python fleet simulator the foundation and SUMO the advanced transportation validation layer.

SUMO is valuable because it captures road-network and traffic effects, but it is not necessary to use it for every component of the project.

## 13. Potential research challenges and solutions

| Challenge | Why it matters | Recommended solution |
|---|---|---|
| Taxi records lack complete GPS trajectories | Empty mileage cannot be directly reconstructed | Estimate through simulation and disclose assumptions |
| No reliable vehicle identity | Cannot reconstruct individual vehicle utilization | Use fleet-level simulation |
| Demand predictions are inaccurate | Poor predictions can cause unnecessary repositioning | Test prediction-error scenarios |
| SUMO integration is complex | May delay the project | Build Python simulation first |
| Too many geographic zones | Sparse data and computational complexity | Start with existing Manhattan taxi zones |
| Small fleet causes long waits | Fleet reduction may harm service quality | Enforce service-level constraints |
| EVs have different energy consumption | Results depend on vehicle assumptions | Conduct sensitivity analysis |
| Charging affects vehicle availability | Could distort fleet-size results | Start with a simplified battery model and add charging later |

### 13.1 An especially important methodological issue

NYC taxi records describe passenger trips, not necessarily the complete operational activity of individual taxis.

Therefore, you cannot directly conclude from these records that a certain percentage of all taxi time is idle or a certain percentage of total taxi mileage is empty.

Instead, structure the evidence into three categories:

| Evidence category | Example |
|---|---|
| Directly observed | Passenger trips, passenger mileage, pickup patterns |
| Estimated | Empty travel and vehicle idle time |
| Simulated | Robotaxi fleet size, predictive dispatch performance, electricity use |

This distinction will make the research significantly more credible.

## 14. Expected final research results

The research should produce several key outputs.

### 14.1 Demand forecasting results

- Manhattan passenger demand distribution.
- Demand variation by time of day.
- Demand prediction accuracy.
- Comparison of ML models.
- Identification of high-demand geographic zones.

### 14.2 Fleet optimization results

The most important graph should be:

**Fleet size versus passenger service rate.**

Use this to investigate how service performance changes as the fleet grows or shrinks. Any example chart or hypothetical values must be clearly distinguished from actual research results.

### 14.3 Environmental results

Make the following three charts central to the research paper:

1. **CO₂ emissions comparison:** Total and per-passenger-trip emissions.
2. **Energy consumption:** Electricity per passenger trip.
3. **Vehicle utilization:** Passenger versus empty mileage.
4. **Service quality:** Fleet size versus passenger waiting time.

### 14.4 The most important final result

The research should produce a summary table similar to this:

| Metric | Conventional fleet | Reactive robotaxi | Predictive robotaxi |
|---|---|---|---|
| Fleet size | Actual baseline | Experimental | Optimized |
| Service rate | Measured/calibrated | Simulated | Simulated |
| Average waiting time | Baseline | Simulated | Simulated |
| Empty mileage | Estimated | Simulated | Simulated |
| Utilization | Baseline | Simulated | Simulated |
| Energy consumption | Fuel-based | Simulated | Simulated |
| CO₂ emissions | Estimated | Estimated | Estimated |

Populate this table with actual experimental findings only after the simulations are complete.

## 15. Final research paper structure

| Section | Content |
|---|---|
| Abstract | Research question, methodology, key results |
| 1. Introduction | Urban transportation inefficiency and research motivation |
| 2. Literature Review | Taxi utilization, demand forecasting, robotaxi optimization |
| 3. Research Hypothesis | Research question and testable hypotheses |
| 4. Data and Methodology | TLC data, geographic processing, assumptions |
| 5. Baseline Analysis | Conventional taxi utilization and emissions |
| 6. Machine Learning | Demand prediction methodology and results |
| 7. Fleet Optimization | Dispatch algorithms and fleet-size optimization |
| 8. Simulation | SUMO network and simulation framework |
| 9. Experimental Design | Scenarios, metrics, and controlled experiments |
| 10. Results | Performance and emissions comparisons |
| 11. Discussion | Interpretation, trade-offs, and limitations |
| 12. Conclusion | Whether the hypothesis was supported |
| References | Academic literature and public data sources |

## 16. Recommended starting priorities

Although this plan covers the entire project, I would not start by installing SUMO or building the robotaxi dispatch algorithm.

Follow this development order:

### Priority 1 — Establish the real-world baseline

Download three months of NYC yellow taxi records, clean them, and create a Manhattan demand heatmap.

### Priority 2 — Build the demand forecasting model

Train a baseline model and XGBoost. Demonstrate that the model can predict passenger demand in different Manhattan zones.

### Priority 3 — Build the robotaxi fleet simulator

Simulate passenger requests, vehicle assignment, passenger waiting, empty driving, and fleet utilization.

### Priority 4 — Introduce predictive dispatching

Use the ML model to reposition vehicles and determine how many vehicles are required to serve demand.

### Priority 5 — Integrate SUMO

Validate the fleet strategies using actual road-network routes and traffic simulation.

## 17. Recommended next step: Build the research project in stages

Treat the first four weeks as a separate milestone before committing to the full simulation.

The first milestone should produce three tangible outputs:

1. A clean Manhattan taxi dataset.
2. A geographic and temporal analysis of taxi demand.
3. A preliminary report on observed passenger activity and estimated transportation inefficiencies.

Once these exist, the ML and optimization components will have a solid foundation.

### Milestone 1: Manhattan Taxi Data Foundation

**Goal:** Build a reliable dataset that can support the entire research project.

- [ ] Download three months of NYC yellow taxi data.
- [ ] Clean and validate the trip records.
- [ ] Identify Manhattan taxi zones.
- [ ] Aggregate passenger pickups into 30-minute intervals.
- [ ] Generate hourly and geographic demand heatmaps.
- [ ] Calculate basic trip duration and mileage statistics.
- [ ] Save the processed data in reusable Parquet files.

**Completion criterion:** A reproducible Python pipeline that can transform raw TLC files into a clean, zone-level Manhattan demand dataset.

I would build the project around this foundation, then develop the forecasting model and dispatch simulator as separate but integrated modules.

That approach keeps the research manageable, ensures that every stage produces measurable progress, and ultimately gives you a much stronger scientific project than attempting to build a complex robotaxi simulation before the underlying data and methodology are validated.
