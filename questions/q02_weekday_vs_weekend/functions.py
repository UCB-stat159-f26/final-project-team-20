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
    dow = out[dt_col].dt.day_of_week
    out["day_of_week"] = pd.Categorical(dow.map(dict(enumerate(DAY_NAMES))),
                                        categories=DAY_NAMES, ordered=True)
    out["hour"] = out[dt_col].dt.hour
    out["day_type"] = np.where(dow.isin(WEEKEND_DAYS), "weekend", "weekday")
    return out

def daily_counts(
    df: pd.DataFrame,
    start: str,
    end: str,
    dt_col: str = "datetime",
) -> pd.DataFrame:
    """Count records per calendar day, including days with zero records.

    Parameters
    ----------
    df : pandas.DataFrame
        One row per record (call or case), with a datetime column.
    start, end : str
        First and last dates to include, e.g. ``"2021-01-01"`` and
        ``"2025-12-31"`` (both inclusive, local dates).
    dt_col : str, default "datetime"
        Name of the datetime column.

    Returns
    -------
    pandas.DataFrame
        One row per date from ``start`` to ``end``, with columns ``date``,
        ``count``, ``day_of_week`` and ``day_type``.
    """
    dates = df[dt_col].dt.tz_localize(None).dt.normalize() if df[dt_col].dt.tz is not None \
        else df[dt_col].dt.normalize()
    all_days = pd.date_range(start, end, freq="D")
    counts = dates.value_counts().reindex(all_days, fill_value=0)
    out = pd.DataFrame({"date": all_days, "count": counts.to_numpy()})
    return add_day_type(out, dt_col="date").drop(columns="hour")

def hourly_rate_by_day_type(
    df: pd.DataFrame,
    start: str,
    end: str,
    dt_col: str = "datetime",
) -> pd.DataFrame:
    """Average number of records per hour, separately for weekdays and weekends.

    Dividing by the number of weekdays or weekend days in the window puts the
    two on the same scale (there are about 2.5 times as many weekdays).

    Parameters
    ----------
    df : pandas.DataFrame
        One row per record, with a datetime column.
    start, end : str
        First and last local dates to include (inclusive).
    dt_col : str, default "datetime"
        Name of the datetime column.

    Returns
    -------
    pandas.DataFrame
        Index is hour 0-23, columns ``weekday`` and ``weekend``; each value
        is the average count in that hour on one such day.
    """
    local = df[dt_col].dt.tz_localize(None) if df[dt_col].dt.tz is not None else df[dt_col]
    in_window = (local >= pd.Timestamp(start)) & (local < pd.Timestamp(end) + pd.Timedelta(days=1))
    labelled = add_day_type(df.loc[in_window], dt_col=dt_col)
    counts = pd.crosstab(labelled["hour"], labelled["day_type"])
    counts = counts.reindex(index=range(24), columns=["weekday", "weekend"], fill_value=0)

    all_days = pd.date_range(start, end, freq="D")
    n_weekend = int(all_days.day_of_week.isin(WEEKEND_DAYS).sum())
    n_days = {"weekday": len(all_days) - n_weekend, "weekend": n_weekend}
    rates = counts.astype(float)
    for col in rates.columns:
        rates[col] = rates[col] / n_days[col] if n_days[col] else np.nan
    rates.columns.name = None
    return rates

def share_by_day_type(
    df: pd.DataFrame,
    type_col: str,
    min_count: int = 1000,
) -> pd.DataFrame:
    """Compare each category's share of weekday records with its share of weekend records.

    Parameters
    ----------
    df : pandas.DataFrame
        One row per record, with ``day_type`` (from :func:`add_day_type`)
        and a category column.
    type_col : str
        Column with the category (e.g. call type or crime type).
    min_count : int, default 1000
        Categories with fewer total records are left out.

    Returns
    -------
    pandas.DataFrame
        One row per category with columns ``total``, ``weekday_share`` and
        ``weekend_share`` (each the category's fraction of all weekday or
        weekend records, 0-1), and ``weekend_minus_weekday``. Sorted from
        most weekend-leaning to most weekday-leaning.
    """
    counts = pd.crosstab(df[type_col], df["day_type"])
    counts = counts.reindex(columns=["weekday", "weekend"], fill_value=0)
    shares = counts / counts.sum(axis=0)
    out = pd.DataFrame({
        "total": counts.sum(axis=1),
        "weekday_share": shares["weekday"],
        "weekend_share": shares["weekend"],
    })
    out["weekend_minus_weekday"] = out["weekend_share"] - out["weekday_share"]
    out = out[out["total"] >= min_count]
    out.index.name = type_col
    return out.sort_values("weekend_minus_weekday", ascending=False)

def permutation_test_mean_diff(
    values: pd.Series | np.ndarray,
    labels: pd.Series | np.ndarray,
    group_a: str = "weekend",
    group_b: str = "weekday",
    n_permutations: int = 10_000,
    seed: int | None = None,
) -> dict:
    """Two-sided permutation test for a difference in group means.

    The test shuffles the group labels many times and asks how often a
    shuffled difference is at least as large (in absolute value) as the
    real one. It makes no normality assumption.

    Parameters
    ----------
    values : array-like of float
        Outcome for each unit (e.g. number of calls on each day).
    labels : array-like of str
        Group label for each unit, same length as ``values``.
    group_a, group_b : str
        The two labels to compare; the difference is ``mean(a) - mean(b)``.
    n_permutations : int, default 10000
        Number of label shuffles.
    seed : int, optional
        Random seed, for reproducible p-values.

    Returns
    -------
    dict
        ``mean_a``, ``mean_b``, ``observed_diff`` and ``p_value``. The
        p-value uses the (count + 1) / (n + 1) correction so it is never 0.

    Raises
    ------
    ValueError
        If either group is empty or the inputs differ in length.
    """
    values = np.asarray(values, dtype=float)
    labels = np.asarray(labels)
    if len(values) != len(labels):
        raise ValueError("values and labels must have the same length")
    keep = np.isin(labels, [group_a, group_b])
    values, is_a = values[keep], labels[keep] == group_a
    if is_a.sum() == 0 or (~is_a).sum() == 0:
        raise ValueError("both groups need at least one value")

    observed = values[is_a].mean() - values[~is_a].mean()
    rng = np.random.default_rng(seed)
    n_a = int(is_a.sum())
    diffs = np.empty(n_permutations)
    for i in range(n_permutations):
        shuffled = rng.permutation(values)
        diffs[i] = shuffled[:n_a].mean() - shuffled[n_a:].mean()
    p_value = (np.sum(np.abs(diffs) >= abs(observed)) + 1) / (n_permutations + 1)
    return {
        "mean_a": float(values[is_a].mean()),
        "mean_b": float(values[~is_a].mean()),
        "observed_diff": float(observed),
        "p_value": float(p_value),
    }