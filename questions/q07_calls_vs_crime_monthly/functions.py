"""Monthly comparison helpers for Q7 (calls vs. reported cases).

The analysis window is January 2021 through June 2026. These functions do not
drop rows outside that window. The notebook filters after parsing dates.

Crime is a count of distinct ``Case_Number`` values, not statute rows.
Pass ``unique_id_col="Case_Number"`` to ``monthly_counts`` for that.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

PACIFIC = "America/Los_Angeles"


def to_pacific_month(series: pd.Series) -> pd.Series:
    """Convert timestamps to America/Los_Angeles and return the calendar month.

    BPD call and case timestamps are stored in UTC. A month assigned in UTC
    would put late-evening Pacific events into the next month. Naive values
    are treated as UTC. Values that cannot be parsed become missing.

    Parameters
    ----------
    series : pandas.Series
        Timestamps as strings, datetimes, or a datetime series. Time zones
        already on the values are respected, then converted to Pacific time.

    Returns
    -------
    pandas.Series
        Monthly periods (``period[M]``) in Pacific time. Missing inputs stay
        missing. The index matches ``series``.

    Examples
    --------
    >>> import pandas as pd
    >>> to_pacific_month(pd.Series(["2021-01-01 08:00:00+00"])).iloc[0]
    Period('2021-01', 'M')
    """
    parsed = pd.to_datetime(series, utc=True, errors="coerce")
    # Drop the timezone label after converting, so to_period uses the Pacific
    # clock time instead of warning and dropping the zone itself.
    local = parsed.dt.tz_convert(PACIFIC).dt.tz_localize(None)
    return local.dt.to_period("M")


def _as_month(series: pd.Series) -> pd.Series:
    """Return monthly periods, converting raw timestamps to Pacific time."""
    if isinstance(series.dtype, pd.PeriodDtype):
        return series.astype("period[M]")
    return to_pacific_month(series)


def monthly_counts(
    df: pd.DataFrame,
    date_col: str,
    category_col: str | None = None,
    unique_id_col: str | None = None,
) -> pd.DataFrame:
    """Count rows per month, optionally by category and distinct id.

    Parameters
    ----------
    df : pandas.DataFrame
        Table that holds the date column and, when used, the category and id.
    date_col : str
        Column of timestamps or monthly periods. Timestamps are converted with
        ``to_pacific_month``. Periods are used as they are.
    category_col : str or None, optional
        When given, the result is wide: one column per category. Rows with a
        missing category are left out. When omitted, the result has one
        column, ``count``.
    unique_id_col : str or None, optional
        When given, each cell is the number of distinct ids (used for
        ``Case_Number``). When omitted, each cell is a row count. Missing ids
        are not counted.

    Returns
    -------
    pandas.DataFrame
        Index name ``month``, sorted. Months with no remaining rows are
        absent. An empty input returns an empty frame.

    Examples
    --------
    >>> import pandas as pd
    >>> frame = pd.DataFrame({
    ...     "when": ["2021-03-10 18:00:00+00", "2021-03-11 18:00:00+00"],
    ...     "case": ["c1", "c1"],
    ... })
    >>> monthly_counts(frame, "when", unique_id_col="case")["count"].iloc[0]
    1
    """
    months = _as_month(df[date_col])
    work = pd.DataFrame({"_month": months}, index=df.index)
    if category_col is not None:
        work["_category"] = df[category_col]
    if unique_id_col is not None:
        work["_id"] = df[unique_id_col]

    # A missing month cannot be placed on the time axis.
    work = work.loc[work["_month"].notna()]
    if category_col is not None:
        work = work.loc[work["_category"].notna()]

    if work.empty:
        return pd.DataFrame(index=pd.PeriodIndex([], freq="M", name="month"))

    if category_col is None and unique_id_col is None:
        counts = work.groupby("_month", dropna=True).size()
        out = counts.to_frame("count")
    elif category_col is None:
        counts = work.groupby("_month", dropna=True)["_id"].nunique()
        out = counts.to_frame("count")
    elif unique_id_col is None:
        counts = work.groupby(["_month", "_category"], dropna=True).size()
        out = counts.unstack(fill_value=0)
    else:
        counts = work.groupby(["_month", "_category"], dropna=True)["_id"].nunique()
        out = counts.unstack(fill_value=0)

    out = out.sort_index()
    out.index.name = "month"
    if category_col is not None:
        # Alphabetical columns make the wide table stable across runs.
        out = out.reindex(sorted(out.columns), axis=1)
        out.columns.name = category_col
    return out


def top_categories(df: pd.DataFrame, category_col: str, n: int) -> pd.DataFrame:
    """Return the n most common categories, with counts and shares.

    Ties are broken by category name, A to Z, so the result does not depend
    on row order. Shares use the number of non-missing category values as
    the denominator, not the whole frame.

    Parameters
    ----------
    df : pandas.DataFrame
        Table that holds ``category_col``.
    category_col : str
        Column to rank.
    n : int
        How many categories to keep. ``n <= 0`` returns no rows.

    Returns
    -------
    pandas.DataFrame
        Columns ``category_col``, ``count``, and ``share``. ``share`` is a
        fraction from 0 to 1. Empty input returns those columns and no rows.

    Examples
    --------
    >>> import pandas as pd
    >>> frame = pd.DataFrame({"kind": ["a", "a", "b"]})
    >>> top_categories(frame, "kind", 1)["count"].iloc[0]
    2
    """
    labels = df[category_col].dropna()
    columns = [category_col, "count", "share"]
    if n <= 0 or labels.empty:
        return pd.DataFrame(columns=columns)

    counts = labels.value_counts(dropna=True)
    ranked = counts.rename("count").rename_axis(category_col).reset_index()
    # mergesort is stable, but the two keys already decide every tie.
    ranked = ranked.sort_values(
        ["count", category_col], ascending=[False, True], kind="mergesort"
    )
    ranked = ranked.head(n).reset_index(drop=True)
    ranked["share"] = ranked["count"] / int(counts.sum())
    return ranked


def _benjamini_hochberg(p_values: pd.Series) -> pd.Series:
    """Benjamini-Hochberg adjusted p-values, missing inputs left missing.

    Among m non-missing p-values sorted smallest to largest, the raw
    adjustment is p_(i) * m / i. Walking from the largest p-value back to
    the smallest forces the adjusted values to be non-decreasing, and each
    one is capped at 1.
    """
    adjusted = pd.Series(np.nan, index=p_values.index, dtype="float64")
    valid = p_values.dropna()
    m = len(valid)
    if m == 0:
        return adjusted

    order = valid.sort_values(kind="mergesort").index
    ranked = valid.loc[order].to_numpy(dtype="float64")
    raw = ranked * m / np.arange(1, m + 1)
    # The reverse cumulative minimum makes the sequence non-decreasing.
    monotone = np.minimum.accumulate(raw[::-1])[::-1]
    adjusted.loc[order] = np.clip(monotone, 0.0, 1.0)
    return adjusted


def spearman_with_fdr(
    df: pd.DataFrame,
    target_col: str,
    other_cols: list[str],
) -> pd.DataFrame:
    """Spearman correlation of one column against many, with BH p-values.

    Each comparison uses rows where both columns are present. A comparison
    with fewer than three complete rows, or with no variation in either
    column, gets a missing correlation and a missing p-value. The
    Benjamini-Hochberg adjustment is applied across the non-missing
    p-values only. Row order follows ``other_cols``.

    Parameters
    ----------
    df : pandas.DataFrame
        Table of numeric columns, one row per time period in the Q7 use.
    target_col : str
        The column treated as the outcome, such as monthly case counts.
    other_cols : list of str
        Columns correlated with ``target_col``, such as call categories.

    Returns
    -------
    pandas.DataFrame
        Columns ``variable``, ``n``, ``correlation``, ``p_value``, and
        ``p_bh``. ``n`` is the number of complete pairs. ``p_bh`` is the
        Benjamini-Hochberg adjusted p-value.

    Examples
    --------
    >>> import pandas as pd
    >>> frame = pd.DataFrame({"y": [1, 2, 3, 4], "x": [1, 2, 3, 4]})
    >>> spearman_with_fdr(frame, "y", ["x"])["correlation"].iloc[0]
    1.0
    """
    rows: list[dict[str, object]] = []
    for column in other_cols:
        pair = df[[target_col, column]].dropna()
        n_pairs = int(len(pair))
        varies = (
            n_pairs >= 3
            and pair[target_col].nunique(dropna=True) >= 2
            and pair[column].nunique(dropna=True) >= 2
        )
        if not varies:
            correlation, p_value = np.nan, np.nan
        else:
            correlation, p_value = spearmanr(pair[target_col], pair[column])
        rows.append(
            {
                "variable": column,
                "n": n_pairs,
                "correlation": float(correlation) if pd.notna(correlation) else np.nan,
                "p_value": float(p_value) if pd.notna(p_value) else np.nan,
            }
        )

    result = pd.DataFrame(rows, columns=["variable", "n", "correlation", "p_value"])
    result["p_bh"] = _benjamini_hochberg(result["p_value"]).to_numpy()
    return result
