# Data

`raw/` holds original downloads and is not committed. `data/raw/.gitkeep` keeps the folder in git. Cleaned files for a question live in `questions/qXX_*/processed/`.

What a fresh clone needs:

- Q1, Q2, Q7, Q8, and `audit/00_data_audit.ipynb` read `data/raw/callsforservice_csv.csv`. Q2, Q7, and the audit also read `data/raw/Berkeley_PD_Cases_2016_to_Current.csv`. Q8 and the audit also read the only `data/raw/Collision_Data*.csv`. Q7 and Q8 each have a `download_data.py`. The URLs in those two scripts are still `TODO_URL`.
- Q3 and Q4 read files created by `python questions/q03_crime_vs_stops/get_data.py`. The filenames, sources, and checksums are in those questions' READMEs.
- Q5 and Q6 do not read `data/raw/`. Their snapshots are committed under each question's `data/` folder. `download_data.py` in those folders refreshes the snapshots.

Use of Force is listed on the Transparency Hub and is not used by these eight questions.
