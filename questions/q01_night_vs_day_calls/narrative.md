# Q1: Night vs. day calls

Owner: Gerald Liu

*Do certain types of police calls happen more frequently at night than during the day?*

## Motivation

Police staffing, dispatch priorities and community services all depend on *when* different kinds of problems happen. If some call types are concentrated at night, that matters for night-shift staffing and for non-police alternatives (for example, noise or mental-health response) that may only operate during the day. We wanted to see whether Berkeley's call types have distinct daily rhythms, beyond the overall rise and fall in call volume.

## Assumptions

- **Creation time ≈ when help was needed.** `CreateDatetime` is when a call entered the dispatch system. This is close to the event for most calls, but reports made later (for example, online theft reports) are recorded at the time of reporting.
- **Labels mean the same thing across 2021-2025.** We treat each `Call_Type` as a consistent category over the five years.
- **Timestamps are UTC.** The raw data marks times with `+00`. We confirmed this: after converting to Pacific time, call volume bottoms out at 4-5am and peaks mid-day, as expected. Without the conversion every call would be shifted 7-8 hours.
- **Descriptive only.** We describe when calls occur and make no causal claims.

## Method justification

We fixed the night window (8:00pm-3:59am) in our proposal before looking at the data, so the cut-off could not be tuned to produce a result. We compared each call type's night share with the night share of **all** calls (26%), rather than with 50%. Overall volume is much lower at night, so even a "nocturnal" call type may have most of its calls during the day.

We limited the per-type table to the 43 call types with at least 1,000 calls in 2021-2025, because shares based on a handful of calls are unstable. A chi-square test checks whether call type and time of day are independent. With about 285,000 calls, any real difference will be "significant", so we report **Cramér's V** as the effect size and lean on the plots. Two robustness checks address the main threats to the result: dropping officer-initiated calls (whose timing follows patrol schedules rather than public demand), and moving the night window to 10pm-6am.

## Findings

![Police calls by hour](figures/calls_by_hour.png)

Calls peak between 10am and 4pm (about 10 per hour) and drop to about 2 per hour at 4-5am. The night window holds **26%** of all calls.

![Night share minus overall night share](figures/night_share_difference.png)

**Call type and time of day are strongly linked** (chi-square = 29,622 with 42 degrees of freedom, p < 0.001, Cramér's V = 0.32, a moderate-to-strong association).

- **Noise calls are by far the most nocturnal.** 78% of *Noise Disturbance* calls (415E) and 73% of *Loud Report* calls come in at night, about three times the baseline. *Suspicious Vehicle* (1196) calls are also night-heavy (61%).
- **Some calls lean moderately toward night.** *Suspicious Circumstances* (39%), *Traffic Stops* (39%), *Audible Alarms* (35%) and *Family Disturbances* (35%) are all above the 26% baseline.
- **Property and administrative calls are daytime calls.** *Abandoned Vehicle* (3% at night), *Transportation* (4%), *Parking Violation* (10%), *Found Property* (10%), *Identity Theft* (11%) and the theft and burglary report types (13-14%) happen mostly during the day. This is likely because people notice or report these losses during the day, not because the crimes happen then.

![Hourly heatmap of the 15 most common call types](figures/hourly_heatmap_top15.png)

The heatmap shows these rhythms directly. Noise calls build from 8pm and peak at 10pm to midnight. Theft, advice and parking calls follow office hours, and parking violations spike sharply at 4pm.

**Hypothesis check.** Our hypothesis was **partly supported**:

- Noise-type disturbances are strongly concentrated at night, as predicted.
- The general *Disturbance* category (415) sits exactly at the baseline (26%), so "disturbances" as a whole are not night-heavy. The night effect is specific to noise.
- Traffic calls split. Parking, abandoned vehicles and traffic hazards are daytime calls, but traffic stops lean toward night.

**Robustness.** The ranking of call types barely changes when officer-initiated calls are removed (Spearman rank correlation with the main result = 0.98) or when night is redefined as 10pm-6am (0.96). In both checks, noise disturbances and loud reports remain the most nocturnal types.

**Limitations.** Call times reflect when calls were made, not when incidents began, which pushes delayed reports into daytime. Officer-initiated calls (about a quarter of the total) reflect patrol staffing. Dispatcher categories are assigned at the time of the call and may not match what officers found.