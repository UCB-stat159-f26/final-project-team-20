# Q4: Crime vs. calls by neighborhood

Owner: Kassem Lim

This file is this question's section of the final report. The main narrative displays it and does not recompute the analysis.

## Motivation

Calls for service are how most police work begins: someone phones, dials 911 or files an
online report. Some of those calls are about crimes, many are not (alarms, noise, welfare
checks). If every neighborhood called the police in the same proportion to its crime, calls
would be a simple stand-in for crime. This question asks whether that relationship holds
evenly across Berkeley, or whether some neighborhoods generate noticeably more, or fewer,
calls for each reported crime.

## Assumptions

- **How the data were collected.** Each call is one dispatch record (`Incident Number`).
  Crime records are BPD case reports, one row per statute; we count distinct cases.
  Calls and crime reports overlap: many crime reports start as a call. So the ratio is not
  "calls that were not about crime"; it is how much total call volume an area produces for
  each crime it reports.
- **Reported crime is not all crime.** Areas differ in how readily people report, which
  affects both counts and therefore the ratio.
- **Community-generated vs. officer-initiated calls.** About a quarter of call records are
  logged by officers themselves (`Source = Officer Initiated`). These include almost all
  "Traffic Stop" (13,076 of 13,088 since 2024) and "Pedestrian Stop" (1,645 of 1,655) entries,
  which describe the same police activity recorded in the stop data used in Q3, plus security
  checks and other patrol activity. They measure where police choose to be, not where
  residents ask for help. The main analysis therefore uses calls with `Source` equal to
  `Telephone`, `911 Call` or `OnLine`; all calls are shown alongside for comparison.
- **Same window as Q3.** Both datasets are cut to 2024-01-01 to 2026-05-26 (Berkeley local
  dates), the period the stop data cover, so Q3 and Q4 describe the same years.
- **Location.** Crime cases are placed in the City of Berkeley's 24 neighborhoods by their
  coordinates. Calls have only a block address, so each call takes the neighborhood of the
  crime points recorded at the same block address. This places 97.7% of community-generated
  calls and 96.4% of crime cases; the rest are counted as unassigned. Calls at blocks where no
  crime was ever recorded, and a few blocks on neighborhood boundaries, may be missing or
  misplaced.
- **Coverage gaps.** UCPD calls and incidents on the UC Berkeley campus are not in BPD data.

## Method justification

A ratio of calls to crimes within the same neighborhood cancels out the neighborhood's size,
so large and small areas can be compared without population data. Before comparing ratios we
check that calls and crime are related at all across neighborhoods (Spearman and Pearson
correlations), because a ratio is only meaningful if the two counts move together. Ratios
built on very few crimes are unstable, so neighborhoods with fewer than 100 crime cases are
flagged instead of ranked (at 100 cases, counting noise alone is about 10% of the ratio).
Each ratio has a rough 95% interval that treats counts as Poisson; real counts vary more than
that, so the intervals are a lower bound on uncertainty and only large gaps are interpreted.
Expressing each ratio relative to the citywide ratio makes the map and ranking easy to read
(1.0 = same as the city). Finally, a look at call types in the extreme neighborhoods, and an
explicit check on alarms, tests one obvious explanation for the differences.

## Findings

- **Calls track crime very closely across neighborhoods.** Spearman's rho between crime
  cases and community-generated calls is 0.98 across all 24 neighborhoods (Pearson's r on log
  counts 0.99; [`tables/correlations.csv`](tables/correlations.csv)). Neighborhoods with more
  reported crime generate almost proportionally more calls.

  ![Calls vs. crime by neighborhood](figures/calls_vs_crime_scatter.png)

- **The ratio varies only modestly.** Citywide there were 4.7 community-generated calls per
  crime case. Among the 23 neighborhoods with enough cases, the ratio runs from 3.8 on the UC
  Berkeley campus to 5.9 in Live Oak, and 18 of 23 neighborhoods are within 15% of the
  citywide value ([`tables/call_to_crime_ratios.csv`](tables/call_to_crime_ratios.csv)).
  Live Oak, the Berkeley Marina and Northbrae stand out above (18-27% higher); the campus,
  Gilman, Northwest Berkeley, Elmwood District and Berkeley Hills fall below (11-19% lower).

  ![Community-generated calls per crime](figures/community_calls_per_crime.png)

  ![Ratio relative to the city](figures/calls_per_crime_map.png)

- **No single call type explains the differences.** Audible alarms are the top community call
  type in the three highest-ratio neighborhoods, but alarm share is unrelated to the ratio
  across neighborhoods (Spearman rho = -0.15), and the neighborhoods with the most alarm calls
  (4th St., Terrace View, Claremont) are below the citywide ratio
  ([`tables/alarm_check.csv`](tables/alarm_check.csv)).

- **Officer-initiated calls create much bigger differences.** They make up 34-38% of call
  records in Central Berkeley, 4th St. and the Marina but 6-8% in Terrace View and Berkeley
  Hills. Counting all calls, the Marina reaches 9.1 calls per crime (1.44 times the city) and
  Central Berkeley 7.4, while the hill neighborhoods drop further. These are the same
  commercial and through-traffic areas that have the most stops per crime in Q3.

  ![Community vs. all calls per crime](figures/calls_per_crime_community_vs_all.png)

In short, the relationship between reported crime and calls from the public is broadly the
same across Berkeley neighborhoods, with differences of up to about a quarter of the citywide
ratio. Larger differences appear only when police-initiated activity is counted, and they
reflect where officers patrol and stop people rather than where residents call. These are
associations between neighborhood totals and do not identify causes. A possible next step is
to repeat the comparison by ZIP code as a robustness check (both datasets carry ZIP codes) and
to break the ratio down by call category.
