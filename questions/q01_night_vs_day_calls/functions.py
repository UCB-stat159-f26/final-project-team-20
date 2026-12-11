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