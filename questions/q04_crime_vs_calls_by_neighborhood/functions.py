"""Question-specific functions for q04_crime_vs_calls_by_neighborhood.

Q4 asks whether the relationship between reported crime and calls for service
differs across Berkeley neighborhoods. The functions below load the calls and
crime files, restrict them to the shared date window, place crime points in
neighborhoods, give each call a neighborhood through its block address, count
records per neighborhood and compute call-to-crime ratios.

This module is self-contained. A few generic helpers (``to_local_datetime``,
``_rename_columns``, ``filter_to_window``, ``load_neighborhoods``,
``assign_neighborhood``, ``counts_by_area``, ``merge_area_counts``,
``area_correlation``) are deliberately identical copies of
the ones in ``questions/q03_crime_vs_stops/functions.py``, so each question
folder can run on its own. Shared loaders and the random seed live in
``src.common``.
"""

from __future__ import annotations

import warnings
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy import stats

#: Time zone used for every date comparison in this question.
LOCAL_TZ = "America/Los_Angeles"

#: Corrections applied to neighborhood names in outputs (raw files are not edited).
NAME_FIXES = {"Berekley Hills": "Berkeley Hills"}

#: Call sources treated as community-generated (someone asked BPD for help).
COMMUNITY_SOURCES = ("Telephone", "911 Call", "OnLine")

# Columns each raw file must contain, by ``kind`` (see ``load_raw``).
_REQUIRED = {
    "calls": ["Incident Number", "CreateDatetime", "Source", "Block Address"],
    "crime": ["Case_Number", "Occurred_Datetime", "Block_Address"],
}

# A clock time followed by a UTC offset such as "Z", "+00", "-08:00" or "-0800".
_OFFSET_PATTERN = r"\d:\d{2}(?::\d{2}(?:\.\d+)?)?\s*(?:Z|[+-]\d{2}(?::?\d{2})?)$"


def _coordinates(values: pd.Series, limit: float) -> pd.Series:
    """Convert coordinate strings to floats; out-of-range values become NaN."""
    numbers = pd.to_numeric(values, errors="coerce")
    return numbers.where(numbers.abs() <= limit)


def _rename_columns(df: pd.DataFrame, old: str, new: str) -> pd.DataFrame:
    """Replace ``old`` with ``new`` in column names, e.g. "Case Number" -> "Case_Number".

    Different exports of the same BPD table spell column names with spaces or
    with underscores. Unnamed index columns and names whose new spelling
    already exists are left alone.
    """
    rename = {
        col: col.replace(old, new)
        for col in df.columns
        if old in col and not col.startswith("Unnamed") and col.replace(old, new) not in df.columns
    }
    return df.rename(columns=rename)


