# Q5: Collisions and stops by local hour

## Question

Owner: Tyler. Status: complete for review. Study window: 2021–2022.

## Method

Run from the repository root in the project environment:

```bash
make q05
```

`analysis.ipynb` reads the committed snapshots, checks source fields, compares all stops and traffic-violation stops with collision hours, and writes `figures/`, `tables/`, and `narrative.md`. Routine execution requires no downloads. The source has no hour-00 collisions; the notebook flags this and repeats the comparison without midnight.

## Datasets

Only datasets listed in the [provided BPD Hub catalog](https://bpd-transparency-initiative-berkeleypd.hub.arcgis.com/search) are used: collision item `fcb1720b81844fed9d2212ffe2f35c74` and stop CSV item `35cc0ccb17ba400b93cba5db5a37b140`. `data/sources.json` records URLs, filters, retrieval time, counts, and hashes. Q6 reuses these event snapshots and preparation functions.

Optional source refresh (changes the snapshot and provenance):

```bash
python questions/q05_collisions_stops_by_hour/download_data.py
```
