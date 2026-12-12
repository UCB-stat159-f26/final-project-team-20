# Q6: Collisions and traffic stops by area

Tyler | Berkeley, 2021–2022

## Motivation and method
Do areas with more recorded collisions also have more traffic-related stops? We assign the same 2021–2022 collision and stop events used in Q5 to the 14 polygons in the supplied BPD Hub's published Police Beats layer (Balanced_Beats_V2, Sector field). The current polygons are fixed retrospective comparison areas, not verified historical patrol assignments. A stop is counted once per record ID and local timestamp, and is traffic-related if any person's primary reason is Traffic violation. No external datasets are used.

## Coverage
1,645 of 1,681 collisions (97.9%) and 5,472 of 5,582 traffic-violation stops (98.0%) fall in exactly one polygon. We exclude 36 collisions and 110 traffic stops from geographic totals; the status breakdown is in `tables/geographic_coverage.csv`. Outside points are not forced into a nearby beat, and shared-boundary ambiguities are not double counted. Published stop coordinates are rounded, so assignments near boundaries remain uncertain.

## Findings
Across the 14 beats, collision and traffic-stop totals have a positive descriptive association: Pearson r = 0.522, Spearman rho = 0.586. Omitting one beat at a time gives Pearson r from 0.420 to 0.717. The relationship is weaker in 2021 (r = 0.286) than in 2022 (r = 0.589). Using all stops instead of traffic-violation stops also weakens the pooled correlation (r = 0.323). The direction is positive, but its strength depends on the period and stop definition; see `tables/association_sensitivity.csv`.

Beat 11 has the most collisions (157); beat 11 has the most traffic-violation stops (715). The largest absolute share gap is beat 1: 8.4% of assigned collisions versus 1.3% of assigned traffic stops. Thus areas with more collisions tend to have more traffic stops, but the geographic shares are not proportional. See `figures/beat_maps.png` and `figures/beat_comparison.png`.

## Assumptions and limitations
These are event counts in areas of unequal size, road networks, traffic volumes and land use. Common activity levels can drive both counts. Stop locations are rounded; collision coordinates can also be imprecise. The boundary snapshot may differ from historical operational boundaries. Geographic exclusions, reporting and enforcement choices can affect the relationship. There are only 14 spatially related areas, so we report descriptive correlations without independence-based p-values. Neither a correlation nor a stop-to-collision ratio establishes adequate enforcement, individual collision risk, or whether stops prevent collisions.

Sources: [provided BPD Hub](https://bpd-transparency-initiative-berkeleypd.hub.arcgis.com/search), [collisions](https://www.arcgis.com/home/item.html?id=fcb1720b81844fed9d2212ffe2f35c74), [published stop CSV](https://www.arcgis.com/home/item.html?id=35cc0ccb17ba400b93cba5db5a37b140), [Police Beats](https://www.arcgis.com/home/item.html?id=7b1491d61e424674972f98c582afc374). Snapshot provenance is in this question's `data/sources.json` and Q5's `data/sources.json`. Figures and tables are saved for reuse without recomputing the analysis.