def to_local_datetime(values: pd.Series, tz: str = LOCAL_TZ) -> pd.Series:
    """Parse BPD timestamp text into tz-naive local time.

    BPD exports store the same moment in different ways. The format is
    detected from the values, and all non-blank values must share one format:

    - whole numbers: milliseconds since 1970-01-01 UTC (``cases_latlon``
      layer, e.g. ``1796719140000``);
    - text with a UTC offset: ``2026-12-09 05:41:45-08:00`` (Open Data hub
      CSV) or ``2026/12/08 08:39:00+00`` (ArcGIS feature-service CSV, which
      stores UTC);
    - text without an offset: assumed to be local time already (Open Data hub
      crime CSV, e.g. ``2026-12-08 00:39:00``).

    Dates may use ``-`` or ``/`` between year, month and day (year first).

    Parameters
    ----------
    values : pandas.Series
        Timestamp text (or numbers). Blank and missing values become NaT.
    tz : str, default "America/Los_Angeles"
        Local time zone to convert to.

    Returns
    -------
    pandas.Series
        tz-naive datetime64 values in ``tz``, with the index of ``values``.

    Raises
    ------
    ValueError
        If the values mix formats, or a value cannot be parsed.

    Examples
    --------
    >>> import pandas as pd
    >>> to_local_datetime(pd.Series(["2026/12/08 08:39:00+00"])).iloc[0]
    Timestamp('2026-12-08 00:39:00')
    >>> to_local_datetime(pd.Series(["1796719140000"])).iloc[0]
    Timestamp('2026-12-08 00:39:00')
    """
    text = pd.Series(values, dtype="string").str.strip()
    text = text.mask(text == "")
    present = text.dropna()
    if present.empty:
        return pd.Series(pd.NaT, index=text.index, dtype="datetime64[ns]")

    is_millis = present.str.fullmatch(r"-?\d+")
    has_offset = present.str.contains(_OFFSET_PATTERN, regex=True)
    if is_millis.all():
        millis = pd.to_numeric(text, errors="raise").astype("float64")
        stamps = pd.to_datetime(millis, unit="ms", utc=True)
    elif has_offset.all():
        iso = text.str.replace("/", "-", regex=False)
        iso = iso.str.replace(r"([+-]\d{2})$", r"\1:00", regex=True)  # "+00" -> "+00:00"
        stamps = pd.to_datetime(iso, utc=True, format="ISO8601", errors="raise")
    elif not (is_millis | has_offset).any():
        iso = text.str.replace("/", "-", regex=False)
        return pd.to_datetime(iso, format="ISO8601", errors="raise")
    else:
        raise ValueError(
            "timestamps mix formats (epoch milliseconds, with UTC offset, without offset); "
            f"first value: {present.iloc[0]!r}"
        )
    return stamps.dt.tz_convert(tz).dt.tz_localize(None)


def normalize_block_address(addresses: pd.Series) -> pd.Series:
    """Turn BPD block addresses into keys that match across datasets.

    The crime and calls files write the same place slightly differently:
    extra spaces (``"2600   SHATTUCK AVE"``) and intersections listed in
    either order (``"UNIVERSITY AVE & 6TH ST"`` vs ``"6TH ST & UNIVERSITY
    AVE"``), and a few calls append the city (``"1200 5TH ST, BERKELEY"``).
    The key is upper case, has single spaces, drops a trailing
    ``", BERKELEY"``, and lists the two streets of an intersection in
    alphabetical order.

    Parameters
    ----------
    addresses : pandas.Series
        Block addresses as text. Missing or blank values are allowed.

    Returns
    -------
    pandas.Series
        Normalized keys (object dtype), same index; missing or blank input
        gives NaN.

    Examples
    --------
    >>> import pandas as pd
    >>> normalize_block_address(pd.Series(["2600   shattuck ave", "1200 5TH ST, BERKELEY",
    ...                                    "  UNIVERSITY AVE  &    6TH ST", None])).tolist()
    ['2600 SHATTUCK AVE', '1200 5TH ST', '6TH ST & UNIVERSITY AVE', nan]
    """
    def one(value: object) -> object:
        if not isinstance(value, str):
            return np.nan
        text = " ".join(value.upper().split())
        if text.endswith(", BERKELEY"):
            text = text[: -len(", BERKELEY")].rstrip()
        if not text:
            return np.nan
        streets = [part.strip() for part in text.split("&")]
        if len(streets) == 2 and all(streets):
            return " & ".join(sorted(streets))
        return text

    return pd.Series([one(v) for v in addresses], index=addresses.index, dtype=object)


