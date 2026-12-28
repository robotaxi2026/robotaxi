# Literature Review

> **How to use this document.** This is a starting reading list with short summaries. Before citing any source:
> 1. Find it on Google Scholar and read at least the abstract, introduction, and conclusion.
> 2. Check that the bibliographic details below are correct.
> 3. Rewrite the summary and the "relevance" note in your own words, based on your own reading.
>
> Add new sources you find, especially recent work from 2022–2025. The final review should include several of these.

---

## 1. Taxi utilization and empty driving in NYC

**[1] Schaller, B. (2017). *Empty Seats, Full Streets: Fixing Manhattan's Traffic Problem.* Schaller Consulting.**
- **Summary:** Uses TLC data to show how much time and mileage NYC taxis and ride-hail vehicles spend without passengers in the Manhattan core, and links the growth of for-hire vehicles to congestion.
- **Relevance:** Real-world context for the "empty miles" problem. Useful for sanity-checking the empty-mile ratios the simulation produces for S0 and S1.

**[2] Santi, P., Resta, G., Szell, M., Sobolevsky, S., Strogatz, S. H., & Ratti, C. (2014). Quantifying the benefits of vehicle pooling with shareability networks. *PNAS*, 111(37), 13290–13294.**
- **Summary:** Uses about 150 million NYC taxi trips to show, with a "shareability network" model, that most trips could be shared with only a small increase in passenger travel time.
- **Relevance:** A key study built on NYC taxi data. This project excludes pooling (protocol assumption 2), and [2] shows pooling is a natural future extension.

## 2. Passenger demand forecasting

**[3] Moreira-Matias, L., Gama, J., Ferreira, M., Mendes-Moreira, J., & Damas, L. (2013). Predicting taxi–passenger demand using streaming data. *IEEE Transactions on Intelligent Transportation Systems*, 14(3), 1393–1402.**
- **Summary:** Forecasts short-term taxi demand at taxi stands in Porto by combining time-series models in a streaming setup.
- **Relevance:** An early example of short-horizon, location-level demand forecasting, the same task as Phase 4.

**[4] Ke, J., Zheng, H., Yang, H., & Chen, X. (2017). Short-term forecasting of passenger demand under on-demand ride services: A spatio-temporal deep learning approach. *Transportation Research Part C*, 85, 591–608.**
- **Summary:** Proposes a deep learning model (convolutional plus LSTM) for zone-level ride-hailing demand and compares it with conventional ML baselines.
- **Relevance:** Shows that spatio-temporal features such as lags and neighbouring zones matter. The baseline comparison supports this project's approach of tree-based models against simple benchmarks.

**[5] Yao, H., Wu, F., Ke, J., Tang, X., Jia, Y., Lu, S., Gong, P., Ye, J., & Li, Z. (2018). Deep multi-view spatial-temporal network for taxi demand prediction. *Proceedings of the AAAI Conference on Artificial Intelligence*.**
- **Summary:** Models taxi demand with spatial, temporal, and semantic views and reports gains over earlier methods on large-scale data.
- **Relevance:** Represents the deep-learning state of the art. This project uses XGBoost instead, which is easier to interpret with SHAP and easier to implement. The trade-off should be stated in the paper.

**[6] Chen, T., & Guestrin, C. (2016). XGBoost: A scalable tree boosting system. *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, 785–794.**
- **Summary:** The original XGBoost paper.
- **Relevance:** The method reference for the main forecasting model.

## 3. Vehicle repositioning and rebalancing

**[7] Pavone, M., Smith, S. L., Frazzoli, E., & Rus, D. (2012). Robotic load balancing for mobility-on-demand systems. *International Journal of Robotics Research*, 31(7), 839–854.**
- **Summary:** Formulates rebalancing of empty vehicles as a fluid-model and linear-programming problem, and shows that a system cannot keep up with demand imbalances without rebalancing.
- **Relevance:** The theoretical basis for the repositioning step in T5.7 and the optional LP version in T5.9.

**[8] Zhang, R., & Pavone, M. (2016). Control of robotic mobility-on-demand systems: A queueing-theoretical perspective. *International Journal of Robotics Research*, 35(1–3), 186–203.**
- **Summary:** Models an autonomous mobility-on-demand system as a queueing network and develops rebalancing policies, with a case study on NYC taxi data.
- **Relevance:** Uses NYC data and directly addresses how rebalancing affects fleet size. Compare its fleet-size conclusions with this project's.

**[9] Iglesias, R., Rossi, F., Wang, K., Hallac, D., Leskovec, J., & Pavone, M. (2018). Data-driven model predictive control of autonomous mobility-on-demand systems. *IEEE International Conference on Robotics and Automation (ICRA)*.**
- **Summary:** Combines a learned demand forecast with model predictive control to reposition vehicles, evaluated on NYC and Didi data.
- **Relevance:** **The closest prior work to this project**: forecasting feeds repositioning. Differences to highlight are that this project uses SUMO microsimulation with calibrated travel times, an energy and emissions model, and post-congestion-pricing 2025 data.

## 4. Fleet sizing for on-demand mobility

**[10] Vazifeh, M. M., Santi, P., Resta, G., Strogatz, S. H., & Ratti, C. (2018). Addressing the minimum fleet problem in on-demand urban mobility. *Nature*, 557, 534–538.**
- **Summary:** Uses a network-based path-cover formulation and NYC taxi data to show that the fleet could be about 30% smaller than the existing taxi fleet if trips were optimally chained.
- **Relevance:** The headline reference for "fewer vehicles, same demand". It assumes perfect knowledge of future trips, so it gives an offline lower bound. This project tests what an online forecast-based system achieves.

