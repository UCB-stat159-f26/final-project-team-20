# Q3: Crime vs. police stops

## Question

Do areas with more reported crimes also receive more police stops?

Owner: Kassem Lim. Datasets: Crime Data, Stop Data. Compare crime counts and stop counts across areas.

Status: analysis complete; see `analysis.ipynb` and `narrative.md`

## Method

From the repository root, with the `stat159-final` environment active:

```bash
# run analysis.ipynb, then this folder's tests
make q03
# this question's tests only
pytest questions/q03_crime_vs_stops/
# every question's tests (see the note below)
pytest --import-mode=importlib
```

Plain `pytest` (and `make test`) from the repository root currently fails for everyone,
on `main` as well, with "import file mismatch" errors: all eight question folders have a
file called `test_functions.py` and pytest's default import mode cannot tell them apart.
`pytest --import-mode=importlib` avoids this. A one-line `pytest.ini` fix is proposed in
`questions/q03_crime_vs_stops/HANDOFF.md`.

## Datasets

Raw files live in `data/raw/`, which is not committed. **The notebook downloads missing
data automatically:** its data cell calls `get_data.ensure_raw`, which downloads any of the
three files it reads that is missing from `data/raw/`, keeps the ones already there, and
prints each file's SHA-256 check. So `make q03` works on a fresh clone or on Binder (it
needs an internet connection the first time; about 12 MB in total). To download by hand,
run `python questions/q03_crime_vs_stops/get_data.py` from the repository root; it also
fetches the hub crime CSV used for the cross-check below (`--force` downloads everything
again). Q4 has its own copy of the script. The BPD sources are live, so a new download can
differ from the snapshot below; the hash check then reports "DIFFERS" instead of failing.

All sources were found through the BPD Transparency Hub
(<https://bpd-transparency-initiative-berkeleypd.hub.arcgis.com/search>) or the City of
Berkeley's ArcGIS account. Download dates are UTC.

| File in `data/raw/` | Source | Downloaded | Rows x columns | SHA-256 |
| --- | --- | --- | --- | --- |
| `berkeley_pd_stop_data.csv` | "Berkeley PD Stop Data (2024 - Current)", <https://www.arcgis.com/sharing/rest/content/items/078f7d987228453ca30cf7a99311d8de/data> | 2026-10-29 (copied from our Project 2 repo, unchanged) | 10,931 x 58 | `52eecf738f2021dc2fd165903db691d48a6bac17b25dfa45b7a37e0ba95938b3` |
| `berkeley_pd_cases_latlon_2024_current.csv` | BPD feature layer `cases_latlon`, <https://services7.arcgis.com/vIHhVXjE1ToSg0Fz/arcgis/rest/services/cases_latlon/FeatureServer/0>, query `Occurred_Datetime >= DATE '2023-12-31'`, all fields, paged by `ObjectId` | 2026-12-11 | 38,822 x 15 | `f43a7e1ef206872762f877b1f5b58ec43f11d46e1a257e40c60869b2d8d20861` |
| `berkeley_pd_cases_2016_current.csv` | "Berkeley PD Cases 2016 to Current" (the hub's crime CSV), <https://www.arcgis.com/sharing/rest/content/items/2501f4e4924046afa2a2be6a685bc9b2/data> | 2026-12-11 | 152,030 x 10 | `7a45811056eb7aca1b54831c725d2fb34523537e78c4a9bdb8987e55765c67c5` |
| `berkeley_neighborhoods.geojson` | City of Berkeley "Neighborhoods" layer (Office of Economic Development, January 2023), <https://services1.arcgis.com/IYiCpZoSIq9lAxi8/arcgis/rest/services/Neighborhoods/FeatureServer/8> | 2026-12-11 | 24 polygons | `da833a71eb03138136e4e94dfbab41be3eb7c378d2ba1cc8e8358d73e946f327` |

Row counts include every row in the file. The stop CSV has 57 named columns plus one
blank trailing column. The crime CSV's first column is an unnamed row index.

### Which crime files `load_raw(path, "crime")` accepts

The BPD cases table comes in several exports with different column spellings and time
formats. `load_raw` maps them to the same columns (`Case_Number`, `Occurred_Datetime`,
`Block_Address`, ...) and converts every time to America/Los_Angeles local time:

| File | Column names | `Occurred_Datetime` stored as | Has `lat`/`lon` |
| --- | --- | --- | --- |
| `berkeley_pd_cases_latlon_2024_current.csv` (used in the analysis) | `Case_Number` | UTC milliseconds, e.g. `1796719140000` | yes |
| `Berkeley_PD_Cases_2016_to_Current.csv` (the team's common file) | `Case_Number` | UTC text, e.g. `2026/12/08 08:39:00+00` | no |
| `berkeley_pd_cases_2016_current.csv` (hub CSV) | `Case Number` | local text, e.g. `2026-12-08 00:39:00` | no |

All three give the same local time for the same case: 2026-00054436 occurred at
2026-12-08 00:39 Berkeley time. On 2026-12-11, 24,588 of the 24,589 cases found in all
three files matched exactly; the one exception looks like a record edited between
snapshots. Files without `lat`/`lon` load with empty coordinates and a warning, because
those crimes cannot be placed in a neighborhood. That is why the analysis uses
`cases_latlon`. The stop file has a single layout.

## Data decisions

- **Window.** 2024-01-01 to 2026-05-26 inclusive, in America/Los_Angeles local dates.
  This is the range the stop data covers; crime data runs later and is cut to match.
  Stop dates are already local. The `cases_latlon` timestamps are UTC milliseconds and
  are converted to local time before filtering.
- **Counting unit.** Crime: distinct `Case_Number` (the files have one row per statute,
  so one case can span several rows). Stops: distinct `LEA_Record_ID` (the file has one
  row per person stopped).
- **Area.** The 24 City of Berkeley neighborhoods. Neither crime file has a beat or district,
  and the stop file has only latitude/longitude, so each record is placed in a
  neighborhood by a point-in-polygon spatial join.
- **Crime locations.** The hub's crime CSV has no coordinates, so locations come from the
  BPD `cases_latlon` layer, which holds the same records plus `lat`/`lon`. Cross-check:
  of the 38,774 distinct (case number, statute) pairs dated 2024 or later in the hub CSV,
  38,773 also appear in `cases_latlon`. The layer is not listed in the hub's search page;
  it appears to back the hub's crime dashboard.
- **Placeholder coordinates.** 1,584 `cases_latlon` rows (4.1%) have `lat` and `lon`
  equal to `-361` and no block address. These are treated as missing and cannot be placed.
- **Records that cannot be placed.** In the window, 464 of 10,650 stops (4.4%) were not
  placed: 87 have no coordinates and 377 fall outside all 24 neighborhoods (most were
  recorded in Emeryville, Oakland or Albany). Of 23,279 crime cases, 849 (3.6%) were not
  placed: 702 have no usable coordinates and 147 fall outside every polygon. They are
  counted as unassigned in `tables/coverage.csv`, not dropped silently.
- **Stop coordinate precision.** Stop latitude/longitude are rounded to about three
  decimal places (roughly 100 m), so stops near a boundary can land in the neighboring area.
- **UC Berkeley campus.** The campus is patrolled mainly by UCPD, whose incidents and
  stops are not in BPD data, so BPD counts for the "University of California Berkeley"
  neighborhood understate police activity there.
- **Spelling.** The source layer spells one neighborhood "Berekley Hills". The raw file
  is left unchanged; outputs use "Berkeley Hills".
