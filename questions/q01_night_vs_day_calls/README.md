# Q1: Night vs. day calls

## Question

Do certain types of police calls happen more frequently at night than during the day?

Owner: Gerald Liu. Dataset: Calls for Service. Compare how often each call type occurs at night (8pm-4am) versus during the day, 2021-2025.

Status: complete

## Files

- `functions.py`: `parse_bpd_datetime`, `load_calls`, `label_time_of_day`, `night_share_by_type`, `hourly_profile`, `plot_hourly_heatmap` (all documented)
- `test_functions.py`: tests for every function
- `analysis.ipynb`: full analysis; writes to `figures/` and `tables/`
- `narrative.md`: this question's section of the final report

## Method

Put `callsforservice_csv.csv` (Transparency Hub, "Calls for Service") in `data/raw/`, then from the repository root run `make q01`. This executes the notebook and runs the tests. If the file is missing, the notebook downloads it automatically (the ArcGIS feature-service export with UTC `+00` times, the format `parse_bpd_datetime` reads), so it also runs on a fresh clone or on Binder; to download it by hand, run `python questions/q01_night_vs_day_calls/download_data.py`. If `data/raw/` already has a `callsforservice_csv.csv` in another format (Q7's script saves the Hub CSV under the same name), the notebook stops and explains how to fix it instead of reading the wrong file.