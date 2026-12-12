# Q6: Collisions and traffic stops by area

## Question

Owner: Tyler. Status: complete for review. Study window: 2021–2022.

## Method

Run from the repository root in the project environment:

```bash
make q06
```

`analysis.ipynb` reuses Q5's committed event snapshots and assigns collisions and traffic-violation stops to the same published police-beat polygons. It saves coverage audits, maps, count/share comparisons, correlations, sensitivity checks, and `narrative.md`. Routine execution is offline and does not require running Q5 first.

## Datasets

The boundary layer is Police Beats (`7b1491d61e424674972f98c582afc374`, Balanced_Beats_V2) from the [provided BPD Hub catalog](https://bpd-transparency-initiative-berkeleypd.hub.arcgis.com/search). Its `Sector` field labels the 14 polygons. These are fixed retrospective comparison areas, not verified historical patrol boundaries. Rounded stop coordinates and excluded locations limit precision. This analysis describes event totals, not collision risk or enforcement effectiveness.

`data/sources.json` records the boundary provenance; Q5's manifest records the event sources. Optional boundary refresh:

```bash
python questions/q06_collisions_stops_by_area/download_data.py
```
