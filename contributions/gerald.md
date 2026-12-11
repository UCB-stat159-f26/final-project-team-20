# Gerald Liu

## What I did

- Owned Q1 (night vs. day call types) and Q2 (weekday vs. weekend activity).
- Downloaded the Calls for Service and crime datasets from the Transparency Hub. The crime data is listed there as "Berkeley PD Cases 2016 to Current".
- Built the Q1 and Q2 functions with docstrings and tests: 12 functions across `questions/q01_night_vs_day_calls/functions.py` and `questions/q02_weekday_vs_weekend/functions.py`. The code was drafted with Claude (see `ai-documentation.txt`); I added it one function at a time, ran the tests after each, and read each piece before committing.
- Built the two analysis notebooks and the `narrative.md` report sections for Q1 and Q2.
- Made sure the BPD timestamps, which are stored in UTC, were converted to Pacific time before any time-of-day analysis.
- Fixed a pandas deprecation warning (`dt.dayofweek` → `dt.day_of_week`) and added a Troubleshooting section to the Q2 README.
- Opened issues for Q1 (#3), Q2 (#4) and a team-wide pytest bug on main.
- Started the shared `ai-documentation.txt`.

## Personal reflections

TODO (Gerald: write 3-5 sentences in your own words. For example: what you learned about the data or about git workflows, what was confusing or frustrating, and what you would do differently.)