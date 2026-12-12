# Q5: Collisions and stops by time of day

Tyler | Berkeley, 2021–2022

## Motivation and method
Do recorded collisions and stops occur at similar times? We compare each dataset's percentage of events by local hour. The supplied BPD Hub's collision layer and published October 2020–December 2023 stop CSV are the only event sources. The window is January 1, 2021 through December 31, 2022. Stop records are grouped by record ID and local timestamp to avoid counting multiple people in one stop as multiple stops; city must be Berkeley. Traffic-related stops have at least one person's primary reason recorded as Traffic violation.

## Findings
There are 1,681 recorded collisions, 9,985 distinct Berkeley stops, and 5,582 traffic-violation stops. Collisions peak at 16:00–16:59 (135; 8.0%). All stops peak at 22:00–22:59 (674; 6.8%), as do traffic-violation stops (7.8% of that subset).

Hours 12–18 contain 50.0% of collisions and 35.3% of stops. Hours 21–03 contain 13.9% of collisions and 32.0% of stops. Thus the recorded hourly profiles differ: collisions are more concentrated in the afternoon, while stops have a larger late-evening share. See `figures/hourly_patterns.png`; `figures/hourly_by_year.png` separates the two years.

The all-stop/collision total-variation distance is 0.188; excluding midnight from both datasets and renormalizing gives 0.159. This checks that the difference is not solely due to the midnight gap.

## Assumptions and limitations
The source contains **no hour-00 collision records** in this window. This is an unexplained recording/coverage concern, not evidence that no midnight collisions occurred. The plotted zero is a source count. Every other hour and all 24 months have records. Collision Hour agrees with the explicit Time field; the two stop timestamp fields agree. Agreement does not independently validate the source clocks.

Recorded events are not all road activity. There are no traffic-volume, road-use, or officer-hour denominators. Reporting practices, pandemic-era travel and enforcement priorities can affect these patterns. We describe the available administrative records without treating them as independent random samples. Hourly alignment or mismatch does not show that stops cause, prevent, or respond to collisions.

Sources: [provided BPD Hub](https://bpd-transparency-initiative-berkeleypd.hub.arcgis.com/search), [collisions](https://www.arcgis.com/home/item.html?id=fcb1720b81844fed9d2212ffe2f35c74), [published stop CSV](https://www.arcgis.com/home/item.html?id=35cc0ccb17ba400b93cba5db5a37b140). Exact URLs, filters, snapshot hashes and retrieval time are in `data/sources.json`; numerical results are in `tables/`.
