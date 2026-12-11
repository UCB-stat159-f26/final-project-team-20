"""Tests for this question's functions.

Pytest collects this file when you run ``pytest`` from the repository root.
The loader below imports this folder's ``functions.py`` under a unique module
name so the eight question folders do not shadow each other.

The helpers re-exported from Q3 (window, neighborhoods, counts, merging,
correlation) are tested in ``questions/q03_crime_vs_stops/test_functions.py``.
"""

import math
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pandas as pd
import pytest

_PATH = Path(__file__).with_name("functions.py")
_SPEC = spec_from_file_location(f"functions_{_PATH.parent.name}", _PATH)
functions = module_from_spec(_SPEC)
assert _SPEC is not None and _SPEC.loader is not None
_SPEC.loader.exec_module(functions)


def test_reexported_q03_helpers_are_available() -> None:
    for name in ["filter_to_window", "load_neighborhoods", "assign_neighborhood",
                 "counts_by_area", "merge_area_counts", "area_correlation"]:
        assert callable(getattr(functions, name))


# -------------------------------------------------------- normalize_block_address

def test_normalize_block_address_spaces_case_and_intersection_order() -> None:
    raw = pd.Series([
        "2600   SHATTUCK AVE",
        "2600 shattuck ave",
        "  UNIVERSITY AVE  &    6TH ST",
        "6TH ST & UNIVERSITY AVE",
    ])
    out = functions.normalize_block_address(raw).tolist()
    assert out == [
        "2600 SHATTUCK AVE",
        "2600 SHATTUCK AVE",
        "6TH ST & UNIVERSITY AVE",
        "6TH ST & UNIVERSITY AVE",
    ]


def test_normalize_block_address_missing_and_blank() -> None:
    out = functions.normalize_block_address(pd.Series([None, "", "   ", float("nan")], index=[3, 4, 5, 6]))
    assert out.isna().all()
    assert out.index.tolist() == [3, 4, 5, 6]


def test_normalize_block_address_empty_series() -> None:
    assert functions.normalize_block_address(pd.Series([], dtype=object)).empty


# ---------------------------------------------------------------------- load_raw

CALLS_CSV = (
    ",Incident Number,CreateDatetime,Call Type,Source,Block Address,City,ZIP Code\n"
    "1,2024-00000001,2024-01-01 00:30:00-08:00,CFS 415 - Disturbance,911 Call,2600   SHATTUCK AVE,BERKELEY,94704\n"
    "2,2024-00000002,2024-07-01 06:00:00-07:00,CFS T - Traffic Stop,Officer Initiated,"
    "UNIVERSITY AVE  &  6TH ST,BERKELEY,94710\n"
    "3,2024-00000003,,CFS 484 - Theft,OnLine,1900 SHATTUCK AVE,BERKELEY,94704\n"
)

CRIME_CSV = (
    "Case_Number,Occurred_Datetime,Block_Address,lat,lon\n"
    "2024-00000001,1704096000000,6TH ST  &  UNIVERSITY AVE,37.87,-122.29\n"
)


def _write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_load_raw_calls_parses_offsets_to_local_time(tmp_path) -> None:
    df = functions.load_raw(_write(tmp_path, "calls.csv", CALLS_CSV), "calls")
    assert df["local_datetime"].iloc[0] == pd.Timestamp("2024-01-01 00:30")
    assert df["local_datetime"].iloc[1] == pd.Timestamp("2024-07-01 06:00")
    assert pd.isna(df["local_datetime"].iloc[2])
    assert df["local_datetime"].dt.tz is None


def test_load_raw_calls_flags_community_sources_and_keys(tmp_path) -> None:
    df = functions.load_raw(_write(tmp_path, "calls.csv", CALLS_CSV), "calls")
    assert df["is_community"].tolist() == [True, False, True]
    assert df["block_key"].tolist() == ["2600 SHATTUCK AVE", "6TH ST & UNIVERSITY AVE", "1900 SHATTUCK AVE"]
    assert df["Incident Number"].tolist()[0] == "2024-00000001"


def test_load_raw_crime_adds_block_key(tmp_path) -> None:
    df = functions.load_raw(_write(tmp_path, "crime.csv", CRIME_CSV), "crime")
    assert df["block_key"].tolist() == ["6TH ST & UNIVERSITY AVE"]
    assert df["local_datetime"].iloc[0] == pd.Timestamp("2024-01-01 00:00")


def test_load_raw_errors(tmp_path) -> None:
    with pytest.raises(ValueError, match="kind"):
        functions.load_raw(_write(tmp_path, "c.csv", CALLS_CSV), "stops")
    with pytest.raises(KeyError, match="Source"):
        functions.load_raw(_write(tmp_path, "c2.csv", "Incident Number,CreateDatetime,Block Address\n"), "calls")
    with pytest.raises(KeyError, match="Block_Address"):
        functions.load_raw(_write(tmp_path, "k.csv", "Case_Number,Occurred_Datetime,lat,lon\n"), "crime")
    bad = CALLS_CSV.replace("2024-01-01 00:30:00-08:00", "not a date")
    with pytest.raises(ValueError):
        functions.load_raw(_write(tmp_path, "c3.csv", bad), "calls")


# ------------------------------------------------- build_block_lookup / assign_by_block

