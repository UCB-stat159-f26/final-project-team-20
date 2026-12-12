# Kassem Lim

## What I did

I owned Q3 (crime vs. police stops) and Q4 (crime vs. calls for service by neighborhood). I
gathered and documented the crime, calls and stop data for these questions (sources,
download dates, checksums and a download script), chose the City of Berkeley's 24
neighborhoods as the common geographic unit, and placed every record in a neighborhood,
using coordinates for stops and crime and block addresses for calls. I wrote and tested the
functions in `questions/q03_crime_vs_stops/functions.py` and
`questions/q04_crime_vs_calls_by_neighborhood/functions.py`, built both analysis notebooks
and their figures, and wrote the two narrative sections.

## Personal reflections

_Draft notes - to be rewritten in my own words before we combine the files._

- No common area field: crime and calls only had block addresses and ZIP codes, stops only
  had coordinates; deciding on neighborhoods and finding a crime layer with coordinates took
  longer than the analysis itself.
- Counting units matter: crime has one row per statute and stops one row per person, so
  naive row counts would have overstated both.
- Time zones: three different timestamp formats (UTC milliseconds, local with offset, local
  date only) for one shared window.
- Q4 result was not what I expected: alarms looked like the obvious explanation for high
  call-to-crime ratios but did not hold up once checked across all neighborhoods.
- Separating community-generated from officer-initiated calls changed the Q4 story and tied
  it back to Q3.
- Frustrating: plain `pytest` from the repo root fails because every question has a
  `test_functions.py`; learned about pytest import modes.
- Would do differently: agree on shared data files and loaders as a team earlier, so each
  question does not re-implement loading; add population or traffic data to move beyond raw
  counts; try the ZIP-code robustness check.