def load_raw(path: str | Path, kind: str) -> pd.DataFrame:
    """Read the raw calls or crime file and add parsed columns.

    Every original column is read as text. Added columns:

    - ``local_datetime``: tz-naive timestamp in Berkeley local time.
    - ``block_key``: the block address normalized by
      ``normalize_block_address``.
    - calls only: ``is_community`` (bool), True when ``Source`` is one of
      ``COMMUNITY_SOURCES``.
    - crime only: ``lat`` and ``lon`` floats; impossible values such as the
      ``-361`` placeholder become NaN.

    Parameters
    ----------
    path : str or pathlib.Path
        Location of the CSV file.
    kind : {"calls", "crime"}
        - ``"calls"``: any export of "Berkeley PD Calls for Service". Column
          names may use spaces (``Incident Number``, hub CSV
          ``berkeley_pd_calls_for_service_2019_current.csv``) or underscores
          (``Incident_Number``, the team's ``callsforservice_csv.csv``);
          underscores are changed to spaces. ``CreateDatetime`` is parsed by
          ``to_local_datetime``: ``2026-12-09 05:41:45-08:00`` (hub) and
          ``2026/12/09 13:41:45+00`` (team, UTC) give the same local time.
          Missing values become NaT.
        - ``"crime"``: any export of the BPD cases table. Column names may use
          spaces or underscores; spaces are changed to underscores.
          ``Occurred_Datetime`` is parsed by ``to_local_datetime``. Accepted
          files: the ``cases_latlon`` layer (used in the analysis), the team's
          ``Berkeley_PD_Cases_2016_to_Current.csv`` and the hub's
          ``berkeley_pd_cases_2016_current.csv``. Only ``cases_latlon`` has
          ``lat``/``lon``; for the others both are NaN and a warning says the
          rows cannot be placed on the map (nor used to build the block
          lookup).

    Returns
    -------
    pandas.DataFrame
        One row per row of the file, with the added columns.

    Warns
    -----
    UserWarning
        For ``"crime"``, if the file has no ``lat``/``lon`` columns.

    Raises
    ------
    ValueError
        If ``kind`` is not ``"calls"`` or ``"crime"``, or a timestamp cannot
        be parsed.
    KeyError
        If a column the layout needs is missing.
    FileNotFoundError
        If ``path`` does not exist.

    Examples
    --------
    >>> calls = load_raw("data/raw/berkeley_pd_calls_for_service_2019_current.csv",
    ...                  "calls")  # doctest: +SKIP
    >>> calls[["Incident Number", "local_datetime", "block_key", "is_community"]].head()  # doctest: +SKIP
    """
    if kind not in _REQUIRED:
        raise ValueError(f"kind must be 'calls' or 'crime', got {kind!r}")

    # utf-8-sig strips the byte-order mark some exports start with.
    df = pd.read_csv(path, dtype=str, encoding="utf-8-sig", keep_default_na=False, na_values=[""])
    df = _rename_columns(df, "_", " ") if kind == "calls" else _rename_columns(df, " ", "_")
    missing = [col for col in _REQUIRED[kind] if col not in df.columns]
    if missing:
        raise KeyError(f"{Path(path).name} is missing columns for kind={kind!r}: {missing}")

    if kind == "calls":
        df["local_datetime"] = to_local_datetime(df["CreateDatetime"])
        df["block_key"] = normalize_block_address(df["Block Address"])
        df["is_community"] = df["Source"].isin(COMMUNITY_SOURCES)
    else:
        df["local_datetime"] = to_local_datetime(df["Occurred_Datetime"])
        df["block_key"] = normalize_block_address(df["Block_Address"])
        if {"lat", "lon"} <= set(df.columns):
            df["lat"] = _coordinates(df["lat"], 90)
            df["lon"] = _coordinates(df["lon"], 180)
        else:
            warnings.warn(
                f"{Path(path).name} has no lat/lon columns, so its crimes cannot be placed "
                "in neighborhoods; use the cases_latlon layer for locations.",
                UserWarning,
                stacklevel=2,
            )
            df["lat"] = np.nan
            df["lon"] = np.nan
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


