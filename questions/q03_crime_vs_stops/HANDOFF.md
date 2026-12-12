# Handoff notes: Q3 and Q4 (Kassem Lim)

These notes cover both of my questions:

- Q3: `questions/q03_crime_vs_stops/`
- Q4: `questions/q04_crime_vs_calls_by_neighborhood/`

## What was done

- **Data.** Crime, calls and stop data, plus City of Berkeley neighborhood boundaries, are
  documented in each question's README (source URL, download date, rows x columns, SHA-256).
  `questions/q03_crime_vs_stops/get_data.py` re-downloads every raw file both questions use
  into `data/raw/` and checks the hashes.
- **Common unit and window.** Both questions compare the 24 City of Berkeley neighborhoods over
  2024-01-01 to 2026-05-26 (local dates), which is the range of the stop data.
  - Crime cases and stops are placed by coordinates.
  - Calls are placed through their block address, using the crime points at the same block.
  - Crime is counted as distinct `Case_Number`, stops as distinct `LEA_Record_ID`, calls as
    `Incident Number`.
- **Functions and tests.** Each question's `functions.py` has documented functions (NumPy-style
  docstrings) with tests in `test_functions.py`: 40 tests for Q3, 50 for Q4. Q4 is
  self-contained. Its generic helpers (`to_local_datetime`, `filter_to_window`,
  `load_neighborhoods`, `assign_neighborhood`, `counts_by_area`, `merge_area_counts`,
  `area_correlation`) are copies of Q3's, so the folders do not import from each other.
- **Team file formats.** Both `load_raw` functions also read the team's common files
  (`callsforservice_csv.csv`, `Berkeley_PD_Cases_2016_to_Current.csv`): underscore or space
  column names, BOM, and UTC text times such as `2025/05/11 06:00:00+00`. See each README's
  "Which files `load_raw` accepts".
- **Notebooks.** Both `analysis.ipynb` files run top to bottom with `make q03` / `make q04`.
  - Row-level cleaned files go to `data/processed/q03/` and `data/processed/q04/` (not
    committed) and are reused while they are newer than their inputs.
  - Small per-neighborhood tables go to `processed/` and `tables/` (committed).
  - Figures go to `figures/`.
- **Writing.** Each question's `narrative.md` has motivation, assumptions, method
  justification and findings, with figures referenced by relative path, ready to be displayed
  by `report/main_narrative.ipynb`.

Headline results (details in the narratives):

- Q3: more reported crime goes with more stops (Spearman rho 0.84 over 24 neighborhoods).
  Commercial and through-traffic areas sit above the trend; the hill neighborhoods sit far
  below it.
- Q4: community-generated calls track crime almost proportionally (rho 0.98). Calls per crime
  vary only modestly, from 3.8 to 5.9 against 4.7 citywide. Larger differences appear only
  when officer-initiated calls are included.

## How to reproduce

```bash
conda activate stat159-final
python questions/q03_crime_vs_stops/get_data.py   # downloads raw files into data/raw/
make q03
make q04
pytest --import-mode=importlib                    # see the pytest note below
```

## What is left

- Rewrite the "Personal reflections" bullets in `contributions/kassem.md` in my own words.
- Have a teammate review the pull request.
- Optional robustness check, listed as future work in both narratives: repeat Q3/Q4 by ZIP
  code. Crime and calls carry ZIP codes; stops would need a spatial join to ZIP boundaries.
- Optional: add population or traffic denominators.

## Proposed shared-file changes

I did not edit these files; they belong to the group or to their owners.

1. **`pytest.ini`: make `pytest` / `make test` work from the repository root.** It currently
   fails for everyone, on `main` as well, with 7 "import file mismatch" collection errors.
   All eight question folders contain `test_functions.py` and pytest's default import mode
   cannot tell them apart. Proposed one-line addition under `[pytest]`:

   ```ini
   addopts = --import-mode=importlib
   ```

   With that flag all tests are collected and pass (`pytest --import-mode=importlib` gives
   the same result today). `make q03`-style targets are unaffected because they test one
   folder at a time.
2. **`report/main_narrative.ipynb`.** The Q3 and Q4 "Owner: [MEMBER 2 NAME]" labels should say
   "Kassem Lim".
