"""Question-specific functions for q04_crime_vs_calls_by_neighborhood.

Shared loaders and the random seed live in ``src.common``.
This question needs at least two documented, tested functions.
``count_rows`` is a placeholder; replace it as the analysis takes shape.
"""

from __future__ import annotations

import pandas as pd


def count_rows(df: pd.DataFrame) -> int:
    """Return the number of rows in a table.

    Parameters
    ----------
    df : pandas.DataFrame
        Table to measure. Column names are not inspected.

    Returns
    -------
    int
        Row count. An empty table returns 0.

    Examples
    --------
    >>> import pandas as pd
    >>> count_rows(pd.DataFrame({"a": [1, 2]}))
    2
    """
    return int(len(df))
