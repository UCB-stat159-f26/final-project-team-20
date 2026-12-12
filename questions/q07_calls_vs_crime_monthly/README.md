# Q7: Calls vs. crime by month

## Question

Are some categories of police calls more common during months with higher reported crime?

Owner: Lukas. The written results are in `narrative.md`.

## Datasets

Calls for Service (`data/raw/callsforservice_csv.csv`) and Cases (`data/raw/Berkeley_PD_Cases_2016_to_Current.csv`), January 2021 through June 2026. Reported crime is the number of distinct case numbers, not statute rows and not arrests.

If either file is missing, run this from the repository root. It writes into `data/raw/` and skips files that are already there. The URLs in the script are `TODO_URL` until they are filled in.

```bash
python questions/q07_calls_vs_crime_monthly/download_data.py
```

## Method

Spearman correlation of monthly case counts with the ten largest call categories, repeated on month-over-month changes and on each category's share of calls, with Benjamini-Hochberg adjustment inside each version. From the repository root:

```bash
make q07
```

## Findings

See `narrative.md`. Four call categories survive the level test after adjustment. Only disturbance still survives on month-over-month changes.

## Limitations

A correlation that survives is not a cause. Associations that appear only in the monthly levels can be a shared trend. See `narrative.md`.
