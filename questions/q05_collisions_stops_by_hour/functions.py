"""Prepare BPD event records and compare their local-hour distributions."""

from __future__ import annotations

import pandas as pd


def prepare_collisions(
    raw: pd.DataFrame, start: str = "2021-01-01", end: str = "2023-01-01"
) -> pd.DataFrame:
    """Return collision events in the half-open local-date interval [start, end).

    Parameters
    ----------
    raw : pandas.DataFrame
        BPD rows with ObjectId, Date, Hour, longitude, and latitude.
        Date and Hour are the source's explicit local date/hour fields.
    start, end : str
        Inclusive start and exclusive end dates in ISO format.

    Returns
    -------
    pandas.DataFrame
        Source collision events with event_id, date, hour, and coordinates.
        Invalid hours become missing; they remain available for area analysis.
    """
    if raw["ObjectId"].isna().any() or raw["ObjectId"].duplicated().any():
        raise ValueError("Collision ObjectId must be present and unique.")
    date = pd.to_datetime(raw["Date"], errors="coerce")
    hour = pd.to_numeric(raw["Hour"], errors="coerce")
    hour = hour.where(hour.between(0, 23) & hour.mod(1).eq(0)).astype("Int64")
    result = pd.DataFrame({
        "event_id": raw["ObjectId"].astype("string"), "date": date, "hour": hour,
        "longitude": pd.to_numeric(raw["longitude"], errors="coerce"),
        "latitude": pd.to_numeric(raw["latitude"], errors="coerce"),
    })
    return result.loc[date.ge(start) & date.lt(end)].reset_index(drop=True)


def prepare_stops(
    raw: pd.DataFrame, start: str = "2021-01-01", end: str = "2023-01-01"
) -> pd.DataFrame:
    """Collapse person records into Berkeley stop events within [start, end).

    Parameters
    ----------
    raw : pandas.DataFrame
        Hub October 2020 stop rows. DateTimeSortable encodes local YYYYMMDDhhmmss;
        LEA_RecordID plus that timestamp identifies an event.
    start, end : str
        Inclusive start and exclusive end local dates in ISO format.

    Returns
    -------
    pandas.DataFrame
        Event ID, local date/hour, coordinates, person_rows, and traffic_stop.
        Traffic stops have at least one person whose primary reason is exactly
        "Traffic violation" (ignoring case/whitespace). Conflicting coordinates
        are left missing rather than assigned arbitrarily to an area.
    """
    stamp = pd.to_numeric(raw["DateTimeSortable"], errors="coerce").astype("Int64")
    local = pd.to_datetime(stamp.astype("string"), format="%Y%m%d%H%M%S", errors="coerce")
    keep = (local.ge(start) & local.lt(end)
            & raw["City"].astype("string").str.strip().str.casefold().eq("berkeley"))
    work = raw.loc[keep].copy()
    ids = work["LEA_RecordID"].astype("string").str.strip()
    if ids.isna().any() or ids.eq("").any():
        raise ValueError("Stop events require a nonempty LEA_RecordID.")
    work["event_id"] = ids + "_" + stamp.loc[keep].astype("string")
    work["date"] = local.loc[keep].dt.normalize()
    work["hour"] = local.loc[keep].dt.hour
    work["traffic_stop"] = (work["PrimaryReasonForStop"].astype("string")
                            .str.strip().str.casefold().eq("traffic violation").fillna(False))
    for column in ("Longitude", "Latitude"):
        work[column] = pd.to_numeric(work[column], errors="coerce")
    groups = work.groupby("event_id", sort=True)
    result = groups.agg(
        date=("date", "first"), hour=("hour", "first"),
        longitude=("Longitude", "first"), latitude=("Latitude", "first"),
        person_rows=("event_id", "size"), traffic_stop=("traffic_stop", "any"),
    )
    conflicts = groups[["Longitude", "Latitude"]].nunique().gt(1).any(axis=1)
    result.loc[conflicts, ["longitude", "latitude"]] = float("nan")
    return result.reset_index()


def hourly_comparison(collisions: pd.DataFrame, stops: pd.DataFrame) -> pd.DataFrame:
    """Count valid event hours and normalize each dataset to its own total.

    Parameters
    ----------
    collisions, stops : pandas.DataFrame
        Prepared event tables containing hour; stops also contains traffic_stop.

    Returns
    -------
    pandas.DataFrame
        All 24 hours, counts and shares for collisions, all stops, and traffic
        stops, plus the all-stop minus collision difference in percentage points.
        Empty groups have zero counts and missing shares.
    """
    result = pd.DataFrame({"hour": range(24)})
    for name, frame in (("collisions", collisions), ("stops", stops),
                        ("traffic_stops", stops.loc[stops["traffic_stop"]])):
        hours = pd.to_numeric(frame["hour"], errors="coerce")
        valid = hours.between(0, 23) & hours.mod(1).eq(0)
        counts = hours.loc[valid].value_counts().reindex(range(24), fill_value=0)
        result[name] = counts.to_numpy(dtype=int)
        total = int(counts.sum())
        result[f"{name}_share"] = counts.to_numpy() / total if total else float("nan")
    result["stop_minus_collision_pp"] = 100 * (result["stops_share"] - result["collisions_share"])
    return result
