"""Question-specific functions for q04_crime_vs_calls_by_neighborhood.

Q4 asks whether the relationship between reported crime and calls for service
differs across Berkeley neighborhoods. The functions below load the calls and
crime files, give each call a neighborhood through its block address, and
compute call-to-crime ratios per neighborhood.

Helpers that Q3 already defines and tests (date window, neighborhood polygons,
point-in-polygon assignment, per-area counts, merging and correlation) are
imported from ``questions/q03_crime_vs_stops/functions.py`` and re-exported
here, so both questions use one implementation. Shared loaders and the random
seed live in ``src.common``.
"""

from __future__ import annotations

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

_Q3_PATH = Path(__file__).resolve().parent.parent / "q03_crime_vs_stops" / "functions.py"
_Q3_SPEC = spec_from_file_location("_q03_functions_for_q04", _Q3_PATH)
q03 = module_from_spec(_Q3_SPEC)
assert _Q3_SPEC is not None and _Q3_SPEC.loader is not None
_Q3_SPEC.loader.exec_module(q03)

# Re-exported Q3 helpers (documented and tested in the Q3 folder).
LOCAL_TZ = q03.LOCAL_TZ
filter_to_window = q03.filter_to_window
load_neighborhoods = q03.load_neighborhoods
assign_neighborhood = q03.assign_neighborhood
counts_by_area = q03.counts_by_area
merge_area_counts = q03.merge_area_counts
area_correlation = q03.area_correlation

#: Call sources treated as community-generated (someone asked BPD for help).
COMMUNITY_SOURCES = ("Telephone", "911 Call", "OnLine")

_CALLS_REQUIRED = ["Incident Number", "CreateDatetime", "Source", "Block Address"]


def normalize_block_address(addresses: pd.Series) -> pd.Series:
    """Turn BPD block addresses into keys that match across datasets.

    The crime and calls files write the same place slightly differently:
    extra spaces (``"2600   SHATTUCK AVE"``) and intersections listed in
    either order (``"UNIVERSITY AVE & 6TH ST"`` vs ``"6TH ST & UNIVERSITY
    AVE"``). The key is upper case, has single spaces, and lists the two
    streets of an intersection in alphabetical order.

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
    >>> normalize_block_address(pd.Series(["2600   shattuck ave",
    ...                                    "  UNIVERSITY AVE  &    6TH ST", None])).tolist()
    ['2600 SHATTUCK AVE', '6TH ST & UNIVERSITY AVE', nan]
    """
    def one(value: object) -> object:
        if not isinstance(value, str):
            return np.nan
        text = " ".join(value.upper().split())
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
    - crime only: ``lat`` and ``lon`` floats (see Q3's ``load_raw``).

    Parameters
    ----------
    path : str or pathlib.Path
        Location of the CSV file.
    kind : {"calls", "crime"}
        - ``"calls"``: "Berkeley PD Calls for Service (2019 - Current, CSV)".
          ``CreateDatetime`` is ISO 8601 with a UTC offset
          (e.g. ``2026-12-09 05:41:45-08:00``); missing values become NaT.
        - ``"crime"``: the BPD ``cases_latlon`` layer saved as CSV; read with
          Q3's ``load_raw(path, "crime")``.

    Returns
    -------
    pandas.DataFrame
        One row per row of the file, with the added columns.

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
    if kind == "crime":
        df = q03.load_raw(path, "crime")
        if "Block_Address" not in df.columns:
            raise KeyError(f"{Path(path).name} is missing column 'Block_Address'")
        df["block_key"] = normalize_block_address(df["Block_Address"])
        return df
    if kind != "calls":
        raise ValueError(f"kind must be 'calls' or 'crime', got {kind!r}")

    df = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
    missing = [col for col in _CALLS_REQUIRED if col not in df.columns]
    if missing:
        raise KeyError(f"{Path(path).name} is missing columns for kind='calls': {missing}")
    stamps = pd.to_datetime(df["CreateDatetime"], utc=True, format="ISO8601", errors="raise")
    df["local_datetime"] = stamps.dt.tz_convert(LOCAL_TZ).dt.tz_localize(None)
    df["block_key"] = normalize_block_address(df["Block Address"])
    df["is_community"] = df["Source"].isin(COMMUNITY_SOURCES)
    return df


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
