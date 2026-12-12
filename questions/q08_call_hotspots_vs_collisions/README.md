# Q8: Call hotspots vs. collision locations

## Question

How do the busiest locations for police calls compare with the places where collisions happen most often?

Owner: Lukas. The written results are in `narrative.md`.

## Datasets

Calls for Service (`data/raw/callsforservice_csv.csv`) and the collision file matching `data/raw/Collision_Data*.csv`, January 2021 through June 2026. Calls have no coordinates, so the comparison uses a normalized street name.

If either file is missing, run this from the repository root. It writes into `data/raw/` and skips files that are already there. The URLs in the script are `TODO_URL` until they are filled in.

```bash
python questions/q08_call_hotspots_vs_collisions/download_data.py
```

## Method

Jaccard overlap of the top 5, 10, and 20 street names, then Spearman rank correlation on every street that appears in both datasets. From the repository root:

```bash
make q08
```

## Findings

See `narrative.md`. The top five streets match. Martin Luther King Jr Way has 366 collision mentions after the bare `MLK` form was folded in.

## Limitations

Street counts are not adjusted for street length or traffic. A rank gap is not evidence about land use. See `narrative.md`.
