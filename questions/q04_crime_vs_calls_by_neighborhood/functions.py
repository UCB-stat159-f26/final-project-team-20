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
