"""Question-specific functions for q01_night_vs_day_calls.

Q1 asks whether some types of police calls happen more often at night than
during the day. These functions load the Calls for Service data, label each
call as "night" or "day", and summarize how each call type is split between
the two periods.

Shared loaders and the random seed live in ``src.common``.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

#: Time zone of Berkeley. The raw BPD timestamps are stored in UTC.
LOCAL_TZ = "America/Los_Angeles"

#: Night runs from 8pm up to (not including) 4am, as set in our proposal.
NIGHT_START_HOUR = 20
NIGHT_END_HOUR = 4

#: Format of the raw BPD timestamps, e.g. "2026/12/05 13:31:03+00".
BPD_DATETIME_FORMAT = "%Y/%m/%d %H:%M:%S+00"


def parse_bpd_datetime(values: pd.Series, tz: str = LOCAL_TZ) -> pd.Series:
    """Convert raw BPD timestamp strings from UTC to local time.

    The Transparency Hub stores times like ``"2026/12/05 13:31:03+00"``,
    where ``+00`` means UTC. Berkeley is 7 or 8 hours behind UTC, so the
    hours must be converted before any time-of-day analysis.

    Parameters
    ----------
    values : pandas.Series
        Raw timestamp strings in the BPD format. Missing or malformed
        values become ``NaT``.
    tz : str, default "America/Los_Angeles"
        Time zone to convert to.

    Returns
    -------
    pandas.Series
        Time-zone-aware datetimes in ``tz``, same index as ``values``.

    Examples
    --------
    >>> import pandas as pd
    >>> s = pd.Series(["2024/07/01 03:00:00+00"])
    >>> int(parse_bpd_datetime(s).dt.hour.iloc[0])  # 3am UTC = 8pm PDT
    20
    """
    utc = pd.to_datetime(values, format=BPD_DATETIME_FORMAT, utc=True, errors="coerce")
    return utc.dt.tz_convert(tz)

def load_calls(path: str | Path) -> pd.DataFrame:
    """Load and clean the BPD Calls for Service CSV.

    Cleaning steps: convert ``CreateDatetime`` to local time (new column
    ``datetime``), drop calls with no usable time, and shorten ``Call_Type``
    by removing the ``"CFS "`` prefix (new column ``call_type``).

    Parameters
    ----------
    path : str or pathlib.Path
        Location of the raw Calls for Service CSV.

    Returns
    -------
    pandas.DataFrame
        One row per call, with the original columns plus ``datetime``
        (local time) and ``call_type`` (str).
    """
    calls = pd.read_csv(path, low_memory=False)
    calls["datetime"] = parse_bpd_datetime(calls["CreateDatetime"])
    calls = calls.dropna(subset=["datetime"]).reset_index(drop=True)
    calls["call_type"] = (
        calls["Call_Type"].astype(str).str.replace(r"^CFS\s+", "", regex=True).str.strip()
    )
    return calls

def label_time_of_day(
    hours: pd.Series | np.ndarray | list,
    night_start: int = NIGHT_START_HOUR,
    night_end: int = NIGHT_END_HOUR,
) -> pd.Series:
    """Label each hour of the day as ``"night"`` or ``"day"``.

    Night is the window from ``night_start`` up to, but not including,
    ``night_end``, wrapping past midnight when ``night_start > night_end``
    (the default 20 to 4 means 8:00pm-3:59am).

    Parameters
    ----------
    hours : array-like of int
        Hours of the day, each from 0 to 23.
    night_start : int, default 20
        First hour counted as night.
    night_end : int, default 4
        First hour counted as day again.

    Returns
    -------
    pandas.Series
        Strings ``"night"`` or ``"day"``, one per input hour.

    Raises
    ------
    ValueError
        If any hour is outside 0-23, or ``night_start == night_end``.

    Examples
    --------
    >>> label_time_of_day([19, 20, 3, 4]).tolist()
    ['day', 'night', 'night', 'day']
    """
    hours = pd.Series(hours, dtype="int64") if not isinstance(hours, pd.Series) else hours
    if ((hours < 0) | (hours > 23)).any():
        raise ValueError("hours must be between 0 and 23")
    if night_start == night_end:
        raise ValueError("night_start and night_end must differ")
    if night_start > night_end:  # window wraps past midnight
        is_night = (hours >= night_start) | (hours < night_end)
    else:
        is_night = (hours >= night_start) & (hours < night_end)
    return pd.Series(np.where(is_night, "night", "day"), index=hours.index)