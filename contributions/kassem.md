# Kassem Lim

## What I did

I owned Q3 (crime vs. police stops) and Q4 (crime vs. calls for service by neighborhood).
I made the main analysis decisions for both questions: using the City of Berkeley's 24
neighborhoods as the common unit, the 2024-01-01 to 2026-05-26 window (stop data starts in
2024), community-generated calls as Q4's main measure with all calls for comparison, the
crime layer with coordinates for locations, and counting distinct cases and stops instead
of rows. I kept my work inside my own folders, reviewed the results before each push, and
had my code checked against Lukas's data audit and Gerald's time handling before merging.
Claude Code wrote the functions, tests, notebooks, figures and first drafts of my narratives
(see ai-documentation.txt).

## Personal reflections

The most frustrating part of Q3 and Q4 was matching the datasets by area, because they
don't share a location field: crime and calls only have block addresses and ZIP codes,
stops only have coordinates, so every record had to be placed in a neighborhood and calls
had to go through their block address. I learned that counting rows can mislead, since the
crime file has one row per statute and the stop file one row per person, so I counted
distinct cases and stops instead. Time zones were also tricky: the same moment was stored as
UTC milliseconds, UTC text or local time depending on the file, and I had to check that my
conversion matched my teammates'. Working with git on a team was a big part of the project
too: our PR hit a merge conflict that Lukas resolved first, so I dropped my duplicate merge,
and removing the AI co-author lines meant rewriting my branch's commit history and
force-pushing once. If I did this again, I'd agree with the team earlier on which data
files to share, since we ended up with different file names and column spellings for the
same data. I'd also add population data so the counts mean more than raw totals, and try
the ZIP-code version as a robustness check.