def test_build_block_lookup_majority_share_and_ties() -> None:
    pts = pd.DataFrame({
        "block_key": ["1 MAIN ST"] * 3 + ["2 OAK ST"] * 2 + ["3 ELM ST", None],
        "neighborhood": ["B", "A", "B", "Z", "C", None, "A"],
    })
    out = functions.build_block_lookup(pts)
    assert out["block_key"].tolist() == ["1 MAIN ST", "2 OAK ST"]  # 3 ELM ST has no located point
    assert out["neighborhood"].tolist() == ["B", "C"]  # tie at 2 OAK ST -> alphabetical
    assert out["n_points"].tolist() == [3, 2]
    assert out["share"].tolist() == pytest.approx([2 / 3, 0.5])


def test_build_block_lookup_empty_and_missing_column() -> None:
    empty = pd.DataFrame({"block_key": pd.Series([], dtype=object), "neighborhood": pd.Series([], dtype=object)})
    assert functions.build_block_lookup(empty).empty
    with pytest.raises(KeyError):
        functions.build_block_lookup(pd.DataFrame({"block_key": ["1 MAIN ST"]}))


def test_assign_by_block_matches_and_misses() -> None:
    lookup = pd.DataFrame({"block_key": ["1 MAIN ST", "2 OAK ST"], "neighborhood": ["B", "C"]})
    calls = pd.DataFrame({"block_key": ["2 OAK ST", "9 ELM ST", None, "1 MAIN ST"]}, index=[7, 8, 9, 10])
    out = functions.assign_by_block(calls, lookup)
    assert out.index.tolist() == [7, 8, 9, 10]
    assert out.loc[7, "neighborhood"] == "C"
    assert out.loc[10, "neighborhood"] == "B"
    assert out["neighborhood"].isna().tolist() == [False, True, True, False]
    assert "neighborhood" not in calls.columns


def test_assign_by_block_errors() -> None:
    lookup = pd.DataFrame({"block_key": ["1 MAIN ST", "1 MAIN ST"], "neighborhood": ["B", "C"]})
    calls = pd.DataFrame({"block_key": ["1 MAIN ST"]})
    with pytest.raises(ValueError, match="more than once"):
        functions.assign_by_block(calls, lookup)
    with pytest.raises(KeyError):
        functions.assign_by_block(pd.DataFrame({"x": [1]}), lookup.iloc[:1])
    with pytest.raises(KeyError):
        functions.assign_by_block(calls.assign(neighborhood="A"), lookup.iloc[:1])


# ---------------------------------------------------------------- call_to_crime_ratio

def test_call_to_crime_ratio_known_values() -> None:
    df = pd.DataFrame({"area": ["A", "B", "C"], "calls": [400, 100, 50], "crimes": [100, 100, 3]})
    out = functions.call_to_crime_ratio(df, "calls", "crimes", min_crimes=10)
    assert out["low_crime"].tolist() == [False, False, True]
    assert out["calls_per_crime"].iloc[:2].tolist() == [4.0, 1.0]
    # Pooled ratio over A and B = 500 / 200 = 2.5.
    assert out["relative_to_city"].iloc[:2].tolist() == pytest.approx([1.6, 0.4])
    assert out.loc[2, ["calls_per_crime", "ratio_low", "ratio_high", "relative_to_city"]].isna().all()
    assert "calls_per_crime" not in df.columns


def test_call_to_crime_ratio_interval_matches_formula() -> None:
    df = pd.DataFrame({"calls": [400], "crimes": [100]})
    out = functions.call_to_crime_ratio(df, "calls", "crimes", min_crimes=1)
    se = math.sqrt(1 / 400 + 1 / 100)
    assert out["ratio_low"].iloc[0] == pytest.approx(4 * math.exp(-1.959964 * se), rel=1e-5)
    assert out["ratio_high"].iloc[0] == pytest.approx(4 * math.exp(1.959964 * se), rel=1e-5)


def test_call_to_crime_ratio_zero_crimes_and_zero_calls() -> None:
    df = pd.DataFrame({"calls": [10, 0], "crimes": [0, 50]})
    out = functions.call_to_crime_ratio(df, "calls", "crimes", min_crimes=1)
    # Zero crimes: flagged, no infinite ratio.
    assert bool(out["low_crime"].iloc[0]) and pd.isna(out["calls_per_crime"].iloc[0])
    assert not (out["calls_per_crime"] == float("inf")).any()
    # Zero calls: ratio 0 is real, but no log-scale interval.
    assert out["calls_per_crime"].iloc[1] == 0
    assert pd.isna(out["ratio_low"].iloc[1])


def test_call_to_crime_ratio_all_low_and_empty() -> None:
    df = pd.DataFrame({"calls": [5, 6], "crimes": [1, 2]})
    out = functions.call_to_crime_ratio(df, "calls", "crimes", min_crimes=10)
    assert out["low_crime"].all() and out["calls_per_crime"].isna().all()
    empty = pd.DataFrame({"calls": pd.Series([], dtype=int), "crimes": pd.Series([], dtype=int)})
    assert functions.call_to_crime_ratio(empty, "calls", "crimes").empty


def test_call_to_crime_ratio_errors() -> None:
    df = pd.DataFrame({"calls": [1, 2], "crimes": [1, 2]})
    with pytest.raises(KeyError):
        functions.call_to_crime_ratio(df, "calls", "nope")
    with pytest.raises(ValueError, match="min_crimes"):
        functions.call_to_crime_ratio(df, "calls", "crimes", min_crimes=0)
    with pytest.raises(ValueError, match="level"):
        functions.call_to_crime_ratio(df, "calls", "crimes", level=1.5)
    with pytest.raises(ValueError, match="negative"):
        functions.call_to_crime_ratio(df.assign(calls=[-1, 2]), "calls", "crimes")
    with pytest.raises(ValueError, match="missing"):
        functions.call_to_crime_ratio(df.assign(calls=[None, 2]), "calls", "crimes")
