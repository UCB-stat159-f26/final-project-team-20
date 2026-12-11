# Q7: Calls vs. crime by month

Owner: Lukas

This file is this question's section of the final report. The main narrative displays it and does not recompute the analysis.

## Motivation

Police calls and reported cases both describe public safety, but they are not the same events. A call is created when someone contacts police or an officer starts an activity. A case is a recorded incident, often with one or more statutes. This section asks whether months with more reported cases are also months when particular kinds of calls are more common. The answer matters because a shared monthly pattern could be a real shift in what happens on the street, or only a shared change in how much activity the department records.

## Assumptions

The month is the unit of comparison. Calls and cases are not matched one to one. Reported crime is the number of distinct `Case_Number` values in the month, not the number of statute rows and not an arrest count. Call categories are the `Call_Type` values with the most calls inside the window. Those labels are treated as stable enough to compare from 2021 through mid-2026. Timestamps are placed in Pacific time before the month is assigned.

## Method justification

Spearman correlation is used because the month-to-month relationship does not have to be a straight line. Ten categories are tested, so Benjamini-Hochberg adjusted p-values are the threshold for a result, at 0.05. Monthly levels can move together just because both series rise or fall over several years, including the recovery period at the start of 2021. The same correlations are therefore repeated on month-over-month changes, and on each category's share of all calls that month. A result that appears only in the levels is treated as weaker evidence of a category-specific pattern.

## Findings

TODO: State the Spearman correlations between monthly case counts and each of the top call categories, and name which categories survive Benjamini-Hochberg adjustment in the level version.

TODO: State whether those categories still survive when the test uses month-over-month changes and when it uses each category's share of all calls.

TODO: One sentence on whether the level association looks like a shared trend rather than a category-specific pattern. Do not treat a surviving correlation as a cause.
