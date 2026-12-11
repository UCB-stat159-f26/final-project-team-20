"""Tests for q01_night_vs_day_calls/functions.py.

Pytest collects this file when you run ``pytest`` from the repository root.
The loader below imports this folder's ``functions.py`` under a unique module
name so the eight question folders do not shadow each other.
"""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import numpy as np
import pandas as pd
import pytest

_PATH = Path(__file__).with_name("functions.py")
_SPEC = spec_from_file_location(f"functions_{_PATH.parent.name}", _PATH)
functions = module_from_spec(_SPEC)
assert _SPEC is not None and _SPEC.loader is not None
_SPEC.loader.exec_module(functions)


# --- parse_bpd_datetime -------------------------------------------------

def test_parse_converts_utc_to_pacific_in_summer_and_winter() -> None:
    raw = pd.Series(["2024/07/01 03:00:00+00", "2024/01/15 03:00:00+00"])
    hours = functions.parse_bpd_datetime(raw).dt.hour.tolist()
    assert hours == [20, 19]  # PDT is UTC-7, PST is UTC-8


def test_parse_turns_bad_values_into_nat() -> None:
    raw = pd.Series(["not a date", None])
    assert functions.parse_bpd_datetime(raw).isna().all()

    # --- load_calls ----------------------------------------------------------

def test_load_calls_cleans_types_and_drops_missing_times(tmp_path: Path) -> None:
    csv = tmp_path / "calls.csv"
    pd.DataFrame({
        "CreateDatetime": ["2024/07/01 03:00:00+00", None],
        "Call_Type": ["CFS 415 - Disturbance", "CFS T - Traffic Stop"],
    }).to_csv(csv, index=False)
    calls = functions.load_calls(csv)
    assert len(calls) == 1
    assert calls.loc[0, "call_type"] == "415 - Disturbance"
    assert calls.loc[0, "datetime"].hour == 20