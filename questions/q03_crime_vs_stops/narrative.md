# Q3: Crime vs. police stops

Owner: Kassem Lim

This file is this question's section of the final report. The main narrative displays it and does not recompute the analysis.

## Motivation

Police stops are one of the most visible things a police department does, and a common
expectation is that officers make more stops where there is more crime. This question
checks whether that holds across Berkeley: do the neighborhoods with the most reported crime
also see the most police stops, and which neighborhoods depart from the overall pattern?

## Assumptions

- **How the data were collected.** Stop records are filed by officers under California's
  Racial and Identity Profiling Act (RIPA), one row per person stopped. Crime records are BPD
  case reports, one row per statute charged in a case. We count distinct stops
  (`LEA_Record_ID`) and distinct cases (`Case_Number`), so a stop with two people or a case
  with three statutes counts once.
- **Reported crime is not all crime.** A case exists only if someone reports it or police
  record it. Neighborhoods differ in how readily residents report and in how much time
  officers spend there, so crime counts partly reflect police presence. That makes crime and
  stops not fully independent measures.
- **Stop data start in 2024.** The stop file covers 2024-01-01 to 2026-05-26, so both
  datasets are cut to that window (Berkeley local dates). Within it we assume each file is a
  complete record of what BPD logged.
- **Areas, not individual events.** Stops are not linked to crimes. Each record is placed in
  one of the City of Berkeley's 24 neighborhoods by its coordinates, and only neighborhood
  totals are compared. Stop coordinates are rounded to about 100 m, so a few stops near a
  boundary may sit in the neighboring area. 95.6% of stops and 96.4% of crime cases could be
  placed; most of the rest were stops outside city limits or cases without coordinates.
- **Coverage gaps.** UC Berkeley's campus is patrolled mainly by UCPD, whose stops and
  incidents are not in BPD data. Counts are raw totals with no adjustment for population,
  land use or traffic.

## Method justification

Counting per neighborhood answers the question at the level it is asked ("areas") and avoids
pretending that individual stops can be matched to individual crimes. A scatterplot of stops
against crimes shows the whole pattern at once; log scales are used because counts range from
under 100 to over 5,000 per neighborhood. The main summary is **Spearman's rank correlation**,
which asks only whether higher-crime areas tend to have more stops and is not dominated by one
very large neighborhood. **Pearson's correlation** is reported on raw and log counts for
comparison. With 24 neighborhoods, p-values are a rough guide, not a formal test, and nothing
here identifies cause. Two checks probe the result: splitting stops into vehicle and
pedestrian stops, and dropping the UC campus.

## Findings

- **Yes, more crime goes with more stops.** Across the 24 neighborhoods, Spearman's rho is
  0.84 and Pearson's r on log counts is 0.86
  ([`tables/correlations.csv`](tables/correlations.csv)). Pearson's r on raw counts is 0.97,
  but that mostly reflects Central Berkeley, which has 25.5% of crime cases and 35.9% of stops.

  ![Reported crime and police stops by neighborhood](figures/crime_vs_stops_scatter.png)

- **The relationship is not proportional.** The log-log trend has a slope of about 1.3, so
  busier areas tend to have more stops per crime. Citywide there were 45 stops per 100 crime
  cases, but the commercial and through-traffic areas sit above that (Berkeley Marina 148,
  Central Berkeley 64, 4th St. 63, Westbrae 55) and the residential hill neighborhoods sit far
  below it (Berkeley Hills 5, Claremont 7, Terrace View 8, Northside 10, Cragmont 11,
  Thousand Oaks 13).

  ![Stops per 100 reported crime cases](figures/stops_per_100_crimes.png)

- **Pedestrian stops track crime more closely than vehicle stops** (rho 0.89 vs. 0.79).
  Vehicle stops also follow traffic: the Marina, next to Interstate 80, has more vehicle stops
  (238) than crime cases (174).

  ![Crime vs. stops by stop type](figures/crime_vs_stops_by_type.png)

- **The campus does not drive the result** (rho 0.84 without it).

These are correlations between neighborhood totals. Both crime reports and stops grow with how
many people live in, work in and travel through an area, and both depend on where officers
are deployed, so the strong association does not show that crime levels cause stops. A
possible next step is to repeat the comparison at the ZIP-code level as a robustness check and
to add population or traffic denominators.