**[11] Alonso-Mora, J., Samaranayake, S., Wallar, A., Frazzoli, E., & Rus, D. (2017). On-demand high-capacity ride-sharing via dynamic trip-vehicle assignment. *PNAS*, 114(3), 462–467.**
- **Summary:** An online assignment algorithm for high-capacity ride-sharing, evaluated on NYC taxi data. It estimates that a much smaller shared fleet could serve most of Manhattan's taxi demand, and includes rebalancing of idle vehicles.
- **Relevance:** Shows that online dispatch plus rebalancing can cut fleet size substantially on NYC data. Its rebalancing step is a useful comparison for T5.7.

**[12] Spieser, K., Treleaven, K., Zhang, R., Frazzoli, E., Morton, D., & Pavone, M. (2014). Toward a systematic approach to the design and evaluation of automated mobility-on-demand systems: A case study in Singapore. In *Road Vehicle Automation* (Springer), 229–245.**
- **Summary:** Estimates how many shared autonomous vehicles could replace all private vehicle trips in Singapore, using analytical models.
- **Relevance:** An early fleet-sizing method. The same question as this project's F_min, in a different city with a different method.

## 5. Shared, autonomous, and electric fleets: energy and emissions

**[13] Fagnant, D. J., & Kockelman, K. M. (2014). The travel and environmental implications of shared autonomous vehicles, using agent-based model scenarios. *Transportation Research Part C*, 40, 1–13.**
- **Summary:** In an agent-based simulation, each shared autonomous vehicle replaces several private cars, but also adds empty miles through repositioning, with net emissions benefits.
- **Relevance:** Highlights the trade-off H3b tests: repositioning adds empty miles, which can offset gains.

**[14] Chen, T. D., Kockelman, K. M., & Hanna, J. P. (2016). Operations of a shared, autonomous, electric vehicle fleet: Implications of vehicle & charging infrastructure decisions. *Transportation Research Part A*, 94, 243–254.**
- **Summary:** Simulates a shared autonomous EV fleet and studies how battery range and charging infrastructure affect fleet size and empty miles.
- **Relevance:** Supports the charging extension (T5.10) and the stated limitation that the base case does not simulate charging.

**[15] Greenblatt, J. B., & Saxena, S. (2015). Autonomous taxis could greatly reduce greenhouse-gas emissions of US light-duty vehicles. *Nature Climate Change*, 5, 860–863.**
- **Summary:** Estimates the per-mile greenhouse-gas savings of electric autonomous taxis compared with conventional vehicles, driven by electrification, right-sizing of vehicles, and a cleaner grid.
- **Relevance:** A reference point for the size of the S0 → S4 emissions comparison. It also motivates the grid-factor sensitivity analysis.

## 6. Simulation with SUMO

**[16] Lopez, P. A., Behrisch, M., Bieker-Walz, L., Erdmann, J., Flötteröd, Y.-P., Hilbrich, R., Lücken, L., Rummel, J., Wagner, P., & Wießner, E. (2018). Microscopic traffic simulation using SUMO. *IEEE International Conference on Intelligent Transportation Systems (ITSC)*, 2575–2582.**
- **Summary:** The standard reference paper for SUMO.
- **Relevance:** Cite this as the simulation-engine reference. The SUMO documentation on the taxi device, TraCI, and emission models is cited as online documentation.

**To find:** a recent study that uses SUMO's taxi or demand-responsive transport features. Search Google Scholar for "SUMO taxi device", "SUMO demand responsive transport", or "SUMO robotaxi". Add at least one.

---

## 7. Synthesis and research gap

| Theme | What prior work establishes | Gap this project addresses |
|---|---|---|
| Forecasting | Short-term zone-level demand is predictable, and deep and tree models beat naive baselines [3–5] | Forecasting on **2025 post-congestion-pricing** data, evaluated by how much it improves dispatch, not only by accuracy |
| Rebalancing | Rebalancing is essential, and forecast-driven repositioning helps [7–9] | Repositioning tested in **SUMO microsimulation with travel times calibrated to observed trips**, rather than an abstract network model |
| Fleet sizing | NYC demand could be served by a much smaller fleet in theory [10–11] | An **online, forecast-based** F_min under explicit service targets, compared with a reactive baseline on identical demand |
| Energy and emissions | Electric autonomous taxis can cut emissions, but empty miles offset part of the gain [13–15] | **Separates** the effects of electrification, autonomous idle behaviour, predictive dispatch, and fleet reduction (S0→S4) |

**Gap statement (draft, rewrite in your own words):** Prior studies show in theory that a smaller, well-managed fleet could serve NYC taxi demand, and that electric autonomous fleets could cut emissions. However, these effects are usually studied separately, with idealised travel models or perfect knowledge of future demand. This project measures each effect separately and in sequence: electrification, autonomous idle behaviour, ML-forecast-driven repositioning, and fleet reduction. It uses one controlled SUMO simulation of Manhattan with travel times calibrated to observed 2025 taxi trips.

## 8. Reading notes

| # | Read? | Verified citation? | My key takeaway |
|---|---|---|---|
| 1 | ☐ | ☐ | |
| 2 | ☐ | ☐ | |
| 3 | ☐ | ☐ | |
| 4 | ☐ | ☐ | |
| 5 | ☐ | ☐ | |
| 6 | ☐ | ☐ | |
| 7 | ☐ | ☐ | |
| 8 | ☐ | ☐ | |
| 9 | ☐ | ☐ | |
| 10 | ☐ | ☐ | |
| 11 | ☐ | ☐ | |
| 12 | ☐ | ☐ | |
| 13 | ☐ | ☐ | |
| 14 | ☐ | ☐ | |
| 15 | ☐ | ☐ | |
| 16 | ☐ | ☐ | |
