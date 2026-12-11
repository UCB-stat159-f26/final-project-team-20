"""Tests for q02_weekday_vs_weekend/functions.py.

Pytest collects this file when you run ``pytest`` from the repository root.
The loader below imports this folder's ``functions.py`` under a unique module
name so the eight question folders do not shadow each other.
"""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

_PATH = Path(__file__).with_name("functions.py")
_SPEC = spec_from_file_location(f"functions_{_PATH.parent.name}", _PATH)
functions = module_from_spec(_SPEC)
assert _SPEC is not None and _SPEC.loader is not None
_SPEC.loader.exec_module(functions)


# --- load_cases ----------------------------------------------------------

def test_load_cases_keeps_one_row_per_case(tmp_path: Path) -> None:
    csv = tmp_path / "cases.csv"
    pd.DataFrame({
        "Case_Number": ["A", "A", "B", "C"],
        "Occurred_Datetime": ["2024/07/01 03:00:00+00"] * 3 + [None],
        "Incident_Type": ["Robbery", "Robbery", "Vandalism", "Arson"],
    }).to_csv(csv, index=False)
    cases = functions.load_cases(csv)
    assert sorted(cases["Case_Number"]) == ["A", "B"]  # duplicate and missing time dropped
    assert cases["datetime"].dt.hour.iloc[0] == 20      # converted to Pacific


# --- add_day_type --------------------------------------------------------

def test_add_day_type_labels_saturday_and_sunday_as_weekend() -> None:
    # 2024-06-07 is a Friday.
    days = pd.date_range("2024-06-07 12:00", periods=4, freq="D")
    out = functions.add_day_type(pd.DataFrame({"datetime": days}))
    assert out["day_of_week"].astype(str).tolist() == ["Fri", "Sat", "Sun", "Mon"]
    assert out["day_type"].tolist() == ["weekday", "weekend", "weekend", "weekday"]
    assert out["hour"].tolist() == [12] * 4


def test_add_day_type_does_not_modify_input() -> None:
    df = pd.DataFrame({"datetime": pd.to_datetime(["2024-06-08"])})
    functions.add_day_type(df)
    assert list(df.columns) == ["datetime"]

# --- daily_counts --------------------------------------------------------

def test_daily_counts_includes_zero_days_and_uses_local_dates() -> None:
    times = pd.Series(pd.to_datetime(["2024-06-07 23:30", "2024-06-07 08:00", "2024-06-09 01:00"]))
    times = times.dt.tz_localize("America/Los_Angeles")
    out = functions.daily_counts(pd.DataFrame({"datetime": times}), "2024-06-07", "2024-06-10")
    assert out["count"].tolist() == [2, 0, 1, 0]
    assert out["day_type"].tolist() == ["weekday", "weekend", "weekend", "weekday"]

# --- hourly_rate_by_day_type ---------------------------------------------

def test_hourly_rate_divides_by_number_of_each_day_type() -> None:
    # Window Fri 2024-06-07 to Mon 2024-06-10: 2 weekdays, 2 weekend days.
    times = pd.to_datetime([
        "2024-06-07 10:00", "2024-06-10 10:00",   # two weekday calls at 10am
        "2024-06-08 22:00",                        # one weekend call at 10pm
        "2024-06-11 10:00",                        # outside window, ignored
    ])
    out = functions.hourly_rate_by_day_type(pd.DataFrame({"datetime": times}),
                                            "2024-06-07", "2024-06-10")
    assert list(out.index) == list(range(24))
    assert out.loc[10, "weekday"] == pytest.approx(1.0)
    assert out.loc[22, "weekend"] == pytest.approx(0.5)
    assert out["weekend"].sum() == pytest.approx(0.5)

# --- share_by_day_type ---------------------------------------------------

def test_share_by_day_type_compares_within_group_shares() -> None:
    df = pd.DataFrame({
        "type": ["A", "A", "B", "B", "A", "B", "B", "B"],
        "day_type": ["weekday"] * 4 + ["weekend"] * 4,
    })
    out = functions.share_by_day_type(df, "type", min_count=1)
    assert out.loc["A", "weekday_share"] == pytest.approx(0.5)
    assert out.loc["A", "weekend_share"] == pytest.approx(0.25)
    assert list(out.index) == ["B", "A"]  # B leans weekend
    assert out["weekday_share"].sum() == pytest.approx(1.0)

# --- permutation_test_mean_diff ------------------------------------------

def test_permutation_detects_clear_difference_and_is_reproducible() -> None:
    values = [10, 11, 12, 10, 11, 1, 2, 1, 2, 1]
    labels = ["weekend"] * 5 + ["weekday"] * 5
    first = functions.permutation_test_mean_diff(values, labels, n_permutations=2000, seed=159)
    second = functions.permutation_test_mean_diff(values, labels, n_permutations=2000, seed=159)
    assert first == second
    assert first["observed_diff"] == pytest.approx(10.8 - 1.4)
    assert first["p_value"] < 0.01


def test_permutation_gives_large_p_value_when_groups_match() -> None:
    values = np.tile([1.0, 2.0, 3.0], 10)
    labels = np.repeat(["weekend", "weekday"], 15)
    result = functions.permutation_test_mean_diff(values, labels, n_permutations=2000, seed=1)
    assert result["p_value"] > 0.5


def test_permutation_rejects_missing_group() -> None:
    with pytest.raises(ValueError):
        functions.permutation_test_mean_diff([1, 2], ["weekday", "weekday"], seed=0)