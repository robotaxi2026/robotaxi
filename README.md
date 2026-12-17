# **Detailed Research and Development Plan**

**Project: Predictive Dispatch and Location Optimization for Robotaxis Using Machine Learning**

**Student:** Sophie Jin

## **1. Project Approach and Overall Strategy**

The goal is to build a machine learning system that predicts where and when robotaxi passengers are likely to request rides, then uses those predictions to recommend where idle vehicles should be positioned.

I recommend approaching the project as a sequence of connected stages rather than trying to develop the entire system at once.

The most important technical consideration is to separate the project into two components:

1. **Demand Prediction Engine:** Uses historical robotaxi trip data, time patterns, geographic information, and road-network characteristics to predict future ride demand in different locations.
2. **Fleet Optimization Engine:** Uses the demand predictions to recommend vehicle repositioning, charging times, and pick-up/drop-off locations.

The first component is the core machine learning research. The second demonstrates how the predictions can be translated into practical improvements in robotaxi operations.

**Proposed system architecture**

**Historical Robotaxi Trip Data**

Trip locations · Timestamps · Duration · Distance

**Data Preparation and Feature Engineering**

Time features · Geographic features · Road-network complexity

**Machine Learning Demand Prediction**

Predict passenger requests by location and future time interval

**Fleet Optimization Engine**

Vehicle repositioning · Charging · Pick-up/drop-off recommendations

**Simulation and Performance Evaluation**

Idle time · Deadheading · Wait time · Cancellations · Energy

I would recommend using a single city as the research environment and dividing its road network into geographic zones. This makes the problem manageable while still allowing meaningful experiments.

# **Part I. Data Preparation**

## **2. Identify and Collect the Datasets**

The quality of the data will have a major impact on the project's success. Ideally, Sophie should find a historical robotaxi dataset containing individual trips with pickup and drop-off coordinates and timestamps.

Rather than collecting many unrelated datasets, start with one primary trip dataset and supplement it with geographic and road-network information.

### **2.1 Primary dataset: Robotaxi trip records**

The primary dataset should contain as many of the following fields as possible:

| Field                       | Description                 | Purpose                       |
| --------------------------- | --------------------------- | ----------------------------- |
| Trip ID                     | Unique trip identifier      | Identify individual trips     |
| Pickup time                 | Passenger pickup timestamp  | Identify demand patterns      |
| Drop-off time               | Trip completion timestamp   | Calculate trip duration       |
| Pickup latitude/longitude   | Starting coordinates        | Identify demand locations     |
| Drop-off latitude/longitude | Destination coordinates     | Understand passenger movement |
| Trip distance               | Distance traveled           | Estimate vehicle utilization  |
| Trip duration               | Time spent traveling        | Estimate vehicle availability |
| Cancellation status         | Whether a trip was canceled | Evaluate service performance  |

**Potential data sources:**

