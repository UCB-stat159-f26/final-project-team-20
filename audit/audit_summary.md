# Audit summary for the team

Files in `data/raw/` (names left as downloaded). No police-beats file is present.

- Calls for Service: `callsforservice_csv.csv` — 362,868 rows. `CreateDatetime` runs from 2021-01-01 00:03 to 2026-12-05 05:31 Pacific.
- Cases: `Berkeley_PD_Cases_2016_to_Current.csv` — 146,882 statute rows and 107,305 distinct `Case_Number` values. `Occurred_Datetime` runs from 2016-01-01 00:00 to 2026-07-24 19:30 Pacific.
- Collisions: `Collision_Data_(2011_to_Current)_-5081589139416405175 (1).csv` — 16,639 rows. `Date` runs from 2007-12-03 to 2026-11-01. Two rows are before 2011.

## Common window

Use **January 2021 through June 2026**, full calendar months only.

Calls start on 2021-01-01 Pacific, so nothing earlier is shared. Cases stop on 2026-07-24, and July 2026 has 660 rows against 1,046 in June, so July is partial. Collision November 2026 has 1 row, and call December 2026 has 742 rows.

Inside the window: 336,730 calls, 76,849 case rows (55,886 distinct case numbers), and 4,577 collisions.

Parse call `CreateDatetime` and case `Occurred_Datetime` as UTC, then convert to `America/Los_Angeles` before taking the month. For collisions, use `Date` (and `Hour` if a time of day is needed). `DateTime` falls on a different calendar day than `Date` for 5,980 rows.

## Spatial unit for Q8

Use a **normalized street name** from call `Block_Address` and collision `Accident Location`.

Beat and district columns are absent, and there is no beats file. Calls have no coordinates, so a lat/lon grid cannot be built for calls from these files. Collision `x` and `y` are Web Mercator meters; 1 row is missing coordinates and 2 points fall outside longitude -122.33 to -122.22 and latitude 37.83 to 37.91. A southern cutoff of 37.85 would wrongly flag South Berkeley intersections such as Adeline & Harmon. ZIP code is not on the collision file. Calls are mostly hundred-block addresses; about 91% of collision locations are intersections.

## Reported crime in Q7

These are BPD cases, not arrests. Count distinct `Case_Number` per month. Do not count statute rows: 22,436 cases have more than one statute, while `Incident_Type` does not vary within a case. Use `Incident_Type` (40 values) as the offense category, not `Statute` (1,245 values). `Occurred_Datetime` is the occurrence time, not the call-created time.

## Quirks

- Call and case addresses are anonymized to the hundred block. `City` is always BERKELEY, including 2,120 calls that also have a non-Berkeley address.
- A few ZIP codes are outside 947xx.
- Ten `Call_Type` codes first appear after 2021 (137 codes in total).
- Collision coordinates are projected. One location is `Spruce Street (unk)`.
- Partial end months: calls through 2026-12-05, cases through 2026-07-24, collisions with a single 2026-11-01 row. Two collision rows predate 2011.
