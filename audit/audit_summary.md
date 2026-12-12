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

## Follow-up checks

### Check 1: full-month coverage

A month is full when the series has rows in it and does not end inside that month. Calls and cases use Pacific time. Collisions use `Date`.

| Dataset | Earliest full month | Latest full month | What cuts it off |
| --- | --- | --- | --- |
| Calls (`CreateDatetime`) | January 2021 (4,348 rows, starts 2021-01-01) | November 2026 (4,560 rows) | December 2026 stops on the 5th (742 rows) |
| Cases (`Occurred_Datetime`) | January 2016 (1,184 rows, starts 2016-01-01) | June 2026 (1,046 rows) | July 2026 stops on the 24th (660 rows) |
| Collisions (`Date`) | January 2011 (91 rows) | October 2026 (65 rows) | November 2026 is one row, dated 2026-11-01 |

Calls have no gaps from January 2021 through November 2026. Cases have no gaps from January 2016 through June 2026. Collisions have two stray rows before the continuous series (2007-12-03 and 2010-03-20), then a gap until January 2011. June 2026 has 55 collisions, in line with the months around it, so June is a full collision month.

**Calls limit the start of the shared window.** Their first full month is January 2021. Cases and collisions both start earlier.

Collisions do not end before June 2026, so Q8 does not need a shorter window. The latest full collision month is October 2026, which means Q8 could be extended later. It is not extended here.

**Windows used**

- Q7: January 2021 through June 2026. The start is limited by calls. The end is limited by cases.
- Q8: January 2021 through June 2026. Same start. Collisions still cover June 2026, so the confirmed window stands.

### Check 2: street-name matching

`normalize_street` in `questions/q08_call_hotspots_vs_collisions/functions.py` is the rule below. Counts are for the full files, not the analysis window.

**Unassigned.** 3 of 362,868 calls (0.00%) and 26 of 16,639 collisions (0.16%) do not yield a street. The call failures are `0000` and `7-00 (UNI)`. Collision failures are `Unknown` / `Unk` and rows that are only a house number plus a suffix, such as `849 Avenue`.

**Intersections.** 80,536 calls (22.2%) and 15,110 collisions (90.8%) contain `&`. Neither file uses `/`. The function still treats `/` like `&`, so `University Ave / Shattuck Ave` matches `UNIVERSITY AVE & SHATTUCK AVE` and `Shattuck Avenue & University Avenue`. Each side is normalized, sorted A to Z, and joined with ` & `. A block address stays one street: `1700 UNIVERSITY AVE` becomes `UNIVERSITY AVENUE`. If one side of an intersection cannot be read, the readable side is kept. Abbreviations are expanded (`ST` to `STREET`, `AVE` to `AVENUE`, `WY` to `WAY`). `MLK JR WAY` and `MARTIN LUTHER KING JR WAY` are one street. Directional prefixes are expanded and kept (`W` to `WEST`), because `WEST STREET` and `BERKELEY WAY` are real names.

The top 20 below count each side of an intersection separately, so those rows contribute to two streets. That is the right sanity check for "which streets appear." It is not a partition of the rows.

**Top 20 call streets** (component counts): Martin Luther King Jr Way 32,382; University Avenue 29,122; Shattuck Avenue 27,756; San Pablo Avenue 18,873; Ashby Avenue 14,284; Telegraph Avenue 13,871; Allston Way 9,856; Durant Avenue 8,978; Dwight Way 8,716; Adeline Street 8,272; College Avenue 8,037; Sacramento Street 7,696; Bancroft Way 7,305; 4th Street 7,061; Gilman Street 6,439; Addison Street 6,406; Hearst Avenue 6,321; Channing Way 6,142; Milvia Street 5,731; Center Street 4,996.

**Top 20 collision streets** (component counts): Ashby Avenue 1,816; University Avenue 1,710; Shattuck Avenue 1,583; San Pablo Avenue 1,407; Martin Luther King Jr Way 1,169; Sacramento Street 901; Dwight Way 778; Gilman Street 653; Channing Way 632; Telegraph Avenue 624; Bancroft Way 612; Hearst Avenue 556; Cedar Street 546; Adeline Street 519; Allston Way 503; College Avenue 500; Milvia Street 451; Addison Street 430; 6th Street 395; Oxford Street 351.

