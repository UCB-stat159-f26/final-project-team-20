# Q2: Weekday vs. weekend activity

Owner: Gerald Liu

*Are weekends associated with different patterns of police activity compared with weekdays?*

## Question

A common assumption is that weekends, with nightlife, parties and people off work, are when police are busiest. If that is true, it matters for scheduling. If it is not, it is worth knowing what *does* change on weekends. We compared weekends and weekdays on three things: total volume, timing within the day, and the mix of call and crime types, using both Calls for Service and reported crimes.

## Assumptions

- **Weekend = Saturday and Sunday, midnight to midnight, local time.** This calendar definition was fixed in our proposal. It splits "Friday night" across the boundary (Friday 11pm is a weekday, Saturday 1am is a weekend).
- **Days are exchangeable apart from their weekday/weekend label.** The permutation test relies on this. Holidays, seasons and long-term trends are not modelled, but over five full years they affect weekdays and weekends roughly equally.
- **Crime times are approximate.** We use `Occurred_Datetime`, which is often an estimate because many crimes are discovered later. About 30% of crime times fall exactly on the hour, with spikes at midnight and noon.
- **One case = one crime.** The raw Cases file has one row per charge. We keep one row per case number, so a case with three charges counts once (51,377 cases in 2021-2025).
- **Timestamps are UTC** and are converted to Pacific time before taking the day or hour.

## Method

We restricted both datasets to **2021-2025**, the full years both cover, so calls and crimes describe the same period. To compare volume, we counted records per calendar day (including days with zero) and compared the mean weekend day with the mean weekday. We tested the difference with a **permutation test** (10,000 label shuffles, fixed seed) rather than a t-test, because it makes no normality assumption about daily counts. Because there are about 2.5 times as many weekdays as weekend days, the hourly comparison uses the *average count per hour per day*, which puts the two groups on the same scale. For the type mix we compare each category's **share** of weekday records with its share of weekend records, which separates "different mix" from "different volume". We repeated the volume test without officer-initiated calls, because those reflect staffing rather than public demand.

## Findings

![Average calls and crimes per day of week](figures/mean_per_day_of_week.png)

**Weekends are quieter, not busier.** Friday is the busiest day for both calls (181 per day) and crimes (30.5 per day). Sunday is the quietest (144 calls, 24.4 crimes).

| Measure | Weekday mean | Weekend mean | Difference | Permutation p-value |
|---|---|---|---|---|
| All calls per day | 173.9 | 154.8 | −11.0% | < 0.001 |
| Calls from the public (no officer-initiated) | 128.9 | 121.9 | −5.4% | < 0.001 |
| Reported crimes per day | 29.1 | 25.7 | −11.5% | < 0.001 |

The weekend drop in calls shrinks from 19 to 7 calls per day once officer-initiated calls are removed. So most of the gap comes from **police-initiated activity** (such as security checks and stops), not from fewer requests by the public.

![Hourly pattern, weekday vs. weekend](figures/hourly_weekday_vs_weekend.png)

**Activity shifts later on weekends.**
- **Weekday mornings are much busier.** Weekday calls climb steeply from 6am and stay above weekend levels until about 6pm.
- **Weekend late nights are busier.** Calls are higher on weekends from 7pm onward and especially between midnight and 3am. The share of calls falling between midnight and 4am rises from **8.1%** on weekdays to **12.9%** on weekends.
- **Crimes show the same direction, more weakly.** The midnight-to-4am share of crimes rises from 13.4% to 16.0%.

The midnight and noon spikes in the crime chart come from estimated occurrence times, not real peaks.

![Change in call and crime mix on weekends](figures/type_mix_weekend_vs_weekday.png)

**The mix changes too.**
- **Noise is the biggest shift.** *Noise Disturbance* calls make up 6.3% of weekend calls versus 2.9% of weekday calls, more than double.
- **Other call types that gain weekend share:** *Audible Alarms*, *Wireless 911* and *Family Disturbance* calls.
- **Call types that shrink on weekends:** parking violations, requests for advice, security checks and theft reports, which are office-hours activities.
- **Crime types that gain weekend share:** vehicle-code violations, domestic violence and vandalism.
- **Crime types that shrink on weekends:** fraud and forgery, narcotics violations, identity theft and felony theft.

**Hypothesis check.** Our hypothesis, that calls and crimes shift later into the night on weekends and the call mix changes, was **supported**. The surprise was in total volume: weekends have about 11% *fewer* calls and reported crimes per day than weekdays, not more.

## Limitations

**Limitations.** Crime occurrence times are often estimates, so hour-level crime patterns should be read loosely. Holidays are counted by day of week (a holiday Monday counts as a weekday). The calendar-day definition splits Friday night. Daily counts are not perfectly independent, but the differences are large relative to day-to-day variation. Calls and cases are different measures: calls count requests for service, while cases count formally reported crimes.