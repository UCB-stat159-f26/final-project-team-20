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

# --- label_time_of_day ---------------------------------------------------

def test_label_boundaries_with_default_window() -> None:
    labels = functions.label_time_of_day([0, 3, 4, 19, 20, 23]).tolist()
    assert labels == ["night", "night", "day", "day", "night", "night"]


def test_label_window_that_does_not_wrap_midnight() -> None:
    labels = functions.label_time_of_day([1, 2, 5, 6], night_start=2, night_end=6).tolist()
    assert labels == ["day", "night", "night", "day"]


def test_label_rejects_bad_hours_and_empty_window() -> None:
    with pytest.raises(ValueError):
        functions.label_time_of_day([24])
    with pytest.raises(ValueError):
                functions.label_time_of_day([1], night_start=5, night_end=5)

# --- night_share_by_type -------------------------------------------------

def _toy_calls() -> pd.DataFrame:
    return pd.DataFrame({
        "call_type": ["A"] * 4 + ["B"] * 4 + ["C"],
        "period": ["night", "night", "night", "day",
                   "day", "day", "day", "night",
                   "night"],
    })


def test_night_share_values_and_sorting() -> None:
    table = functions.night_share_by_type(_toy_calls(), min_calls=1)
    assert list(table.index) == ["C", "A", "B"]
    assert table.loc["A", "night_share"] == pytest.approx(0.75)
    assert table.loc["B", "night_share"] == pytest.approx(0.25)
    overall = 5 / 9
    assert table.loc["A", "diff_from_overall"] == pytest.approx(0.75 - overall)


def test_night_share_drops_small_types_but_keeps_overall_baseline() -> None:
    table = functions.night_share_by_type(_toy_calls(), min_calls=2)
    assert "C" not in table.index
    assert table.loc["B", "diff_from_overall"] == pytest.approx(0.25 - 5 / 9)


def test_night_share_handles_type_with_no_day_calls() -> None:
    df = pd.DataFrame({"call_type": ["A", "A"], "period": ["night", "night"]})
    table = functions.night_share_by_type(df, min_calls=1)
    assert table.loc["A", "day"] == 0
    assert table.loc["A", "night_share"] == 1.0

# --- hourly_profile ------------------------------------------------------

def test_hourly_profile_rows_sum_to_100_and_fill_missing_hours() -> None:
    df = pd.DataFrame({"call_type": ["A", "A", "A", "B"], "hour": [1, 1, 5, 23]})
    profile = functions.hourly_profile(df, types=["B", "A"])
    assert list(profile.index) == ["B", "A"]
    assert list(profile.columns) == list(range(24))
    np.testing.assert_allclose(profile.sum(axis=1), [100, 100])
    assert profile.loc["A", 1] == pytest.approx(200 / 3)
    assert profile.loc["A", 12] == 0

# --- plot_hourly_heatmap -------------------------------------------------

def test_plot_returns_figure_with_one_row_per_type() -> None:
    df = pd.DataFrame({"call_type": ["A", "B"], "hour": [1, 22]})
    fig = functions.plot_hourly_heatmap(functions.hourly_profile(df, ["A", "B"]))
    ax = fig.axes[0]
    assert [t.get_text() for t in ax.get_yticklabels()] == ["A", "B"]