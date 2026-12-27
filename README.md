# HVAC Fault Assistant on Databricks

Finds faults in a chiller plant from its sensor data, tells a service manager which part of the plant to check, and answers plain-English questions through a Databricks Genie space.

![Genie answer](docs/genie_answer.png)

## Data
LBNL Fault Detection and Diagnostics dataset, chiller plant (EnergyPlus-Modelica simulation, Chicago weather, 2018). 24 scenarios: one fault-free plant and 23 faults (valves, sensor biases, fouling, control). The 1-minute data was resampled to 15 minutes with `shrink.py` (840,864 rows, 82 columns).

## Pipeline
1. `shrink.py`: resample and label the 24 CSV files, save as Parquet
2. Upload to a Unity Catalog volume, build Delta tables with SQL (`chiller_bronze`, `chiller_silver`, `chiller_hourly`)
3. Detector: one model per sensor signal, trained only on the fault-free plant using weather and time of day. An hour is flagged when a signal leaves its normal band (99.5% limit); a day raises an alarm when 6 or more hours are flagged
4. Results saved to `chiller_detections` and `chiller_detection_summary`
5. Genie space "Chiller Plant Fault Assistant" with instructions written for service managers

Train, limit and test data use different months (train: odd months; limits: Feb, Jun, Oct; test: Apr, Aug, Dec).

## Results (test months: 92 days)
- False alarm rate: 1.1% (1 day out of 92 on the fault-free plant)
- Reliably detected (alarm on 50%+ of days): 7 faults, including stuck and leaking three-way valves and 2 C sensor biases on cooling tower 1
- Partly detected (5 to 50%): 6 faults
- Not detected (under 5%): 10 faults, mostly small sensor biases and mild fouling
- For 12 of the 13 detected faults, the signal that alarms first points to the right part of the plant

![Missed faults](docs/missed_chart.png)

Valve faults cut plant energy use by up to about a third, because the plant stops delivering the cooling it should. So lower energy is not a good sign on its own.

## Limitations
- Simulated data, not a real plant
- Only 3 test months
- Two chiller fouling files are in the dataset but not described in its documentation
- The detector misses small faults; it catches the expensive ones

## Next step
An AI agent that turns each detected fault into a technician work order, with automatic checks on every order.
