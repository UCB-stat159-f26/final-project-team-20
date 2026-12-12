# Q7: Calls vs. crime by month

Owner: Lukas

## Question

Are some categories of police calls more common during months with higher reported crime?

Police calls and reported cases both describe public safety, but they are not the same events. A call is created when someone contacts police or an officer starts an activity. A case is a recorded incident, often with one or more statutes. This section asks whether months with more reported cases are also months when particular kinds of calls are more common. The answer matters because a shared monthly pattern could be a real shift in what happens on the street, or only a shared change in how much activity the department records.

## Datasets

Calls for Service and Berkeley PD Cases, January 2021 through June 2026. The month is the unit of comparison. Calls and cases are not matched one to one. Reported crime is the number of distinct `Case_Number` values in the month, not the number of statute rows and not an arrest count. Call categories are the `Call_Type` values with the most calls inside the window. Those labels are treated as stable enough to compare from 2021 through mid-2026. Timestamps are placed in Pacific time before the month is assigned.

## Method

Spearman correlation is used because the month-to-month relationship does not have to be a straight line. Ten categories are tested, so Benjamini-Hochberg adjusted p-values are the threshold for a result, at 0.05. Monthly levels can move together just because both series rise or fall over several years, including the recovery period at the start of 2021. The same correlations are therefore repeated on month-over-month changes, and on each category's share of all calls that month. A result that appears only in the levels is treated as weaker evidence of a category-specific pattern.

## Findings

Over 66 months, Spearman correlation between monthly case counts and call counts is 0.577 for audible alarm, 0.397 for advice, 0.378 for disturbance, 0.333 for parking violation, 0.203 for theft, 0.186 for noise disturbance, 0.166 for wireless 911, −0.274 for security check, −0.073 for welfare check, and −0.016 for traffic stop. After Benjamini-Hochberg adjustment within the level tests, four categories survive at 0.05: audible alarm, advice, disturbance, and parking violation. Security check is just outside that cutoff (adjusted p = 0.052).

Only disturbance still survives when the test uses month-over-month changes (0.485). Audible alarm (0.121), advice (0.108), and parking violation (0.030) do not. Theft, which does not survive in levels, does survive on month-over-month changes (0.321, 65 changes). On each category's share of all calls, audible alarm still survives (0.310), and disturbance does not (−0.008). Two categories that fail in levels survive as shares, both negative: security check (−0.437) and welfare check (−0.433).

## Limitations

Audible alarm, advice, and parking violation move with case counts in the levels but not from one month to the next, so those level associations look like a shared trend across the window rather than a pattern specific to the category, and a correlation that survives is not a cause.
