# Q2: Weekday vs. weekend activity

Are weekends associated with different patterns of police activity than weekdays?

Owner: Gerald Liu. Datasets: Calls for Service, Crime Data ("Berkeley PD Cases 2016 to Current"). Compare daily volume, hourly timing and the mix of call and crime types on weekends (Sat-Sun) and weekdays, 2021-2025.

Status: complete

## Files

- `functions.py`: `load_cases`, `add_day_type`, `daily_counts`, `hourly_rate_by_day_type`, `share_by_day_type`, `permutation_test_mean_diff` (all documented). Calls are loaded with `load_calls` from the Q1 folder so both questions clean the data the same way.
- `test_functions.py`: tests for every function
- `analysis.ipynb`: full analysis; writes to `figures/` and `tables/`
- `narrative.md`: this question's section of the final report

## How to