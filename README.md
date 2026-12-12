# Berkeley Police Department: calls, cases, stops, and collisions

Eight questions about whether the timing, volume, and location of Berkeley police calls line up with reported cases, stops, and traffic collisions. Each person owns two questions. The main report only displays saved narratives, figures, and tables.

The datasets are Calls for Service, Cases, Stop Data, and Collision Data from the [Berkeley Police Transparency Hub](https://bpd-transparency-initiative-berkeleypd.hub.arcgis.com/search). Use of Force is not used. Raw downloads are not in git. See `data/README.md`.

| Question | Owner | Datasets | Narrative | Notebook |
| --- | --- | --- | --- | --- |
| Q1 Night vs. day calls | Gerald Liu | Calls | [narrative](questions/q01_night_vs_day_calls/narrative.md) | [notebook](questions/q01_night_vs_day_calls/analysis.ipynb) |
| Q2 Weekday vs. weekend | Gerald Liu | Calls, cases | [narrative](questions/q02_weekday_vs_weekend/narrative.md) | [notebook](questions/q02_weekday_vs_weekend/analysis.ipynb) |
| Q3 Crime vs. police stops | Kassem Lim | Cases, stops | [narrative](questions/q03_crime_vs_stops/narrative.md) | [notebook](questions/q03_crime_vs_stops/analysis.ipynb) |
| Q4 Crime vs. calls by neighborhood | Kassem Lim | Cases, calls | [narrative](questions/q04_crime_vs_calls_by_neighborhood/narrative.md) | [notebook](questions/q04_crime_vs_calls_by_neighborhood/analysis.ipynb) |
| Q5 Collisions and stops by hour | Tyler | Collisions, stops | [narrative](questions/q05_collisions_stops_by_hour/narrative.md) | [notebook](questions/q05_collisions_stops_by_hour/analysis.ipynb) |
| Q6 Collisions and stops by area | Tyler | Collisions, stops, beats | [narrative](questions/q06_collisions_stops_by_area/narrative.md) | [notebook](questions/q06_collisions_stops_by_area/analysis.ipynb) |
| Q7 Calls vs. crime by month | Lukas | Calls, cases | [narrative](questions/q07_calls_vs_crime_monthly/narrative.md) | [notebook](questions/q07_calls_vs_crime_monthly/analysis.ipynb) |
| Q8 Call hotspots vs. collisions | Lukas | Calls, collisions | [narrative](questions/q08_call_hotspots_vs_collisions/narrative.md) | [notebook](questions/q08_call_hotspots_vs_collisions/analysis.ipynb) |

## Start here

- [Main narrative](report/main_narrative.ipynb)
- Website: TODO until GitHub Pages is live
- [AI documentation](ai-documentation.txt)
- [Contributions](contributions/README.md)
- [Data notes](data/README.md)

## Repository

```text
questions/q01_*/ ... q08_*/   one folder per question
report/main_narrative.ipynb   report, no heavy computation
audit/                        data audit for calls, cases, and collisions
data/raw/                     local downloads, not committed
contributions/                what each person did
ai-documentation.txt          how each person used AI tools
```

## Quick start

```bash
make env
make all
make test
make site
```

`make q01` through `make q08` run one question. Q7 and Q8 need the Hub URLs filled in inside their `download_data.py` files before a fresh clone can download raw data. Q5 and Q6 ship a committed snapshot.

[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/UCB-stat159-f26/final-project-team-20/HEAD)

Code is MIT (`LICENSE`). Text and figures are CC-BY 4.0. The police data stays under the City of Berkeley's terms (`LICENSE-DATA-TEXT.md`).
