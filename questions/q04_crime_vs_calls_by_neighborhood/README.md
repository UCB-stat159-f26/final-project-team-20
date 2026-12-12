# Q4: Crime vs. calls by neighborhood

## Question

Does the relationship between reported crime and police calls vary across neighborhoods?

Owner: Kassem Lim. Datasets: Crime Data, Calls for Service. Relate crime and calls within neighborhoods and compare that relationship across areas.

Status: analysis complete; see `analysis.ipynb` and `narrative.md`

## Method

From the repository root, with the `stat159-final` environment active:

```bash
# run analysis.ipynb, then this folder's tests
make q04
# this question's tests only
pytest questions/q04_crime_vs_calls_by_neighborhood/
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
data automatically:** its data cell calls `get_data.ensure_raw` from this folder's own
`get_data.py` (a copy of Q3's, so Q4 does not depend on the Q3 folder). It downloads any of
the three files it reads that is missing from `data/raw/`, keeps the ones already there, and
prints each file's SHA-256 check. So `make q04` works on a fresh clone or on Binder (it needs
an internet connection the first time; about 67 MB in total, mostly the calls file). To
download by hand, run `python questions/q04_crime_vs_calls_by_neighborhood/get_data.py` from
the repository root (`--force` downloads everything again). The hub crime CSV
(`berkeley_pd_cases_2016_current.csv`) is not read by the notebook and is not downloaded
automatically; it is listed below only for the file comparison. The BPD sources are live, so
a new download can differ from the snapshot below; the hash check then reports "DIFFERS"
instead of failing. Download dates are UTC.

| File in `data/raw/` | Source | Downloaded | Rows x columns | SHA-256 |
| --- | --- | --- | --- | --- |
| `berkeley_pd_calls_for_service_2019_current.csv` | "Berkeley PD Calls for Service (2019 - Current, CSV)", <https://www.arcgis.com/sharing/rest/content/items/272dfb0d5c5144679368fb2f97422a35/data> | 2026-12-11 | 363,393 x 12 | `af8bc7b1fc2dbaf9c751f643fd82b34cb600409bb944207cd8be254487602008` |
| `berkeley_pd_cases_latlon_2024_current.csv` | BPD feature layer `cases_latlon`, <https://services7.arcgis.com/vIHhVXjE1ToSg0Fz/arcgis/rest/services/cases_latlon/FeatureServer/0>, query `Occurred_Datetime >= DATE '2023-12-31'`, all fields, paged by `ObjectId` | 2026-12-11 | 38,822 x 15 | `f43a7e1ef206872762f877b1f5b58ec43f11d46e1a257e40c60869b2d8d20861` |
| `berkeley_pd_cases_2016_current.csv` | "Berkeley PD Cases 2016 to Current" (the hub's crime CSV), <https://www.arcgis.com/sharing/rest/content/items/2501f4e4924046afa2a2be6a685bc9b2/data> | 2026-12-11 | 152,030 x 10 | `7a45811056eb7aca1b54831c725d2fb34523537e78c4a9bdb8987e55765c67c5` |
| `berkeley_neighborhoods.geojson` | City of Berkeley "Neighborhoods" layer (Office of Economic Development, January 2023), <https://services1.arcgis.com/IYiCpZoSIq9lAxi8/arcgis/rest/services/Neighborhoods/FeatureServer/8> | 2026-12-11 | 24 polygons | `da833a71eb03138136e4e94dfbab41be3eb7c378d2ba1cc8e8358d73e946f327` |

Row counts include every row in the file. The two hub CSVs start with an unnamed row-index
column. Despite its title, the calls file starts on 2021-01-01.

### Which files `load_raw` accepts

The BPD tables come in several exports with different column spellings and time formats.
`load_raw` maps them to the names the code uses and converts every time to
America/Los_Angeles local time.

| Kind | File | Column names | Time stored as | Has `lat`/`lon` |
| --- | --- | --- | --- | --- |
| calls | `berkeley_pd_calls_for_service_2019_current.csv` (used in the analysis) | `Incident Number` | text with offset, e.g. `2026-12-09 05:41:45-08:00` | – |
| calls | `callsforservice_csv.csv` (the team's common file) | `Incident_Number` | UTC text, e.g. `2026/12/09 13:41:45+00` | – |
| crime | `berkeley_pd_cases_latlon_2024_current.csv` (used in the analysis) | `Case_Number` | UTC milliseconds | yes |
| crime | `Berkeley_PD_Cases_2016_to_Current.csv` (the team's common file) | `Case_Number` | UTC text | no |
| crime | `berkeley_pd_cases_2016_current.csv` (hub CSV) | `Case Number` | local text | no |

The two calls files agree. All 362,868 incidents they share get the same local time, block
and source, and both give the same counts in the window (144,913 calls, 107,164 from the
community), so either file can be used for the calls. Crime files without `lat`/`lon` load
with empty coordinates and a warning. They cannot place crimes in neighborhoods or build
the block lookup, so the analysis uses `cases_latlon` for crime.

## Data decisions

- **Window.** 2024-01-01 to 2026-05-26 inclusive, in America/Los_Angeles local dates.
  This matches Q3 (it is the range the stop data covers), so the two questions describe the
  same period. Call timestamps carry a `-08:00`/`-07:00` offset and are converted to local
  time; the `cases_latlon` timestamps are UTC milliseconds and are converted the same way.
  82 calls have no timestamp and are dropped.
- **Counting unit.** Calls: one row per `Incident Number` (already unique). Crime: distinct
  `Case_Number` (the file has one row per statute).
- **Which calls.** The main analysis uses community-generated calls, `Source` in
  `Telephone`, `911 Call` or `OnLine`. All calls (including `Officer Initiated`, e.g.
  "Traffic Stop" and "Pedestrian Stop" call types) are shown side by side for comparison.
  Officer-initiated entries record police activity, much of it the same stops that appear
  in the stop data, rather than residents asking for help.
- **Area.** The 24 City of Berkeley neighborhoods. Crime records are placed by a
  point-in-polygon spatial join of their coordinates.
- **Calls have no coordinates.** The calls CSV has only `Block Address` and `ZIP Code`.
  (BPD's calls layer with coordinates, "Calls For Service Complete Public", rejects every
  query.) Each call is therefore given the neighborhood that most crime points at the same
  block address fall in (the lookup uses every located crime point from 2024 on). Block
  addresses are compared after upper-casing, collapsing spaces, dropping a trailing
  ", BERKELEY" and putting the two streets of an intersection in alphabetical order. The
  notebook places **97.7% of community-generated calls (104,726 of 107,164) and 97.5% of all
  calls (141,278 of 144,913)** in the window; the rest are at block addresses with no
  located crime point and are counted as unassigned (`tables/coverage.csv`). Of the 2,439
  block addresses in the lookup, 194 have crime points in more than one neighborhood (mostly
  boundary streets); they take the majority neighborhood.
- **Crime locations.** The hub's crime CSV has no coordinates, so locations come from the
  BPD `cases_latlon` layer, which holds the same records plus `lat`/`lon`. Cross-check: of
  the 38,774 distinct (case number, statute) pairs dated 2024 or later in the hub CSV,
  38,773 also appear in `cases_latlon`. The layer is not listed in the hub's search page; it
  appears to back the hub's crime dashboard.
- **Placeholder coordinates.** 1,584 `cases_latlon` rows (4.1%) have `lat` and `lon` equal
  to `-361` and no block address. They cannot be placed and are counted as unassigned.
- **Outside every polygon.** About 0.6% of crime points with valid coordinates fall outside
  all 24 neighborhoods (e.g. parts of the Marina and a few boundary blocks). They are
  counted and reported as unassigned.
- **Small denominators.** Neighborhoods with very few crimes give unstable call-to-crime
  ratios, so a ratio is reported only for neighborhoods with at least 100 crime cases in the
  window (`MIN_CRIMES` in the notebook). At 100 cases, Poisson noise in the crime count alone
  is about 10% of the ratio. Only Cragmont (95 cases) falls below this and is flagged rather
  than ranked.
- **UC Berkeley campus.** The campus is patrolled mainly by UCPD, whose calls and incidents
  are not in BPD data, so BPD counts for the "University of California Berkeley"
  neighborhood understate police activity there.
- **Spelling.** The source layer spells one neighborhood "Berekley Hills". The raw file is
  left unchanged; outputs use "Berkeley Hills".
