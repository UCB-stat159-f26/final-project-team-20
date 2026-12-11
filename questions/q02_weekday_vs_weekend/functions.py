"""Question-specific functions for q02_weekday_vs_weekend.

Q2 asks whether weekends have different patterns of police activity than
weekdays, using Calls for Service and reported crime cases. These functions
load the Cases data, label each record as weekday or weekend, build daily and
hourly counts, and run a permutation test on daily counts.

Calls are loaded with ``load_calls`` from the Q1 folder
(``questions/q01_night_vs_day_calls/functions.py``) so both questions clean
the calls data the same way. ``parse_bpd_datetime`` is reused from there too.

Shared loaders and the random seed live in ``src.common``.
"""

from __future__ import annotations

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
import pandas as pd

# Reuse the Q1 time-zone parser so both questions convert UTC the same way.
_Q1_PATH = Path(__file__).resolve().parents[1] / "q01_night_vs_day_calls" / "functions.py"
_Q1_SPEC = spec_from_file_location("functions_q01_for_q02", _Q1_PATH)
q1 = module_from_spec(_Q1_SPEC)
assert _Q1_SPEC is not None and _Q1_SPEC.loader is not None
_Q1_SPEC.loader.exec_module(q1)

parse_bpd_datetime = q1.parse_bpd_datetime
load_calls = q1.load_calls

#: Saturday and Sunday (pandas numbers Monday as 0).
WEEKEND_DAYS = (5, 6)
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def load_cases(path: str | Path) -> pd.DataFrame:
    """Load and clean the BPD "Cases 2016 to Current" (reported crime) CSV.

    The raw file has one row per statute, so a case with several charges
    appears several times. This keeps one row per ``Case_Number`` so each
    reported crime is counted once. ``Occurred_Datetime`` is converted from
    UTC to local time (new column ``datetime``) and cases with no usable
    time are dropped.

    Parameters
    ----------
    path : str or pathlib.Path
        Location of the raw Cases CSV.

    Returns
    -------
    pandas.DataFrame
        One row per case, with the original columns plus ``datetime``.
    """
    cases = pd.read_csv(path, low_memory=False)
    cases["datetime"] = parse_bpd_datetime(cases["Occurred_Datetime"])
    cases = cases.dropna(subset=["datetime"])
    cases = cases.drop_duplicates(subset="Case_Number", keep="first")
    return cases.reset_index(drop=True)

def add_day_type(df: pd.DataFrame, dt_col: str = "datetime") -> pd.DataFrame:
    """Add day-of-week, hour, and weekday/weekend columns.

    Weekend means Saturday or Sunday in local time, midnight to midnight.

    Parameters
    ----------
    df : pandas.DataFrame
        Table with a datetime column.
    dt_col : str, default "datetime"
        Name of the datetime column.

    Returns
    -------
    pandas.DataFrame
        A copy of ``df`` with new columns ``day_of_week`` (``"Mon"``...
        ``"Sun"``, ordered categorical), ``hour`` (0-23), and
        ``day_type`` (``"weekday"`` or ``"weekend"``).

    Examples
    --------
    >>> import pandas as pd
    >>> df = pd.DataFrame({"datetime": pd.to_datetime(["2024-06-07 23:00", "2024-06-08 01:00"])})
    >>> add_day_type(df)["day_type"].tolist()  # Friday night, then Saturday
    ['weekday', 'weekend']
    """
    out = df.copy()
    dow = out[dt_col].dt.dayofweek
    out["day_of_week"] = pd.Categorical(dow.map(dict(enumerate(DAY_NAMES))),
                                        categories=DAY_NAMES, ordered=True)
    out["hour"] = out[dt_col].dt.hour
    out["day_type"] = np.where(dow.isin(WEEKEND_DAYS), "weekend", "weekday")
    return out