def counts_by_area(
    df: pd.DataFrame,
    area_col: str,
    id_col: str | None = None,
    all_areas: list[str] | None = None,
    missing_label: str | None = None,
    count_name: str = "count",
) -> pd.DataFrame:
    """Count records (or distinct record IDs) per area as a tidy table.

    Parameters
    ----------
    df : pandas.DataFrame
        One row per record (or per record part, e.g. per statute).
    area_col : str
        Column with the area label. Missing labels mean "not placed in any
        area".
    id_col : str, optional
        If given, count distinct values of this column per area instead of
        rows. Use it when one record spans several rows (crime: one row per
        statute; stops: one row per person).
    all_areas : list of str, optional
        Every valid area. Areas with no records get a count of 0. This is the
        one place a 0 is filled in: all records were checked and none fell in
        that area. Without it, only areas that appear in ``df`` are returned.
    missing_label : str, optional
        If given, records with a missing area are counted in an extra row with
        this label (placed last), so unassigned records stay visible. If not
        given, they are left out.
    count_name : str, default "count"
        Name of the count column.

    Returns
    -------
    pandas.DataFrame
        Columns ``area_col`` and ``count_name`` (int), one row per area,
        sorted by area name, with the ``missing_label`` row (if any) last.

    Raises
    ------
    KeyError
        If ``area_col`` or ``id_col`` is not a column of ``df``.
    ValueError
        If ``df`` contains an area that is not in ``all_areas``, or
        ``missing_label`` is also a real area name.

    Examples
    --------
    >>> import pandas as pd
    >>> df = pd.DataFrame({"area": ["A", "A", "B", None], "case": [1, 1, 2, 3]})
    >>> counts_by_area(df, "area", id_col="case", all_areas=["A", "B", "C"],
    ...                missing_label="(unassigned)")
               area  count
    0             A      1
    1             B      1
    2             C      0
    3  (unassigned)      1
    """
    for col in (area_col, id_col):
        if col is not None and col not in df.columns:
            raise KeyError(f"column {col!r} not found")

    placed = df[df[area_col].notna()]
    grouped = placed.groupby(area_col, sort=True)
    counts = grouped[id_col].nunique() if id_col else grouped.size()

    if all_areas is not None:
        unknown = sorted(set(counts.index) - set(all_areas))
        if unknown:
            raise ValueError(f"areas not in all_areas: {unknown}")
        counts = counts.reindex(sorted(all_areas), fill_value=0)

    if missing_label is not None:
        if missing_label in counts.index:
            raise ValueError(f"missing_label {missing_label!r} is also an area name")
        unplaced = df[df[area_col].isna()]
        n_missing = unplaced[id_col].nunique() if id_col else len(unplaced)
        counts = pd.concat([counts, pd.Series({missing_label: n_missing})])

    out = counts.astype(int).rename(count_name).rename_axis(area_col).reset_index()
    return out


def merge_area_counts(
    left: pd.DataFrame,
    right: pd.DataFrame,
    area_col: str,
    fill_value: float | None = 0,
) -> pd.DataFrame:
    """Outer-join two per-area count tables on the area column.

    An area that appears in only one table gets ``fill_value`` in the other
    table's columns. Filling with 0 is right when both tables were built with
    ``counts_by_area`` from complete record lists over the same areas: an area
    missing from a table then truly had no records. Pass ``fill_value=None``
    to keep such gaps as NaN instead.

    Parameters
    ----------
    left, right : pandas.DataFrame
        Tables with ``area_col`` plus one or more value columns. Value column
        names must not overlap.
    area_col : str
        Name of the area column in both tables.
    fill_value : float or None, default 0
        Value for areas missing from one table; ``None`` leaves NaN.

    Returns
    -------
    pandas.DataFrame
        ``area_col`` followed by the left then right value columns, one row
        per area, sorted by area. Count columns stay integers when filled.

    Raises
    ------
    KeyError
        If ``area_col`` is missing from either table.
    ValueError
        If an area appears more than once in a table, or the two tables share
        a value column name.

    Examples
    --------
    >>> import pandas as pd
    >>> crime = pd.DataFrame({"area": ["A", "B"], "crimes": [5, 2]})
    >>> stops = pd.DataFrame({"area": ["B", "C"], "stops": [7, 1]})
    >>> merge_area_counts(crime, stops, "area")
      area  crimes  stops
    0    A       5      0
    1    B       2      7
    2    C       0      1
    """
    for name, table in (("left", left), ("right", right)):
        if area_col not in table.columns:
            raise KeyError(f"{name} table has no column {area_col!r}")
        if table[area_col].duplicated().any():
            raise ValueError(f"{name} table has repeated areas")
    shared = (set(left.columns) & set(right.columns)) - {area_col}
    if shared:
        raise ValueError(f"tables share value columns: {sorted(shared)}")

    merged = left.merge(right, on=area_col, how="outer", sort=True)
    if fill_value is not None:
        value_cols = [col for col in merged.columns if col != area_col]
        for col in value_cols:
            source = left if col in left.columns else right
            filled = merged[col].fillna(fill_value)
            if pd.api.types.is_integer_dtype(source[col]) and float(fill_value).is_integer():
                filled = filled.astype(source[col].dtype)
            merged[col] = filled
    return merged.reset_index(drop=True)


