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
The biggest thing I learned in Stat 159, and especially on this project, is that using AI well means understanding what it gives you, not just pasting it in. A lot of the code here was drafted with Claude, but I added it one function at a time, read each piece, and ran the tests after every step. Those tests caught my own mistakes, like a cut-off paste and a function I forgot to save, and that one-step-flows-into-the-next workflow felt like a river carrying the project downstream until it was done. My git skills grew a lot over the semester: I write much more descriptive commit messages now, and I even split a commit with `git reset --soft` when I mixed two changes together. I'll be honest that I started on my Windows PC, ran into missing tools, and got lazy and switched to my Mac, which taught me to pick one reproducible setup and stick with it. In the end AI was most useful as a way to learn how to do the work myself, because what matters is the skills, not just the result.