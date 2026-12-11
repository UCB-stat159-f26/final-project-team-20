"""Shared loaders and the project random seed.

Only the data owner should edit this module. Question-specific functions
belong in ``questions/qXX_*/functions.py``.
"""

from __future__ import annotations

import pandas as pd

RANDOM_SEED = 159


def load_dataset(name: str) -> pd.DataFrame:
    """Load one shared BPD dataset by short name.

    Parameters
    ----------
    name : str
        Which dataset to load. TODO: agree on the allowed names once files
        are in ``data/raw/``. Do not invent column names or download URLs here.

    Returns
    -------
    pandas.DataFrame
        The raw table for ``name``. TODO: implement the read from ``data/raw/``.

    Raises
    ------
    NotImplementedError
        Until the group agrees on filenames and this function is implemented.
    """
    raise NotImplementedError(
        "TODO: load from data/raw once the group agrees on filenames. "
        f"Requested dataset: {name!r}."
    )