def build_block_lookup(
    points: pd.DataFrame,
    block_col: str = "block_key",
    area_col: str = "neighborhood",
) -> pd.DataFrame:
    """Find the neighborhood each block address belongs to, from located points.

    The calls file has block addresses but no coordinates, while the crime
    layer has both. For every block address this counts how many located
    points fall in each neighborhood and keeps the most common one. Ties go to
    the alphabetically first neighborhood. Rows with a missing block or
    neighborhood are ignored.

    Parameters
    ----------
    points : pandas.DataFrame
        One row per located point (e.g. crime rows after
        ``assign_neighborhood``).
    block_col : str, default "block_key"
        Normalized block address column.
    area_col : str, default "neighborhood"
        Neighborhood label column.

    Returns
    -------
    pandas.DataFrame
        One row per block with columns ``block_col``, ``area_col``,
        ``n_points`` (points at that block) and ``share`` (fraction of those
        points in the chosen neighborhood; below 1 for blocks that straddle a
        boundary). Sorted by block.

    Raises
    ------
    KeyError
        If ``block_col`` or ``area_col`` is missing.

    Examples
    --------
    >>> import pandas as pd
    >>> pts = pd.DataFrame({"block_key": ["1 MAIN ST", "1 MAIN ST", "1 MAIN ST", "2 OAK ST"],
    ...                     "neighborhood": ["B", "A", "B", None]})
    >>> build_block_lookup(pts)
       block_key neighborhood  n_points     share
    0  1 MAIN ST            B         3  0.666667
    """
    for col in (block_col, area_col):
        if col not in points.columns:
            raise KeyError(f"column {col!r} not found")
    usable = points.dropna(subset=[block_col, area_col])
    tally = usable.groupby([block_col, area_col]).size().rename("n").reset_index()
    tally["n_points"] = tally.groupby(block_col)["n"].transform("sum")
    best = (
        tally.sort_values([block_col, "n", area_col], ascending=[True, False, True])
        .drop_duplicates(block_col)
        .assign(share=lambda t: t["n"] / t["n_points"])
    )
    return best[[block_col, area_col, "n_points", "share"]].reset_index(drop=True)