- [Kaggle](https://www.kaggle.com/?utm_source=chatgpt.com) – Search for autonomous vehicle, taxi, and ride-hailing datasets.
- [Nature](https://www.nature.com/?utm_source=chatgpt.com) – Look for research datasets associated with published robotaxi studies.
- [Mendeley Data](https://data.mendeley.com/?utm_source=chatgpt.com) – Search for transportation and autonomous vehicle research datasets.
- [NYC Taxi and Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page?utm_source=chatgpt.com) – An alternative source of large-scale taxi trip records if actual robotaxi records are difficult to obtain.

One important distinction: conventional taxi data can help develop and test the demand prediction model, but it should not be represented as actual robotaxi operating data. Robotaxi-specific constraints can subsequently be incorporated into the simulation.

### **2.2 Supplementary dataset: Road-network information**

This is particularly important because incorporating road-network complexity is one of the project's main research contributions.

I recommend using [OpenStreetMap](https://www.openstreetmap.org/?utm_source=chatgpt.com) to obtain road-network information.

Useful variables include:

| Variable                    | Description                                      | Why it matters                             |
| --------------------------- | ------------------------------------------------ | ------------------------------------------ |
| Road density                | Total road length per geographic area            | Indicates accessibility                    |
| Intersection density        | Number of intersections per area                 | Measures road complexity                   |
| Road connectivity           | Number of connected road segments                | Measures network accessibility             |
| Average road segment length | Average distance between intersections           | Helps characterize road structure          |
| Road hierarchy              | Highway, primary, secondary, residential roads   | Reflects road capacity and accessibility   |
| Network travel distance     | Shortest road-network distance between locations | More realistic than straight-line distance |

A useful Python library for this task is [OSMnx](https://osmnx.readthedocs.io/?utm_source=chatgpt.com). It can download and analyze street networks, calculate intersections, and generate network-based geographic features.

### **2.3 Optional supplementary datasets**

These datasets can improve prediction quality but are not essential for the first version.

| Dataset             | Useful information                             |
| ------------------- | ---------------------------------------------- |
| Weather             | Rain, snow, temperature                        |
| Calendar            | Weekdays, weekends, holidays                   |
| Points of interest  | Shopping centers, offices, schools, airports   |
| Population density  | Geographic distribution of potential customers |
| Traffic information | Congestion and road travel times               |

My recommendation is to prioritize trip records, road networks, and time-related variables first. Add weather and points of interest only after the initial model is working.

## **3. Clean and Standardize the Data**

Once the datasets are collected, Sophie should build a repeatable data-cleaning pipeline.

The following steps are recommended:

**Step 1: Remove invalid records**

- Remove records with missing pickup or drop-off coordinates.
- Remove duplicate trip IDs.
- Remove records with impossible timestamps.
- Remove trips with negative distances or durations.
- Identify unusually long or short trips and investigate them before deciding whether to exclude them.

**Step 2: Standardize timestamps**

Convert all timestamps into a consistent timezone and format.

Extract:

- Hour of day.
- Day of week.
- Month.
- Weekend versus weekday.
- Peak versus off-peak periods.

**Step 3: Validate geographic coordinates**

- Check that all coordinates fall within the selected city.
- Remove or investigate coordinates outside the study boundary.
- Convert geographic coordinates into a consistent projection when calculating distances and geographic areas.

**Step 4: Calculate additional variables**

For each trip, calculate:

- Trip duration.
- Straight-line distance.
- Road-network distance, where available.
- Average trip speed.
- Pickup and drop-off geographic zones.

These derived variables will become inputs to the machine learning model.

## **4. Divide the City into Geographic Zones**

This is one of the most important design decisions.

Instead of predicting demand for every individual coordinate, divide the selected city into a grid of smaller geographic zones.

For example, a city could be divided into 500-meter or 1-kilometer grid cells.

[Felt - Advanced mapping solutions for transportation](https://images.openai.com/static-rsc-4/Llvt49I58U38l2OJCUu6ToxvhwVLSVnhnybjyAUqAUyTFx3NHf1IC6ouTuPS8KHqb6ShelHn0Mx4sMnRlwGCiUo72qTBWl79OADZi8OXMb51KZtMnMLbqwEqoAEbwDW7Qcl4zhLz5LyXBbI2dLZLJtnvFgY_a8TyolD2UKBAfP8?purpose=inline)

[felt.com](https://felt.com/industries/transportation?utm_source=chatgpt.com)

Each trip pickup location is assigned to a geographic zone.

The model will then predict:

> How many passenger requests are expected in each geographic zone during the next 15 or 30 minutes?

For example:

| Zone | Time         | Historical requests |
| ---- | ------------ | ------------------- |
| A    | 8:00–8:30 AM | 25                  |
| B    | 8:00–8:30 AM | 12                  |
| C    | 8:00–8:30 AM | 8                   |
| A    | 8:30–9:00 AM | 32                  |
| B    | 8:30–9:00 AM | 18                  |
| C    | 8:30–9:00 AM | 11                  |

The actual zone size and prediction interval should be selected based on the amount of available data.

**Why this approach?**

It transforms a complicated geographic prediction problem into a structured time-series forecasting problem.

It also makes it easier to visualize predicted demand using a geographic heatmap.

## **5. Feature Engineering: Prepare the Machine Learning Inputs**

Feature engineering is arguably the most important part of this project because it determines whether the model can learn meaningful patterns from historical data.

Each geographic zone and time interval should become one observation (one row) in the machine learning dataset.

I recommend organizing the features into four groups.

### **5.1 Time-related features**

These help the model recognize daily and weekly demand patterns.

| Feature                    | Example  |
| -------------------------- | -------- |
| Hour                       | 8 AM     |
| Day of week                | Monday   |
| Is weekend                 | 0 or 1   |
| Is rush hour               | 0 or 1   |
| Month                      | October  |
| Previous interval demand   | 20 trips |
| Demand one hour ago        | 35 trips |
| Demand same time yesterday | 28 trips |
| Demand same time last week | 31 trips |

Historical demand features are especially important. For example, demand at 8:00 AM today may be related to demand at 8:00 AM yesterday.

### **5.2 Geographic features**

These describe the characteristics of each zone.

- Zone latitude and longitude.
- Zone area.
- Population density.
- Number of businesses.
- Number of restaurants and shopping centers.
- Distance to airports, train stations, and major commercial areas.

These features help distinguish residential neighborhoods from business districts and transportation hubs.

### **5.3 Road-network complexity features**

This is the project's most interesting research dimension.

I recommend initially selecting four or five road-network features rather than trying to incorporate every possible road characteristic.

| Feature                | Calculation                            | Research purpose                 |
| ---------------------- | -------------------------------------- | -------------------------------- |
| Intersection density   | Number of intersections / area         | Measures road complexity         |
| Road density           | Total road length / area               | Measures road availability       |
| Connectivity           | Average number of connections per node | Measures network structure       |
| Network distance ratio | Road distance / straight-line distance | Measures how indirect routes are |
| Average road speed     | Estimated speed across road segments   | Measures travel accessibility    |

For example, two zones might have similar population density but very different road structures.

One zone may have a dense grid of connected streets, while another may have limited road access and indirect routes.

The model should learn whether these differences influence actual robotaxi demand.

**An important research distinction:** Road-network complexity may affect demand directly, but it may also affect the ability of a robotaxi to reach a passenger. Sophie should test whether these features improve demand forecasting rather than assume that they do.

### **5.4 External factors**

If supplementary data is available, include:

- Rainfall and weather conditions.
- Temperature.
- Public holidays.
- Major events.
- Traffic congestion.

These variables may help explain unusual demand patterns that historical trip records alone cannot capture.

### **5.5 Final machine learning dataset**

The final dataset should have a structure similar to this:

| Zone | Time | Previous demand | Road density | Intersections | Weather | Target demand |
| ---- | ---- | --------------- | ------------ | ------------- | ------- | ------------- |
| A    | 8:00 | 20              | 5.2          | 45            | Rain    | 25            |
| B    | 8:00 | 12              | 3.1          | 22            | Rain    | 14            |
| C    | 8:00 | 8               | 4.5          | 38            | Rain    | 11            |
| A    | 8:15 | 25              | 5.2          | 45            | Rain    | 29            |

Illustrative data only. Actual values will come from the selected datasets.

The target variable is the number of expected passenger requests in each zone during the next prediction interval.

For example, if the current time is 8:00 AM, the model predicts demand from 8:15 to 8:30 AM.

This creates a clear machine learning problem:

- Input (X): Historical demand, time, geographic, road-network, and optional weather features.
- Output (Y): Predicted passenger requests in each zone during the next interval.

# **Part II. Machine Learning Development**

## **6. Establish a Baseline Model**

Before developing an advanced machine learning model, Sophie should establish a baseline.

This is important because the research question is not simply whether machine learning can predict demand. It is whether incorporating road-network complexity improves prediction accuracy.

I recommend testing three levels of models.

### **Model 1: Historical Average (Baseline)**

The simplest approach is to predict future demand based on historical averages.

For example:

- Monday at 8 AM: average of previous Mondays at 8 AM.
- Tuesday at 5 PM: average of previous Tuesdays at 5 PM.

This model does not require sophisticated machine learning.

It establishes a reference point against which all other models can be compared.

### **Model 2: Traditional Machine Learning**

[A machine learning framework for predicting shear strength properties of rock materials | Scientific Reports](https://images.openai.com/static-rsc-4/-KckO3otOfPO37lmki5oWxmJFIIsF0tWQ_9id5xY8LPqEfSMn0TYq9spqOCjS95tabQRk47bXCRVnPYVQYhddSYATlf8Hj4GC77taFOGoV8OVcCqB2b5uOdGF8kQGzDT77bp8MAhf8OqKMPdO6HQ5eP7WUuVsahrEXlVdQfgnA0?purpose=inline)

**XGBoost / Random Forest**

These models can learn nonlinear relationships between demand, time, geographic characteristics, and historical demand.

I recommend starting with XGBoost because it is particularly suitable for structured tabular data.

Useful Python libraries:

- [XGBoost](https://xgboost.readthedocs.io/?utm_source=chatgpt.com)
- [Scikit-learn](https://scikit-learn.org/?utm_source=chatgpt.com)

The first machine learning model should use time and historical demand features but exclude road-network complexity.

This becomes the traditional machine learning comparison model.

### **Model 3: Road-Network-Aware Machine Learning**

This is the primary research model.

Use the same XGBoost algorithm, but add road-network features:

- Intersection density.
- Road density.
- Connectivity.
- Network distance ratio.
- Road accessibility.

By keeping the algorithm the same and changing the input features, Sophie can isolate the impact of road-network information.

This is a stronger experimental design than comparing two completely different algorithms.

### **Recommended model comparison**

| Model              | Time features | Geographic features | Road-network features |
| ------------------ | ------------- | ------------------- | --------------------- |
| Historical average | Yes           | No                  | No                    |
| Traditional ML     | Yes           | Yes                 | No                    |
| Road-aware ML      | Yes           | Yes                 | Yes                   |

Recommended research experiment

The key experiment is to compare Model 2 against Model 3.

If Model 3 consistently performs better on unseen data, it provides evidence that road-network characteristics add predictive value.

## **7. Train and Optimize the Machine Learning Model**

Once the features and baseline models are ready, Sophie can begin training.

### **Step 1: Split the dataset**

Avoid randomly splitting individual trip records into training and testing datasets.

Instead, split the data chronologically.

For example:

**Example: Six months of historical data**

**Training: Months 1–4**

Teach the model historical patterns.

**Validation: Month 5**

Tune model parameters and select the best model.

**Testing: Month 6**

Evaluate final performance on unseen data.

Illustrative chronological split. Adjust according to the available dataset.

This avoids data leakage, where the model inadvertently learns from future information.

### **Step 2: Train the models**

Train the historical average, traditional XGBoost, and road-aware XGBoost models.

Use the same training and validation periods for a fair comparison.

### **Step 3: Optimize model parameters**

For XGBoost, experiment with:

| Parameter        | What it controls                          |
| ---------------- | ----------------------------------------- |
| n_estimators     | Number of decision trees                  |
| max_depth        | Complexity of each tree                   |
| learning_rate    | How quickly the model learns              |
| subsample        | Percentage of training data used per tree |
| min_child_weight | Minimum weight needed for a tree split    |

Use grid search or randomized search to identify effective parameter combinations.

Avoid excessively complicated tuning. The goal is to improve predictive accuracy without overfitting.

### **Step 4: Analyze feature importance**

Determine which factors have the greatest influence on predictions.

For example, Sophie may discover that:

- Historical demand is the strongest predictor.
- Rush-hour periods have substantially higher demand.
- Intersection density contributes to demand prediction.
- Road connectivity improves predictions in certain neighborhoods.

Use XGBoost feature importance and, ideally, SHAP values to explain how features influence individual predictions.

Useful resource: [SHAP documentation](https://shap.readthedocs.io/?utm_source=chatgpt.com).

This analysis is important because it helps answer the scientific question of whether road-network complexity actually matters.

## **8. Measure Prediction Accuracy and Reliability**

The models should be evaluated using several complementary metrics.

### **8.1 Root Mean Squared Error (RMSE)**

RMSE measures the average magnitude of prediction errors, with larger errors receiving more weight.

\\[ RMSE=\sqrt{\frac{1}{n}\sum\_{i=1}^{n}(y_i-\hat y_i)^2} \\]

Lower RMSE is better.

### **8.2 Mean Absolute Error (MAE)**

MAE measures the average absolute difference between predicted and actual demand.

\\[ MAE=\frac{1}{n}\sum\_{i=1}^{n}|y_i-\hat y_i| \\]

For example, an MAE of 3 means the model misses actual demand by an average of three passenger requests per zone and interval.

### **8.3 R-squared**

R-squared measures how much variation in demand is explained by the model.

A value closer to 1 generally indicates better explanatory performance.

However, R-squared should not be used alone, especially when comparing zones with very different demand levels.

### **8.4 Additional analysis**

Compare performance separately for:

- Peak hours versus off-peak hours.
- Weekdays versus weekends.
- High-density versus low-density zones.
- Zones with simple versus complex road networks.

This could reveal that road-network information is especially useful in certain types of locations.

### **8.5 Prediction uncertainty**

Sophie also proposes measuring uncertainty in the research plan.

I recommend starting with prediction intervals rather than developing a complicated probabilistic model.

For example:

| Zone | Predicted demand | Lower estimate | Upper estimate |
| ---- | ---------------- | -------------- | -------------- |
| A    | 25               | 21             | 29             |
| B    | 14               | 10             | 18             |
| C    | 11               | 8              | 14             |

This helps the fleet optimization engine distinguish between locations with consistently high demand and locations where predictions are less reliable.

One practical option is to use quantile regression with XGBoost or a separate model to estimate prediction ranges.

# **Part III. Connecting Predictions to Fleet Optimization**

## **9. Develop the Vehicle Repositioning Algorithm**

Once the demand model works, Sophie can use its predictions to determine where idle robotaxis should move.

This part does not necessarily require another machine learning model. A rule-based optimization algorithm is a reasonable and explainable starting point.

### **Step 1: Identify areas with expected high demand**

Suppose the demand model predicts:

| Zone | Expected requests | Available vehicles |
| ---- | ----------------- | ------------------ |
| A    | 30                | 20                 |
| B    | 25                | 10                 |
| C    | 10                | 18                 |
| D    | 8                 | 12                 |

Zones A and B have insufficient vehicles relative to expected demand, while C and D have potential excess supply.

### **Step 2: Calculate supply-demand imbalance**

A simple initial measure is:

\\[ Imbalance_i=PredictedDemand_i-AvailableVehicles_i \\]

A more realistic version should account for vehicle capacity, the prediction time horizon, and expected trip completion times.

### **Step 3: Calculate repositioning destinations**

The system should identify:

- Zones with insufficient vehicles.
- Zones with excess idle vehicles.
- Travel distance between zones.
- Estimated repositioning time.
- Battery levels of available vehicles.

For example, the system might recommend moving five idle vehicles from Zone C to Zone B.

However, the system should only recommend this move if the expected benefit exceeds the energy and travel cost.

### **Step 4: Evaluate recommendations**

Measure whether predictive repositioning improves:

- Passenger waiting times.
- Vehicle utilization.
- Empty driving mileage.
- Unserved passenger demand.

A useful extension would be to compare three strategies:

1. No repositioning: Vehicles remain where they finish their previous trips.
2. Reactive repositioning: Vehicles move based on currently observed demand.
3. Predictive repositioning: Vehicles move based on the machine learning model's forecast.

This creates another meaningful research experiment.

## **10. Add Charging and Pick-up/Drop-off Recommendations**

These should be introduced after the basic repositioning algorithm works.

**Charging optimization**

Start with simple rules:

- Vehicles with low battery should prioritize charging.
- Charging should preferably happen during periods of lower predicted demand.
- Charging stations should be selected based on network travel distance, availability, and charging capacity.
- Vehicles should avoid traveling long distances just to reach a charging station.

The project can simulate charging decisions without needing real charging-station operating data, provided the assumptions are clearly documented.

**Pick-up/drop-off optimization**

Use the road network to identify suitable locations near predicted passenger demand.

Consider:

- Road accessibility.
- Distance from passenger locations.
- Safety and legal stopping restrictions, if available.
- Traffic congestion.
- Expected passenger demand.

For a manageable first version, Sophie can recommend the best available pickup zone rather than trying to identify an exact curbside pickup point.

# **Part IV. Simulation and Experimental Evaluation**

## **11. Build a Robotaxi Fleet Simulation**

This is an important addition to the project.

A demand prediction model can demonstrate forecasting accuracy, but it cannot independently prove that the proposed system reduces idle time, deadheading, waiting time, or energy consumption.

To demonstrate those benefits, Sophie needs a simulation that tests how robotaxis behave under different dispatch strategies.

I recommend building a simplified simulation in Python.

### **11.1 Define the simulation environment**

The simulation should contain:

- A geographic map divided into zones.
- A fleet of simulated robotaxis.
- Historical or predicted passenger requests.
- Vehicle locations and battery levels.
- A simplified road-network travel-time model.
- Charging stations.

Each vehicle can have one of the following states:

## **Robotaxi operating states**

**Available**

Waiting for passengers

**Repositioning**

Moving without passengers

**Occupied**

Transporting passengers

**Charging**

Recharging battery

### **11.2 Simulate passenger requests**

Use historical trip records to generate simulated passenger requests.

For each request, the simulation should contain:

- Request time.
- Pickup zone.
- Destination zone.
- Maximum acceptable waiting time.

The system then attempts to assign an available vehicle.

If no vehicle can arrive within the passenger's acceptable waiting time, the request can be recorded as unserved or canceled.

### **11.3 Compare different dispatch strategies**

This is where the research becomes particularly interesting.

Run the same simulated passenger demand against three different strategies.

| Strategy   | Description                                                      |
| ---------- | ---------------------------------------------------------------- |
| Strategy A | Conventional dispatch; vehicles wait where trips end             |
| Strategy B | Reactive dispatch; vehicles respond to current demand            |
| Strategy C | Predictive dispatch; vehicles reposition based on ML predictions |

Keep the fleet size, passenger requests, road network, and other simulation assumptions identical.

This allows Sophie to determine whether predictive dispatch actually provides an advantage.

### **11.4 Measure the operational improvements**

The simulation should calculate the following metrics:

| Metric                 | Calculation                                                       |
| ---------------------- | ----------------------------------------------------------------- |
| Idle time              | Total time vehicles are available but not transporting passengers |
| Deadheading mileage    | Total distance traveled without passengers                        |
| Passenger waiting time | Time between request and pickup                                   |
| Cancellation rate      | Unserved or canceled requests / total requests                    |
| Energy consumption     | Estimated total battery energy used                               |

For energy consumption, use a simplified model based on vehicle distance, energy consumption per kilometer, and additional assumptions for idling and repositioning.

Importantly, the energy model should account for both passenger-carrying and empty driving.

### **11.5 Repeat the simulation**

Run each strategy multiple times using the same historical demand periods and, where randomness is involved, multiple random seeds.

Calculate average results and variability.

This will make the experimental conclusions more reliable.

# **Part V. Recommended Technical Implementation**

## **12. Technology Stack**

Sophie does not need an expensive computer or specialized hardware. The project can be implemented entirely using open-source software.

| Component            | Recommended technology | Purpose                                      |
| -------------------- | ---------------------- | -------------------------------------------- |
| Programming language | Python                 | Main development language                    |
| Data processing      | Pandas, NumPy          | Clean and transform data                     |
| Geographic analysis  | GeoPandas, OSMnx       | Analyze geographic and road-network features |
| Visualization        | Matplotlib, Plotly     | Generate graphs and maps                     |
| Machine learning     | Scikit-learn, XGBoost  | Train and evaluate models                    |
| Model interpretation | SHAP                   | Analyze feature importance                   |
| Simulation           | Python                 | Simulate robotaxi operations                 |
| Web application      | Streamlit              | Display predictions and recommendations      |

Useful links:

- [Pandas](https://pandas.pydata.org/?utm_source=chatgpt.com)
- [GeoPandas](https://geopandas.org/?utm_source=chatgpt.com)
- [OSMnx](https://osmnx.readthedocs.io/?utm_source=chatgpt.com)
- [Streamlit](https://streamlit.io/?utm_source=chatgpt.com)

**My recommendation:** Use Streamlit instead of building a React application initially. It will allow Sophie to spend more time on the actual research and machine learning rather than frontend development.

## **13. Suggested Project Folder Structure**

Organizing the code from the beginning will make the project easier to maintain and demonstrate.

```
robotaxi-optimization/
│
├── data/
│   ├── raw/
│   ├── processed/
│   └── external/
│
├── notebooks/
│   ├── 01_data_exploration.ipynb
│   ├── 02_data_cleaning.ipynb
│   ├── 03_road_network_analysis.ipynb
│   ├── 04_feature_engineering.ipynb
│   └── 05_model_experiments.ipynb
│
├── src/
│   ├── data_processing.py
│   ├── feature_engineering.py
│   ├── demand_prediction.py
│   ├── model_evaluation.py
│   ├── fleet_optimization.py
│   └── simulation.py
│
├── models/
│
├── app/
│   └── dashboard.py
│
├── results/
│
└── README.md
```

# **Part VI. Project Timeline and Milestones**

## **14. Recommended 10-Week Development Schedule**

I would divide the project into six phases.

1. **Weeks 1–2: Data collection and preparation**
   - Identify and download the primary dataset.
   - Select the geographic study area.
   - Clean and standardize trip records.
   - Download road-network information.
   - Generate geographic zones.

   Deliverable: Clean dataset
2. **Week 3: Feature engineering and exploration**
   - Analyze historical demand patterns.
   - Calculate road-network features.
   - Generate time-based and geographic features.
   - Build initial demand heatmaps.

   Deliverable: ML-ready dataset
3. **Weeks 4–5: Machine learning development**
   - Develop historical average baseline.
   - Train traditional XGBoost model.
   - Train road-network-aware XGBoost model.
   - Optimize parameters.
   - Compare prediction accuracy.

   Deliverable: Trained models and comparison
4. **Week 6: Model interpretation and reliability**
   - Analyze feature importance.
   - Examine prediction errors.
   - Develop prediction intervals.
   - Compare peak and off-peak performance.

   Deliverable: Model evaluation report
5. **Weeks 7–8: Fleet simulation and optimization**
   - Implement robotaxi operating states.
   - Develop predictive repositioning.
   - Add basic charging recommendations.
   - Simulate conventional and predictive dispatch.

   Deliverable: Working simulation
6. **Weeks 9–10: Application and final evaluation**
   - Develop Streamlit dashboard.
   - Visualize predicted demand.
   - Display repositioning recommendations.
   - Compare operational performance.
   - Prepare research report and presentation.

   Deliverable: Final application and research findings

# **Part VII. What I Would Prioritize for the Research**

## **15. Three Experiments That Will Make This a Stronger Research Project**

Beyond simply developing a working application, Sophie should focus on experiments that produce measurable and defensible research findings.

I would prioritize these three experiments.

### **Experiment 1: Does road-network complexity improve demand prediction?**

Highest priority

Compare:

- Model A: Time and historical demand features.
- Model B: Time, historical demand, geographic features, and road-network features.

Measure the difference in RMSE, MAE, and R-squared.

Further investigate whether road-network features improve predictions more in complex road environments than in simple road environments.

**Research contribution:** Establish whether road-network information provides meaningful predictive value beyond conventional demand forecasting features.

### **Experiment 2: Does predictive repositioning improve fleet efficiency?**

Compare conventional dispatch, reactive repositioning, and predictive repositioning.

Measure:

- Idle time.
- Empty driving mileage.
- Passenger waiting time.
- Cancellation rate.

**Research contribution:** Demonstrate whether improved demand forecasting translates into measurable operational improvements.

### **Experiment 3: Does coordinated charging improve energy efficiency?**

Compare:

- Charging whenever a vehicle reaches a predefined low-battery threshold.
- Charging based on predicted off-peak demand and vehicle battery levels.

Measure:

- Total energy consumption.
- Charging-related downtime.
- Vehicle availability during peak demand.

**Research contribution:** Determine whether coordinating charging with demand forecasts improves fleet availability and energy utilization.

## **16. Potential Challenges and How to Address Them**

| Challenge                         | Recommended approach                                                     |
| --------------------------------- | ------------------------------------------------------------------------ |
| Limited robotaxi data             | Start with conventional taxi data and clearly identify it as a proxy     |
| Missing road-network information  | Use OpenStreetMap and OSMnx                                              |
| Too many features                 | Begin with a small set of meaningful features                            |
| Model overfitting                 | Use chronological validation and testing                                 |
| Insufficient cancellation records | Simulate cancellations using an explicitly stated waiting-time threshold |
| Difficult fleet optimization      | Start with a rule-based repositioning algorithm                          |
| Difficult energy calculations     | Use a simplified, documented energy-consumption model                    |

One particularly important limitation: historical completed-trip records do not necessarily represent all passenger requests. They may exclude passengers who could not find a vehicle or canceled before pickup. Sophie should acknowledge this limitation and avoid treating completed trips as a perfect measurement of underlying demand.

# **Part VIII. Final Deliverables**

At the end of the project, I would expect Sophie to have five concrete deliverables.

[Out of Core Dataframes for Python and Fast Visualization](https://images.openai.com/static-rsc-4/bCjBf-L2QZVq7BzDHW1BaMiXrvcB_cm_0qcsXv5m01CSF0H-6NiJaVZ_xTy8mzIqhUUgcU9VN6UO17qIsUODw2mCq7oh1wRbwfjaW6eUxso145_ZfSRHMu9azmkrv6Njg5OMhCuxiSS2Q4HJM4fF29TwOJ6JmULlYCapkXC0GsQ?purpose=inline)

**1. Prepared research dataset**

Cleaned robotaxi/taxi trip records combined with geographic and road-network features.

[Taxi Demand and Fare Prediction with Hybrid Models: Enhancing Efficiency and User Experience in City Transportation](https://images.openai.com/static-rsc-4/Ghz6-Zcx-l6jnf0Rg4irQcXNevlSDQz_XmeFSX3vi2EGH-cZOeXf0rYkrpP4CSMtqUFY_IC6snIW83uouZEYBeNbYHoLi3SO4mKA0Dd6FIKH3w3C-Pz2jPMPGeEWuV4bdkIif_c-JVYnbilDxYGZNdIrKX1eyCQvOGIkc5I9akY?purpose=inline)

**2. Machine learning prediction model**

Three comparable demand forecasting approaches, including the road-network-aware model.

[Robotaxis: Transforming Urban Mobility with AI and Sustainability  – Pinalloy](https://images.openai.com/static-rsc-4/hmFfnKMAcSW6NtbFg8EzyTBQe-cSW-8TOpmIE560HJJ8nyud1-y6N6iokjfrNNtOoPnF-oKoXd1knOIPxSLbY3Lcpv_MWTfZjvVskmvwrmRlx-KShhXIiYHgKwMR4ttPsM7yrxzHGV0x9mffU-1DtTWRWiSRch9LvXbI5F2gxjQ?purpose=inline)

**3. Fleet optimization simulation**

A working simulation demonstrating vehicle repositioning, charging, and dispatch recommendations.

[Planet Corp](https://images.openai.com/static-rsc-4/KtoXKQw6IdbWQ1Mqr9qerPYNg47-0aH_g0RneD9MrHzyTF87vu8_2CFacU3qEwUvPO8OkTwkU4vV3OaJoLg6RO2hizIV26im9yrbxdVfOOriwqhg2wNBIxRFEDukCMTnprE3wIsiX6jVsAriY3m7_sM4B8laZ1oFcewwB1Ugjkc?purpose=inline)

**4. Interactive web application**

A dashboard displaying predicted demand, recommended vehicle locations, and operational performance.

[UW-Madison Student Projects Gallery | Sebastian Raschka, PhD](https://images.openai.com/static-rsc-4/05UAcr1OAxg80S_5dX8usRFKDhZ_0jaCqfAEf5CzGwWohVrijsDgadnsOnHHHu7wj36XDc2tzISBdmDE5KGVLFH0F-61OOHMDiAKV9cZwGPoCohcj0tiPV7OcFi2rwYGf6IADFWl6f6EBrDKTbOR0zmNjzcxgMsKEvuDpmNmTEg?purpose=inline)

**5. Research report**

Experimental design, model comparisons, quantitative results, limitations, and conclusions.

# **My Overall Recommendations**

I think this is a very promising research project because it combines machine learning, transportation engineering, geographic analysis, and sustainability.

However, I would make three strategic adjustments to keep the research focused and scientifically strong.

**1. Make road-network-aware demand forecasting the central research contribution.**

This is the most clearly defined machine learning question. The other components should demonstrate the practical value of the prediction model.

**2. Don't spend too much time developing sophisticated optimization algorithms.**

A relatively simple repositioning algorithm combined with a good demand forecasting model can produce meaningful results. The research should focus on whether better predictions lead to better decisions.

**3. Make simulation-based comparisons essential.**

This is particularly important. Prediction accuracy alone cannot establish reductions in idle time, deadheading, passenger cancellations, or energy consumption. Those outcomes need to be measured through a controlled simulation.

## **Recommended minimum viable project**

If time becomes a constraint, I would prioritize the following:

| Priority | Component                                   | Importance         |
| -------- | ------------------------------------------- | ------------------ |
| 1        | Historical trip data preparation            | Essential          |
| 2        | Road-network feature engineering            | Essential          |
| 3        | Baseline vs. road-aware ML comparison       | Essential          |
| 4        | Predictive vehicle repositioning            | Essential          |
| 5        | Fleet simulation and performance comparison | Essential          |
| 6        | Charging optimization                       | Extension          |
| 7        | Exact pickup/drop-off recommendations       | Extension          |
| 8        | Polished web application                    | Final presentation |

**One final thought:** The strongest result would not necessarily be showing that the proposed system reduces every operational metric. It would be discovering *when, where, and why* road-network-aware predictions improve robotaxi operations. For example, perhaps road-network features significantly improve demand prediction in certain neighborhoods but have little effect elsewhere. That kind of finding would make the project more scientifically interesting than simply presenting an application that appears to work.
