"""Question-specific functions for q03_crime_vs_stops.

Q3 asks whether Berkeley neighborhoods with more reported crime also have more
police stops. The functions below load the raw BPD files, restrict them to the
shared date window, place records in neighborhoods, count records per
neighborhood and correlate the two counts.

Shared loaders and the random seed live in ``src.common``.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

#: Time zone used for every date comparison in this question.
LOCAL_TZ = "America/Los_Angeles"

#: Corrections applied to neighborhood names in outputs (raw files are not edited).
NAME_FIXES = {"Berekley Hills": "Berkeley Hills"}

# Columns each raw file must contain, by ``kind`` (see ``load_raw``).
_REQUIRED = {
    "stops": ["LEA_Record_ID", "StopDate", "StopTime", "Latitude", "Longitude"],
    "crime": ["Case_Number", "Occurred_Datetime", "lat", "lon"],
}


def _coordinates(values: pd.Series, limit: float) -> pd.Series:
    """Convert coordinate strings to floats; out-of-range values become NaN."""
    numbers = pd.to_numeric(values, errors="coerce")
    return numbers.where(numbers.abs() <= limit)


def load_raw(path: str | Path, kind: str) -> pd.DataFrame:
    """Read one raw BPD file and add parsed time and coordinate columns.

    Every original column is read as text, so identifiers such as case numbers
    and ZIP codes keep their exact form. Three standard columns are added:

    - ``local_datetime``: tz-naive timestamp in Berkeley local time
      (America/Los_Angeles).
    - ``lat`` and ``lon``: floats; impossible values such as the ``-361``
      placeholder in the crime layer become NaN.

    Parameters
    ----------
    path : str or pathlib.Path
        Location of the CSV file.
    kind : {"stops", "crime"}
        Which file layout to expect.

        - ``"stops"``: "Berkeley PD Stop Data (2024 - Current)". ``StopDate``
          (``MM/DD/YYYY``) and ``StopTime`` (``HH:MM``) are already local time.
          Columns that are blank in every row (the file ends with an unnamed
          empty column) are dropped.
        - ``"crime"``: the BPD ``cases_latlon`` layer saved as CSV.
          ``Occurred_Datetime`` holds milliseconds since 1970-01-01 UTC and is
          converted to local time.

    Returns
    -------
    pandas.DataFrame
        One row per row of the file, with the original columns (as strings)
        plus ``local_datetime``, ``lat`` and ``lon``. For ``"crime"`` the
        original ``lat``/``lon`` text columns are replaced by the floats.

    Raises
    ------
    ValueError
        If ``kind`` is not ``"stops"`` or ``"crime"``, or if a date or time
        cannot be parsed.
    KeyError
        If a column the layout needs is missing from the file.
    FileNotFoundError
        If ``path`` does not exist.

    Examples
    --------
    >>> stops = load_raw("data/raw/berkeley_pd_stop_data.csv", "stops")  # doctest: +SKIP
    >>> stops[["LEA_Record_ID", "local_datetime", "lat", "lon"]].head()  # doctest: +SKIP
    """
    if kind not in _REQUIRED:
        raise ValueError(f"kind must be one of {sorted(_REQUIRED)}, got {kind!r}")

    encoding = "utf-8-sig" if kind == "stops" else "utf-8"
    df = pd.read_csv(path, dtype=str, encoding=encoding, keep_default_na=False, na_values=[""])
    missing = [col for col in _REQUIRED[kind] if col not in df.columns]
    if missing:
        raise KeyError(f"{Path(path).name} is missing columns for kind={kind!r}: {missing}")

    if kind == "stops":
        blank = [col for col in df.columns if col not in _REQUIRED[kind] and df[col].isna().all()]
        df = df.drop(columns=blank)
        df["local_datetime"] = pd.to_datetime(
            df["StopDate"] + " " + df["StopTime"], format="%m/%d/%Y %H:%M", errors="raise"
        )
        df["lat"] = _coordinates(df["Latitude"], 90)
        df["lon"] = _coordinates(df["Longitude"], 180)
    else:
        millis = pd.to_numeric(df["Occurred_Datetime"], errors="raise")
        utc = pd.to_datetime(millis, unit="ms", utc=True)
        df["local_datetime"] = utc.dt.tz_convert(LOCAL_TZ).dt.tz_localize(None)
        df["lat"] = _coordinates(df["lat"], 90)
        df["lon"] = _coordinates(df["lon"], 180)
    return df


def filter_to_window(
    df: pd.DataFrame,
    date_col: str,
    start: str | pd.Timestamp,
    end: str | pd.Timestamp,
    tz: str = LOCAL_TZ,
) -> pd.DataFrame:
    """Keep rows whose local calendar date falls in ``[start, end]``.

    Both ends are inclusive calendar dates: ``end="2026-05-26"`` keeps
    everything up to 2026-05-26 23:59:59.999 local time. Time zones are
    handled explicitly:

    - a tz-aware column is converted to ``tz`` before comparing;
    - a tz-naive column is assumed to already be in local time ``tz``.

    Rows with a missing timestamp are dropped.

    Parameters
    ----------
    df : pandas.DataFrame
        Table to filter. It is not modified.
    date_col : str
        Name of a datetime64 column (tz-naive or tz-aware).
    start, end : str or pandas.Timestamp
        First and last local calendar dates to keep, e.g. ``"2024-01-01"``.
        Any time-of-day part is ignored.
    tz : str, default "America/Los_Angeles"
        Local time zone used for tz-aware columns.

    Returns
    -------
    pandas.DataFrame
        The matching rows with the original index, in the original order.

    Raises
    ------
    KeyError
        If ``date_col`` is not a column of ``df``.
    TypeError
        If ``date_col`` is not a datetime column.
    ValueError
        If ``end`` is earlier than ``start``.

    Examples
    --------
    >>> import pandas as pd
    >>> df = pd.DataFrame({"t": pd.to_datetime(["2023-12-31 23:00", "2024-01-01 08:00",
    ...                                         "2024-01-02 23:59", "2024-01-03 00:00"])})
    >>> filter_to_window(df, "t", "2024-01-01", "2024-01-02")["t"].dt.day.tolist()
    [1, 2]
    """
    if date_col not in df.columns:
        raise KeyError(f"column {date_col!r} not found")
    times = df[date_col]
    if not pd.api.types.is_datetime64_any_dtype(times):
        raise TypeError(f"column {date_col!r} must be datetime64, got {times.dtype}")

    first = pd.Timestamp(start).normalize()
    last = pd.Timestamp(end).normalize()
    if last < first:
        raise ValueError(f"end ({last.date()}) is earlier than start ({first.date()})")

    if getattr(times.dt, "tz", None) is not None:
        times = times.dt.tz_convert(tz).dt.tz_localize(None)
    keep = (times >= first) & (times < last + pd.Timedelta(days=1))
    return df.loc[keep.fillna(False)]


def load_neighborhoods(path: str | Path, name_col: str = "Name") -> gpd.GeoDataFrame:
    """Read the City of Berkeley neighborhood polygons.

    Keeps only the name and geometry, renames the name column to
    ``neighborhood``, applies the spelling fixes in ``NAME_FIXES`` (the source
    spells one area "Berekley Hills") and makes sure the coordinates are
    longitude/latitude (EPSG:4326) so they match the BPD points.

    Parameters
    ----------
    path : str or pathlib.Path
        GeoJSON (or any file geopandas can read) with one polygon per
        neighborhood.
    name_col : str, default "Name"
        Column holding the neighborhood name.

    Returns
    -------
    geopandas.GeoDataFrame
        Columns ``neighborhood`` and ``geometry``, one row per neighborhood,
        sorted by name.

    Raises
    ------
    KeyError
        If ``name_col`` is not in the file.
    ValueError
        If two polygons share a name after the fixes, or the file has no
        coordinate reference system.

    Examples
    --------
    >>> nb = load_neighborhoods("data/raw/berkeley_neighborhoods.geojson")  # doctest: +SKIP
    >>> len(nb)  # doctest: +SKIP
    24
    """
    gdf = gpd.read_file(path)
    if name_col not in gdf.columns:
        raise KeyError(f"column {name_col!r} not found in {Path(path).name}")
    if gdf.crs is None:
        raise ValueError(f"{Path(path).name} has no coordinate reference system")
    gdf = gdf[[name_col, "geometry"]].rename(columns={name_col: "neighborhood"})
    gdf["neighborhood"] = gdf["neighborhood"].replace(NAME_FIXES)
    duplicated = gdf["neighborhood"][gdf["neighborhood"].duplicated()].tolist()
    if duplicated:
        raise ValueError(f"duplicate neighborhood names: {duplicated}")
    return gdf.to_crs("EPSG:4326").sort_values("neighborhood").reset_index(drop=True)


def assign_neighborhood(
    df: pd.DataFrame,
    neighborhoods: gpd.GeoDataFrame,
    lat_col: str = "lat",
    lon_col: str = "lon",
    area_col: str = "neighborhood",
) -> pd.DataFrame:
    """Label each point with the neighborhood polygon that contains it.

    Points are matched with a point-in-polygon spatial join. A point exactly
    on a border shared by two polygons goes to the alphabetically first
    neighborhood, so every point gets at most one label. Points with missing
    coordinates, or outside every polygon, get a missing label (``NaN``); they
    are kept so callers can count them.

    Parameters
    ----------
    df : pandas.DataFrame
        Records with latitude/longitude columns in decimal degrees (WGS84).
        It is not modified.
    neighborhoods : geopandas.GeoDataFrame
        Polygons with a ``neighborhood`` name column, as returned by
        ``load_neighborhoods``.
    lat_col, lon_col : str, default "lat", "lon"
        Names of the latitude and longitude columns.
    area_col : str, default "neighborhood"
        Name of the label column to add.

    Returns
    -------
    pandas.DataFrame
        A copy of ``df`` (same index and row order) with ``area_col`` added.

    Raises
    ------
    KeyError
        If ``lat_col`` or ``lon_col`` is missing from ``df``, or
        ``neighborhoods`` has no ``neighborhood`` column.

    Examples
    --------
    >>> import pandas as pd, geopandas as gpd
    >>> from shapely.geometry import box
    >>> nb = gpd.GeoDataFrame({"neighborhood": ["A", "B"]},
    ...                       geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1)], crs="EPSG:4326")
    >>> pts = pd.DataFrame({"lat": [0.5, 0.5, 5.0], "lon": [0.5, 1.5, 5.0]})
    >>> assign_neighborhood(pts, nb)["neighborhood"].tolist()
    ['A', 'B', nan]
    """
    for col in (lat_col, lon_col):
        if col not in df.columns:
            raise KeyError(f"column {col!r} not found")
    if "neighborhood" not in neighborhoods.columns:
        raise KeyError("neighborhoods must have a 'neighborhood' column")

    out = df.copy()
    points = gpd.GeoDataFrame(
        {"_row": range(len(df))},
        geometry=gpd.points_from_xy(df[lon_col], df[lat_col]),
        crs="EPSG:4326",
    )
    points = points[~(points.geometry.is_empty | points.geometry.isna())]
    polygons = neighborhoods[["neighborhood", "geometry"]].to_crs("EPSG:4326")
    joined = gpd.sjoin(points, polygons, how="inner", predicate="intersects")
    first = joined.sort_values(["_row", "neighborhood"]).drop_duplicates("_row")
    labels = np.full(len(df), np.nan, dtype=object)
    labels[first["_row"].to_numpy()] = first["neighborhood"].to_numpy()
    out[area_col] = labels
    return out