def assign_by_block(
    df: pd.DataFrame,
    lookup: pd.DataFrame,
    block_col: str = "block_key",
    area_col: str = "neighborhood",
) -> pd.DataFrame:
    """Give each record the neighborhood of its block address.

    Parameters
    ----------
    df : pandas.DataFrame
        Records with a normalized block address column (e.g. calls). It is
        not modified.
    lookup : pandas.DataFrame
        Output of ``build_block_lookup``: one row per block with
        ``block_col`` and ``area_col``.
    block_col : str, default "block_key"
        Block column present in both tables.
    area_col : str, default "neighborhood"
        Neighborhood column to copy from ``lookup``.

    Returns
    -------
    pandas.DataFrame
        A copy of ``df`` (same index and order) with ``area_col`` added; NaN
        where the block is missing or not in ``lookup``.

    Raises
    ------
    KeyError
        If a needed column is missing, or ``df`` already has ``area_col``.
    ValueError
        If ``lookup`` lists a block more than once.

    Examples
    --------
    >>> import pandas as pd
    >>> lookup = pd.DataFrame({"block_key": ["1 MAIN ST"], "neighborhood": ["B"]})
    >>> calls = pd.DataFrame({"block_key": ["1 MAIN ST", "9 ELM ST", None]})
    >>> assign_by_block(calls, lookup)["neighborhood"].tolist()
    ['B', nan, nan]
    """
    if block_col not in df.columns:
        raise KeyError(f"column {block_col!r} not found in df")
    if area_col in df.columns:
        raise KeyError(f"df already has a {area_col!r} column")
    for col in (block_col, area_col):
        if col not in lookup.columns:
            raise KeyError(f"column {col!r} not found in lookup")
    if lookup[block_col].duplicated().any():
        raise ValueError("lookup lists a block more than once")

    mapping = pd.Series(lookup[area_col].to_numpy(dtype=object), index=lookup[block_col])
    out = df.copy()
    out[area_col] = out[block_col].map(mapping).astype(object)
    return out


def call_to_crime_ratio(
    df: pd.DataFrame,
    calls_col: str,
    crime_col: str,
    min_crimes: int = 30,
    level: float = 0.95,
) -> pd.DataFrame:
    """Calls per reported crime for each area, guarding against tiny denominators.

    For each row (area) this adds:

    - ``low_crime``: True when the area has fewer than ``min_crimes`` crimes.
    - ``calls_per_crime``: calls divided by crimes; NaN for low-crime areas
      (including zero crimes), so a handful of crimes cannot produce a huge,
      meaningless ratio.
    - ``ratio_low`` / ``ratio_high``: an approximate confidence interval for
      the ratio, from a normal approximation on the log scale that treats
      both counts as independent Poisson counts
      (standard error ``sqrt(1/calls + 1/crimes)``). Real counts vary more
      than Poisson, so read these as the *least* uncertainty to expect. NaN
      for low-crime areas and areas with zero calls.
    - ``relative_to_city``: ``calls_per_crime`` divided by the pooled ratio of
      all non-low-crime areas (total calls / total crimes). 1.0 means "same
      as the city overall"; 2.0 means twice as many calls per crime.

    Parameters
    ----------
    df : pandas.DataFrame
        One row per area with count columns. It is not modified.
    calls_col, crime_col : str
        Names of the call count and crime count columns.
    min_crimes : int, default 30
        Smallest crime count for which a ratio is reported. Must be at least 1.
    level : float, default 0.95
        Confidence level for the interval, between 0 and 1.

    Returns
    -------
    pandas.DataFrame
        A copy of ``df`` with the five columns above added, same order.

    Raises
    ------
    KeyError
        If a count column is missing.
    ValueError
        If ``min_crimes`` < 1, ``level`` is not between 0 and 1, or a count is
        missing or negative.

    Examples
    --------
    >>> import pandas as pd
    >>> df = pd.DataFrame({"area": ["A", "B", "C"], "calls": [400, 100, 50], "crimes": [100, 100, 3]})
    >>> out = call_to_crime_ratio(df, "calls", "crimes", min_crimes=10)
    >>> out[["area", "low_crime", "calls_per_crime", "relative_to_city"]]
      area  low_crime  calls_per_crime  relative_to_city
    0    A      False              4.0               1.6
    1    B      False              1.0               0.4
    2    C       True              NaN               NaN
    """
    for col in (calls_col, crime_col):
        if col not in df.columns:
            raise KeyError(f"column {col!r} not found")
    if min_crimes < 1:
        raise ValueError("min_crimes must be at least 1")
    if not 0 < level < 1:
        raise ValueError("level must be between 0 and 1")
    calls = pd.to_numeric(df[calls_col], errors="coerce").astype(float)
    crimes = pd.to_numeric(df[crime_col], errors="coerce").astype(float)
    if calls.isna().any() or crimes.isna().any():
        raise ValueError("count columns must not have missing values")
    if (calls < 0).any() or (crimes < 0).any():
        raise ValueError("counts must not be negative")

    out = df.copy()
    low = crimes < min_crimes
    ratio = (calls / crimes).where(~low)
    z = stats.norm.ppf(0.5 + level / 2)
    with np.errstate(divide="ignore"):
        se = np.sqrt(1 / calls + 1 / crimes).where(~low & (calls > 0))
    pooled = calls[~low].sum() / crimes[~low].sum() if (~low).any() else np.nan

    out["low_crime"] = low.to_numpy()
    out["calls_per_crime"] = ratio
    out["ratio_low"] = ratio * np.exp(-z * se)
    out["ratio_high"] = ratio * np.exp(z * se)
    out["relative_to_city"] = ratio / pooled
    return out


