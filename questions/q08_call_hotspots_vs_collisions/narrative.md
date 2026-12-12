# Q8: Call hotspots vs. collision locations

Owner: Lukas

This file is this question's section of the final report. The main narrative displays it and does not recompute the analysis.

## Motivation

The busiest places for police calls may not be the places where traffic collisions cluster. Calls include disturbances, alarms, and welfare checks. Collisions are crashes. If the same streets lead both lists, call volume and crash volume are marking the same corridors. If they diverge, the two problems are concentrated in different parts of the city. Calls have no coordinates and the files have no beat or district, so the comparison uses a normalized street name.

## Assumptions

A street name is the spatial unit both files can support. Abbreviations such as `ST` and `Street` are treated as the same street. `MLK JR WAY`, a bare `MLK` (as in `Ashby Avenue & MLK`), and `MARTIN LUTHER KING JR` with no street type are all `MARTIN LUTHER KING JR WAY`. `King Street` is left as its own street. An intersection is credited to each street it names, so a crash at a crossing counts toward both streets. Shares are shares of those street mentions, not shares of raw rows. The months are January 2021 through June 2026, using Pacific time for calls and the collision `Date` for crashes. Street length is not known, so a long road and a short road are each one unit.

## Method justification

Top-N lists answer whether the busiest names match, which is the question as stated. Jaccard overlap at 5, 10, and 20 names measures that match without rewarding a street merely for being first versus second. Spearman rank correlation then uses every street that appears in both datasets, so the comparison is not limited to the head of the list. Streets that show up in only one dataset are reported separately because they cannot enter that correlation. Disagreements in rank are labeled as hypotheses about downtown, campus, and major roads. The ranks do not identify land use or traffic volume.

## Findings

The top of the two lists is the same set of corridors. Jaccard overlap is 1.000 at N = 5 (all five names shared: Ashby Avenue, Martin Luther King Jr Way, San Pablo Avenue, Shattuck Avenue, and University Avenue), 0.429 at N = 10 (6 of the union), and 0.739 at N = 20 (17 of the union). Across the 301 streets that appear in both datasets, Spearman rank correlation of mention counts is 0.862 (p = 2.72e-90). Another 402 streets appear only in calls and 265 only in collisions, so they are outside that correlation. Martin Luther King Jr Way has 29,971 call mentions and 366 collision mentions. The 366 count includes collisions written as bare `MLK` at an intersection, which previously sat in a separate key.

Among streets in the top 40 of at least one dataset, the largest rank gaps toward calls are 5th Street, 4th Street, Kittredge Street, Center Street, Berkeley Way, 8th Street, Durant Avenue, and Russell Street. The largest gaps toward collisions are Marin Avenue, Euclid Avenue, Dana Street, Rose Street, Oxford Street, Cedar Street, Acton Street, and Stuart Street. Reading the call-heavy names as downtown and the collision-heavy names as campus-edge or north-Berkeley roads is a hypothesis. The ranks do not measure traffic volume or land use.
