Here is a curated list of the best publicly available datasets for **taxi and ride-hailing demand prediction**, organized by type and scale.

### 1. Large-Scale Official Municipal Datasets (Best for Serious Research)

These datasets are updated regularly, contain millions of real-world trip records, and are standard benchmarks in academic papers.

* **NYC Taxi & Limousine Commission (TLC) Trip Record Data**
* **Coverage:** 2009–Present (billions of trips across Yellow taxis, Green taxis, and High-Volume For-Hire Vehicles like **Uber, Lyft, and Via**).
* **Key Features:** Pickup/dropoff timestamps, pickup/dropoff Taxi Zone IDs (older data before mid-2016 has exact GPS lat/long coordinates), trip distance, passenger count, fare amounts, and tip amounts.
* **Why use it:** The gold standard for spatiotemporal demand prediction. High-Volume FHV (HVFHV) files let you directly compare Uber/Lyft demand against traditional taxis.
* **Link:** [NYC TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) (also hosted on [NYC Open Data](https://data.cityofnewyork.us/Transportation/uber-Data/gre9-vvjv)).


* **Chicago Data Portal – Taxi Trips & Rideshare (TNP) Trips**
* **Coverage:** 2013–Present for taxis; November 2018–Present for Transportation Network Providers (Uber, Lyft, etc.).
* **Key Features:** Trip start/end timestamps (rounded to nearest 15 minutes), trip duration, distance, pickup/dropoff Census Tracts and Community Areas, fare/tips, and shared-trip flags.
* **Why use it:** Excellent for comparing pooled/shared rides vs. solo rides and modeling cross-city generalization alongside NYC.
* **Link:** Search "Taxi Trips" or "Transportation Network Providers" on the [Chicago Data Portal](https://data.cityofchicago.org/).


* **San Francisco Taxi & Bay Area Datasets (SFMTA / Crawdad)**
* **Coverage:** Historical GPS mobility traces of ~500 cabs over 30 days in the San Francisco Bay Area.
* **Key Features:** Exact latitude, longitude, occupancy status (occupied vs. vacant), and timestamp.
* **Why use it:** Useful if you are modeling driver routing, empty-taxi cruising behavior, or supply-side availability rather than just aggregate pickups.



---

### 2. Curated Kaggle Datasets (Best for Quick Prototyping & Pricing/Surge)

If you want smaller, pre-cleaned CSV files to test models quickly without wrangling massive Parquet files:

* **[Uber & Lyft Dataset (Boston, MA)](https://www.kaggle.com/datasets/brllrb/uber-and-lyft-dataset-boston-ma) / [Cab Prices](https://www.kaggle.com/datasets/ravi72munde/uber-lyft-cab-prices)**
* **Size:** ~693,000 rows, 57 features (collected Nov–Dec 2018).
* **Key Features:** Simulated API ride estimates for Uber and Lyft across Boston neighborhoods, paired with **hourly weather data** (temperature, rain, wind, humidity) and **surge multipliers**.
* **Note:** Because Uber/Lyft don't publish real-time demand publicly, these represent API price/surge queries rather than completed trips.


* **FiveThirtyEight Uber Pickups in New York City**
* **Size:** ~4.5 million Uber pickups (April–September 2014) plus 14.3 million pickups (Jan–June 2015).
* **Key Features:** Date/time, latitude, longitude, and base code.
* **Why use it:** Clean, lightweight, and widely used in tutorials and baseline time-series benchmarks. Easily searchable on Kaggle (`uber-pickups-in-new-york-city`) or FiveThirtyEight's GitHub.



---

### 3. Benchmark Datasets for Deep Learning (Spatiotemporal GNNs / LSTMs)

If you are working on graph neural networks (GNNs) or advanced deep learning architectures:

* **Porto Taxi Trajectory Dataset (ECML/PKDD 15)**
* **Coverage:** 1.7 million trajectories from 442 taxis in Porto, Portugal (July 2013–June 2014).
* **Key Features:** Full GPS polyline sequences sampled every 15 seconds, call type, and day type.
* **Why use it:** Ideal for trajectory prediction, destination prediction, and continuous spatial demand modeling.


* **Didi Chuxing GAIA Open Dataset**
* **Coverage:** Order and GPS trajectory records from major Chinese cities (e.g., Chengdu, Xi'an).
* **Key Features:** Anonymized trip orders, start/end timestamps, and driver GPS trajectories.
* **Why use it:** One of the richest academic datasets for modern ride-hailing supply-demand research (available via Didi's academic application portal).


* **T-Drive Trajectory Data Sample (Microsoft Research)**
* **Coverage:** One-week GPS trajectories of 10,357 taxis in Beijing (Feb 2008).
* **Key Features:** Taxi ID, timestamp, longitude, and latitude (~15 million points).



---

### Quick Selection Guide

| Research Focus | Recommended Dataset |
| --- | --- |
| **Zone-based demand forecasting** (e.g., next 15–60 min) | NYC TLC (Yellow/Green/HVFHV) or Chicago TNP |
| **Weather & surge pricing impact** | Boston Uber/Lyft (Kaggle) or NYC TLC + NOAA weather data |
| **Trajectory / exact GPS modeling** | Porto Taxi (ECML/PKDD) or T-Drive |
| **Uber/Lyft vs. Taxi competition** | NYC TLC (HVFHV vs. Yellow/Green) or Chicago TNP |