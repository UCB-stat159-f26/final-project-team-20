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

Put `callsforservice_csv.csv` (Transparency Hub, "Calls for Service") in `data/raw/`, then from the repository root run `make q01`. This executes the notebook and runs the tests.