3. **`data/README.md`: download links.** Suggested entries for the datasets I used:
   - Stop Data (2024 - Current):
     <https://www.arcgis.com/sharing/rest/content/items/078f7d987228453ca30cf7a99311d8de/data>
   - Calls for Service (2019 - Current, CSV; actually starts 2021-01-01):
     <https://www.arcgis.com/sharing/rest/content/items/272dfb0d5c5144679368fb2f97422a35/data>
   - Crime Data, "Berkeley PD Cases 2016 to Current" (CSV, no coordinates):
     <https://www.arcgis.com/sharing/rest/content/items/2501f4e4924046afa2a2be6a685bc9b2/data>
   - Crime Data with coordinates, BPD `cases_latlon` feature layer (query it; see
     `get_data.py`):
     <https://services7.arcgis.com/vIHhVXjE1ToSg0Fz/arcgis/rest/services/cases_latlon/FeatureServer/0>
   - City of Berkeley neighborhoods (not a BPD dataset):
     <https://services1.arcgis.com/IYiCpZoSIq9lAxi8/arcgis/rest/services/Neighborhoods/FeatureServer/8>
4. **`src/common.py`: implement `load_dataset`.** A possible mapping, using the file names in
   `data/raw/`:
   - `"stops"` -> `berkeley_pd_stop_data.csv`
   - `"calls"` -> `berkeley_pd_calls_for_service_2019_current.csv`
   - `"crime"` -> `berkeley_pd_cases_latlon_2024_current.csv` (or the hub CSV
     `berkeley_pd_cases_2016_current.csv` if coordinates are not needed)

   The parsing in my `load_raw` functions (text dtypes, explicit time-zone conversion,
   `-361` coordinates set to missing) could move there. The generic neighborhood helpers that
   Q3 and Q4 now duplicate could also move to a shared module once the group agrees.
5. **`.gitignore`.** The row-level cleaned files in `data/processed/q03/` and
   `data/processed/q04/` are intentionally not committed but currently show up as untracked.
   Suggested line: `data/processed/*/*.parquet`.
6. **`environment.yml`.** No change needed. Everything used is already listed (pandas,
   geopandas, scipy, matplotlib, pyarrow, nbconvert, pytest).
7. **`Makefile` (optional).** `make q03` / `make q04` fail on a fresh clone until the raw data
   are downloaded. A `data` target that runs `get_data.py`, or a shared download script, would
   help. `make all` would also need the raw files.

## Notes for the main report

- **Date window.** Q3 and Q4 use 2024-01-01 to 2026-05-26 (local dates). That differs from
  the team's common window (January 2021 to June 2026, see Lukas's `audit/audit_summary.md`). Stop
  data only starts in 2024, so Q3 cannot use the earlier years. Q4 uses the same window as Q3
  so the two neighborhood comparisons cover the same period. The main report should say that
  each question uses its own window and name it in each section, not imply one window for
  the whole report.
- **Time zones (checked against the audit and Q1's `parse_bpd_datetime`).** The team's
  feature-service exports store `CreateDatetime` and `Occurred_Datetime` in UTC (`+00`), so
  converting them to America/Los_Angeles is correct. My files were already handled
  correctly:
  - the hub calls CSV carries its own `-08:00`/`-07:00` offset;
  - `cases_latlon` stores UTC milliseconds;
  - the hub cases CSV (`berkeley_pd_cases_2016_current.csv`) is already in local time.

  For example, case 2026-00054436 is `2026/12/08 08:39:00+00` in the team file,
  `1796719140000` in `cases_latlon` and `2026-12-08 00:39:00` in the hub CSV: all three are
  00:39 Berkeley time. No Q3/Q4 result changed.

## Open questions for the team

- **Shared geography.** The neighborhood polygons and the block-address-to-neighborhood
  lookup could serve other area-level questions too (e.g. Q6 collisions/stops by area, Q8
  call hotspots). Should we standardize on neighborhoods across the report?
- **Overlap with Q7.** Q7 (calls vs. crime, monthly) uses the same two datasets as Q4. We
  should use the same calls file, the same crime counting unit (distinct cases) and ideally
  the same window, so the two sections agree.
- **Storing data.** The raw files (about 90 MB) are not committed. Do we commit small
  processed subsets, use Zenodo/Hugging Face, or rely on download scripts?
- **Where `get_data.py` lives.** It sits in the Q3 folder but also serves Q4. If the group
  wants one shared download script, it could move to a top-level `scripts/` folder.
