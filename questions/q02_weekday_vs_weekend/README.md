# Q2: Weekday vs. weekend activity

## Question

Are weekends associated with different patterns of police activity than weekdays?

Owner: Gerald Liu. Datasets: Calls for Service, Crime Data ("Berkeley PD Cases 2016 to Current"). Compare daily volume, hourly timing and the mix of call and crime types on weekends (Sat-Sun) and weekdays, 2021-2025.

Status: complete

## Files

- `functions.py`: `load_cases`, `add_day_type`, `daily_counts`, `hourly_rate_by_day_type`, `share_by_day_type`, `permutation_test_mean_diff` (all documented). Calls are loaded with `load_calls` from the Q1 folder so both questions clean the data the same way.
- `test_functions.py`: tests for every function
- `analysis.ipynb`: full analysis; writes to `figures/` and `tables/`
- `narrative.md`: this question's section of the final report

## Method

Put `callsforservice_csv.csv` ("Calls for Service") and `Berkeley_PD_Cases_2016_to_Current.csv` ("Berkeley PD Cases 2016 to Current") from the Transparency Hub in `data/raw/`, then from the repository root run `make q02`. It takes about a minute because the permutation tests shuffle 10,000 times. If either file is missing, the notebook downloads it automatically (the ArcGIS feature-service exports with UTC `+00` times, the format `parse_bpd_datetime` reads), so it also runs on a fresh clone or on Binder; to download them by hand, run `python questions/q02_weekday_vs_weekend/download_data.py`. If `data/raw/` already has one of these files in another format (Q7's script saves the Hub CSVs under the same names), the notebook stops and explains how to fix it instead of reading the wrong file.

## Troubleshooting

- **Close the notebook in VS Code before running `make q02`.** `make` rewrites the file; if it is open, VS Code reports "The content of the file is newer" and you can lose edits.
- **Use the `stat159-final` kernel.** If the notebook's kernel (top right in VS Code) is another environment, `make` runs it there and imports such as numpy can fail. Switch it with Select Another Kernel → Python Environments → stat159-final.
- **Newer pandas versions** warn that `.dt.dayofweek` is deprecated; this code uses `.dt.day_of_week`, which works on both old and new versions.