"""Question-specific functions for q03_crime_vs_stops.

Q3 asks whether Berkeley neighborhoods with more reported crime also have more
police stops. The functions below load the raw BPD files, restrict them to the
shared date window, place records in neighborhoods, count records per
neighborhood and correlate the two counts.

Shared loaders and the random seed live in ``src.common``.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

#: Time zone used for every date comparison in this question.
LOCAL_TZ = "America/Los_Angeles"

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