def area_correlation(df: pd.DataFrame, x: str, y: str, log: bool = False) -> dict[str, float]:
    """Pearson and Spearman correlation between two per-area columns.

    Rows where either value is missing are dropped first, and the number of
    areas actually used is reported as ``n``. Pearson measures a straight-line
    relationship and is pulled around by a few very large areas; Spearman uses
    ranks, so it only asks whether areas with more of ``x`` tend to have more
    of ``y``. Neither says anything about cause.

    Parameters
    ----------
    df : pandas.DataFrame
        One row per area.
    x, y : str
        Names of two numeric columns (e.g. crime and stop counts).
    log : bool, default False
        If True, compute Pearson on ``log10(1 + value)`` instead of the raw
        values, which reduces the pull of the largest areas. Spearman is the
        same either way because the log does not change ranks.

    Returns
    -------
    dict
        ``n`` (int), ``pearson_r``, ``pearson_p``, ``spearman_rho`` and
        ``spearman_p`` (floats; two-sided p-values). Coefficients are NaN when
        a column is constant.

    Raises
    ------
    KeyError
        If ``x`` or ``y`` is not a column of ``df``.
    ValueError
        If fewer than 3 complete rows remain, or ``log=True`` and a value is
        below 0.

    Examples
    --------
    >>> import pandas as pd
    >>> df = pd.DataFrame({"crimes": [1, 2, 3, 4], "stops": [10, 20, 30, 80]})
    >>> res = area_correlation(df, "crimes", "stops")
    >>> res["n"], round(res["spearman_rho"], 3)
    (4, 1.0)
    """
    for col in (x, y):
        if col not in df.columns:
            raise KeyError(f"column {col!r} not found")
    data = df[[x, y]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(data) < 3:
        raise ValueError(f"need at least 3 complete rows, got {len(data)}")
    xs, ys = data[x].to_numpy(dtype=float), data[y].to_numpy(dtype=float)
    if log:
        if (xs < 0).any() or (ys < 0).any():
            raise ValueError("log=True needs values of at least 0")
        xs, ys = np.log10(1 + xs), np.log10(1 + ys)

    with warnings.catch_warnings():
        # A constant column gives NaN coefficients; that is reported, not raised.
        warnings.simplefilter("ignore", stats.ConstantInputWarning)
        pearson = stats.pearsonr(xs, ys)
        spearman = stats.spearmanr(xs, ys)
    return {
        "n": int(len(data)),
        "pearson_r": float(pearson.statistic),
        "pearson_p": float(pearson.pvalue),
        "spearman_rho": float(spearman.statistic),
        "spearman_p": float(spearman.pvalue),
    }
