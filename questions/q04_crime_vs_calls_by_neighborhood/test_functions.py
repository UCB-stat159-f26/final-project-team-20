"""Tests for this question's functions.

Pytest collects this file when you run ``pytest`` from the repository root.
The loader below imports this folder's ``functions.py`` under a unique module
name so the eight question folders do not shadow each other.

The generic helpers at the end of this file (window, neighborhoods, counts,
merging, correlation) are copies of the Q3 helpers and use the same tests.
"""

import math
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import box

_PATH = Path(__file__).with_name("functions.py")
_SPEC = spec_from_file_location(f"functions_{_PATH.parent.name}", _PATH)
functions = module_from_spec(_SPEC)
assert _SPEC is not None and _SPEC.loader is not None
_SPEC.loader.exec_module(functions)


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


def test_normalize_block_address_strips_city_suffix_only() -> None:
    raw = pd.Series(["1200 5TH ST, BERKELEY", "1200 5th st,  berkeley", "100 MAIN ST, OAKLAND"])
    out = functions.normalize_block_address(raw).tolist()
    assert out == ["1200 5TH ST", "1200 5TH ST", "100 MAIN ST, OAKLAND"]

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


# CALLS_CSV as the team's feature-service export (callsforservice_csv.csv):
# BOM, underscore names, UTC text with "+00", ObjectId at the end.
TEAM_CALLS_CSV = (
    "﻿Incident_Number,CreateDatetime,Call_Type,Source,Block_Address,City,ZIP_Code,ObjectId\n"
    "2024-00000001,2024/01/01 08:30:00+00,CFS 415 - Disturbance,911 Call,2600   SHATTUCK AVE,BERKELEY,94704,1\n"
    "2024-00000002,2024/07/01 13:00:00+00,CFS T - Traffic Stop,Officer Initiated,"
    "UNIVERSITY AVE  &  6TH ST,BERKELEY,94710,2\n"
    "2024-00000003,,CFS 484 - Theft,OnLine,1900 SHATTUCK AVE,BERKELEY,94704,3\n"
)


def test_load_raw_calls_team_export_matches_hub_export(tmp_path) -> None:
    hub = functions.load_raw(_write(tmp_path, "berkeley_pd_calls.csv", CALLS_CSV), "calls")
    team = functions.load_raw(_write(tmp_path, "callsforservice_csv.csv", TEAM_CALLS_CSV), "calls")
    assert {"Incident Number", "Call Type", "Block Address", "ZIP Code"} <= set(team.columns)
    for col in ["Incident Number", "Call Type", "Source", "ZIP Code", "local_datetime", "block_key", "is_community"]:
        pd.testing.assert_series_equal(team[col], hub[col], check_dtype=False)


def test_load_raw_crime_without_coordinates_warns(tmp_path) -> None:
    text = (
        "﻿Case_Number,Occurred_Datetime,Block_Address,ObjectId\n"
        "2024-00000001,2024/01/01 08:00:00+00,6TH ST  &  UNIVERSITY AVE,1\n"
    )
    with pytest.warns(UserWarning, match="lat/lon"):
        df = functions.load_raw(_write(tmp_path, "Berkeley_PD_Cases_2016_to_Current.csv", text), "crime")
    assert df["local_datetime"].iloc[0] == pd.Timestamp("2024-01-01 00:00")
    assert df["block_key"].tolist() == ["6TH ST & UNIVERSITY AVE"]
    assert df["lat"].isna().all() and df["lon"].isna().all()


def test_load_raw_crime_accepts_hub_spaced_names_and_local_time(tmp_path) -> None:
    text = ",Case Number,Occurred Datetime,Block Address\n5,2024-00000001,2024-06-30 17:00:00,1900 SHATTUCK AVE\n"
    with pytest.warns(UserWarning, match="lat/lon"):
        df = functions.load_raw(_write(tmp_path, "berkeley_pd_cases_2016_current.csv", text), "crime")
    assert df["Case_Number"].tolist() == ["2024-00000001"]
    assert df["local_datetime"].iloc[0] == pd.Timestamp("2024-06-30 17:00")


def test_to_local_datetime_same_moment_in_every_format() -> None:
    # Call 2026-00054601 as stored by the hub CSV and the feature service.
    for text in ["2026-12-09 05:41:45-08:00", "2026/12/09 13:41:45+00", "1796823705000", "2026-12-09 05:41:45"]:
        out = functions.to_local_datetime(pd.Series([text]))
        assert out.iloc[0] == pd.Timestamp("2026-12-09 05:41:45"), text
        assert out.dt.tz is None


def test_to_local_datetime_daylight_saving_blanks_and_empty() -> None:
    out = functions.to_local_datetime(pd.Series(["2025/07/16 06:20:11+00", "", None], index=[4, 5, 6]))
    assert out.index.tolist() == [4, 5, 6]
    assert out.iloc[0] == pd.Timestamp("2025-07-15 23:20:11")  # PDT, UTC-7
    assert out.iloc[1:].isna().all()
    assert functions.to_local_datetime(pd.Series([], dtype=str)).empty


def test_to_local_datetime_rejects_mixed_or_bad_values() -> None:
    with pytest.raises(ValueError, match="mix"):
        functions.to_local_datetime(pd.Series(["2026/12/09 13:41:45+00", "1796823705000"]))
    with pytest.raises(ValueError):
        functions.to_local_datetime(pd.Series(["not a date"]))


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


# --------------------------------------------------------- filter_to_window

def _times(values, tz=None):
    times = pd.to_datetime(pd.Series(values))
    return times.dt.tz_localize(tz) if tz else times


def test_filter_to_window_end_date_is_inclusive() -> None:
    df = pd.DataFrame({"t": _times(["2023-12-31 23:59", "2024-01-01 00:00",
                                    "2024-01-02 23:59", "2024-01-03 00:00"])})
    out = functions.filter_to_window(df, "t", "2024-01-01", "2024-01-02")
    assert out.index.tolist() == [1, 2]


def test_filter_to_window_converts_tz_aware_to_local() -> None:
    # 2024-01-01 07:30 UTC is still 2023-12-31 in Berkeley; 08:30 UTC is 2024-01-01.
    df = pd.DataFrame({"t": _times(["2024-01-01 07:30", "2024-01-01 08:30"], tz="UTC")})
    out = functions.filter_to_window(df, "t", "2024-01-01", "2024-01-01")
    assert out.index.tolist() == [1]


def test_filter_to_window_drops_missing_times_and_keeps_input_intact() -> None:
    df = pd.DataFrame({"t": _times(["2024-01-01", None]), "v": [1, 2]})
    out = functions.filter_to_window(df, "t", "2024-01-01", "2024-12-31")
    assert out["v"].tolist() == [1]
    assert len(df) == 2


def test_filter_to_window_empty_input() -> None:
    df = pd.DataFrame({"t": pd.Series([], dtype="datetime64[ns]")})
    assert functions.filter_to_window(df, "t", "2024-01-01", "2024-01-02").empty


def test_filter_to_window_errors() -> None:
    df = pd.DataFrame({"t": _times(["2024-01-01"]), "s": ["2024-01-01"]})
    with pytest.raises(KeyError):
        functions.filter_to_window(df, "missing", "2024-01-01", "2024-01-02")
    with pytest.raises(TypeError):
        functions.filter_to_window(df, "s", "2024-01-01", "2024-01-02")
    with pytest.raises(ValueError):
        functions.filter_to_window(df, "t", "2024-02-01", "2024-01-01")


# ------------------------------------------- load_neighborhoods / assign_neighborhood

def _squares():
    """Two unit squares side by side: A = [0,1]x[0,1], B = [1,2]x[0,1]."""
    return gpd.GeoDataFrame(
        {"neighborhood": ["B", "A"]}, geometry=[box(1, 0, 2, 1), box(0, 0, 1, 1)], crs="EPSG:4326"
    )


def test_load_neighborhoods_fixes_spelling_and_sorts(tmp_path) -> None:
    raw = gpd.GeoDataFrame(
        {"Name": ["Berekley Hills", "Albany Hill"], "Num_Units": [1, 2]},
        geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1)],
        crs="EPSG:4326",
    )
    path = tmp_path / "nb.geojson"
    raw.to_file(path, driver="GeoJSON")
    nb = functions.load_neighborhoods(path)
    assert nb["neighborhood"].tolist() == ["Albany Hill", "Berkeley Hills"]
    assert list(nb.columns) == ["neighborhood", "geometry"]
    assert nb.crs.to_epsg() == 4326


def test_load_neighborhoods_rejects_duplicate_names(tmp_path) -> None:
    raw = gpd.GeoDataFrame(
        {"Name": ["Berekley Hills", "Berkeley Hills"]},
        geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1)],
        crs="EPSG:4326",
    )
    path = tmp_path / "nb.geojson"
    raw.to_file(path, driver="GeoJSON")
    with pytest.raises(ValueError, match="duplicate"):
        functions.load_neighborhoods(path)


def test_assign_neighborhood_inside_outside_missing_and_border() -> None:
    pts = pd.DataFrame(
        {"lat": [0.5, 0.5, 5.0, None, 0.5], "lon": [0.5, 1.5, 5.0, 0.5, 1.0]},
        index=[10, 11, 12, 13, 14],
    )
    out = functions.assign_neighborhood(pts, _squares())
    labels = out["neighborhood"]
    assert labels.loc[10] == "A"
    assert labels.loc[11] == "B"
    assert pd.isna(labels.loc[12])  # outside every polygon
    assert pd.isna(labels.loc[13])  # missing coordinate
    assert labels.loc[14] == "A"  # on the shared border: alphabetically first
    assert out.index.tolist() == [10, 11, 12, 13, 14]
    assert "neighborhood" not in pts.columns  # input untouched


def test_assign_neighborhood_empty_input() -> None:
    pts = pd.DataFrame({"lat": pd.Series([], dtype=float), "lon": pd.Series([], dtype=float)})
    out = functions.assign_neighborhood(pts, _squares())
    assert out.empty and "neighborhood" in out.columns


def test_assign_neighborhood_missing_column() -> None:
    with pytest.raises(KeyError):
        functions.assign_neighborhood(pd.DataFrame({"lat": [0.5]}), _squares())


# --------------------------------------------------------------- counts_by_area

def test_counts_by_area_counts_distinct_ids() -> None:
    # Case 1 has two statute rows in A; it must count once.
    df = pd.DataFrame({"area": ["A", "A", "A", "B"], "case": ["1", "1", "2", "3"]})
    out = functions.counts_by_area(df, "area", id_col="case")
    assert out.to_dict("list") == {"area": ["A", "B"], "count": [2, 1]}


def test_counts_by_area_counts_rows_without_id() -> None:
    df = pd.DataFrame({"area": ["B", "A", "B"]})
    out = functions.counts_by_area(df, "area", count_name="stops")
    assert out.to_dict("list") == {"area": ["A", "B"], "stops": [1, 2]}


def test_counts_by_area_fills_zero_for_known_empty_areas() -> None:
    df = pd.DataFrame({"area": ["A"], "id": [1]})
    out = functions.counts_by_area(df, "area", id_col="id", all_areas=["C", "A", "B"])
    assert out.to_dict("list") == {"area": ["A", "B", "C"], "count": [1, 0, 0]}


def test_counts_by_area_missing_area_dropped_or_flagged() -> None:
    df = pd.DataFrame({"area": ["A", None, float("nan")], "id": [1, 2, 3]})
    dropped = functions.counts_by_area(df, "area", id_col="id")
    assert dropped.to_dict("list") == {"area": ["A"], "count": [1]}
    flagged = functions.counts_by_area(df, "area", id_col="id", missing_label="(unassigned)")
    assert flagged.to_dict("list") == {"area": ["A", "(unassigned)"], "count": [1, 2]}


def test_counts_by_area_empty_input() -> None:
    df = pd.DataFrame({"area": pd.Series([], dtype=object), "id": pd.Series([], dtype=object)})
    assert functions.counts_by_area(df, "area", id_col="id").empty
    out = functions.counts_by_area(df, "area", id_col="id", all_areas=["A"], missing_label="(none)")
    assert out.to_dict("list") == {"area": ["A", "(none)"], "count": [0, 0]}


def test_counts_by_area_errors() -> None:
    df = pd.DataFrame({"area": ["A", "Z"], "id": [1, 2]})
    with pytest.raises(KeyError):
        functions.counts_by_area(df, "nope")
    with pytest.raises(KeyError):
        functions.counts_by_area(df, "area", id_col="nope")
    with pytest.raises(ValueError, match="Z"):
        functions.counts_by_area(df, "area", all_areas=["A"])
    with pytest.raises(ValueError, match="also an area"):
        functions.counts_by_area(df, "area", missing_label="A")


# ------------------------------------------------------------ merge_area_counts

def test_merge_area_counts_outer_join_fills_zero_and_keeps_ints() -> None:
    crime = pd.DataFrame({"area": ["A", "B"], "crimes": [5, 2]})
    stops = pd.DataFrame({"area": ["C", "B"], "stops": [1, 7]})
    out = functions.merge_area_counts(crime, stops, "area")
    assert out.to_dict("list") == {"area": ["A", "B", "C"], "crimes": [5, 2, 0], "stops": [0, 7, 1]}
    assert pd.api.types.is_integer_dtype(out["crimes"])
    assert pd.api.types.is_integer_dtype(out["stops"])


def test_merge_area_counts_can_keep_gaps_as_nan() -> None:
    crime = pd.DataFrame({"area": ["A"], "crimes": [5]})
    stops = pd.DataFrame({"area": ["B"], "stops": [7]})
    out = functions.merge_area_counts(crime, stops, "area", fill_value=None)
    assert out["crimes"].isna().tolist() == [False, True]
    assert out["stops"].isna().tolist() == [True, False]


def test_merge_area_counts_empty_side() -> None:
    crime = pd.DataFrame({"area": ["A"], "crimes": [5]})
    stops = pd.DataFrame({"area": pd.Series([], dtype=object), "stops": pd.Series([], dtype="int64")})
    out = functions.merge_area_counts(crime, stops, "area")
    assert out.to_dict("list") == {"area": ["A"], "crimes": [5], "stops": [0]}


def test_merge_area_counts_errors() -> None:
    a = pd.DataFrame({"area": ["A", "A"], "x": [1, 2]})
    b = pd.DataFrame({"area": ["A"], "y": [1]})
    with pytest.raises(ValueError, match="repeated"):
        functions.merge_area_counts(a, b, "area")
    with pytest.raises(ValueError, match="share"):
        functions.merge_area_counts(b, b, "area")
    with pytest.raises(KeyError):
        functions.merge_area_counts(b, b.rename(columns={"area": "zone", "y": "z"}), "area")


# ------------------------------------------------------------- area_correlation

def test_area_correlation_perfect_linear() -> None:
    df = pd.DataFrame({"x": [1, 2, 3, 4, 5], "y": [2, 4, 6, 8, 10]})
    res = functions.area_correlation(df, "x", "y")
    assert res["n"] == 5
    assert res["pearson_r"] == pytest.approx(1.0)
    assert res["spearman_rho"] == pytest.approx(1.0)
    assert set(res) == {"n", "pearson_r", "pearson_p", "spearman_rho", "spearman_p"}


def test_area_correlation_monotone_but_not_linear() -> None:
    # Ranks agree perfectly, the straight-line fit does not.
    df = pd.DataFrame({"x": [1, 2, 3, 4, 5], "y": [1, 2, 3, 4, 100]})
    res = functions.area_correlation(df, "x", "y")
    assert res["spearman_rho"] == pytest.approx(1.0)
    assert res["pearson_r"] < 0.8


def test_area_correlation_known_negative_value() -> None:
    df = pd.DataFrame({"x": [1, 2, 3], "y": [3, 1, 2]})
    res = functions.area_correlation(df, "x", "y")
    assert res["pearson_r"] == pytest.approx(-0.5)
    assert res["spearman_rho"] == pytest.approx(-0.5)


def test_area_correlation_drops_missing_and_reports_n() -> None:
    df = pd.DataFrame({"x": [1, 2, 3, 4, None], "y": [1, 2, None, 4, 5]})
    assert functions.area_correlation(df, "x", "y")["n"] == 3


def test_area_correlation_log_option() -> None:
    df = pd.DataFrame({"x": [0, 9, 99, 999], "y": [0, 99, 9999, 999999]})
    # Both columns are logged: log10(1 + x) = 0, 1, 2, 3 and log10(1 + y) = 0, 2, 4, 6.
    assert functions.area_correlation(df, "x", "y", log=True)["pearson_r"] == pytest.approx(1.0)
    assert functions.area_correlation(df, "x", "y")["pearson_r"] < 0.999
    with pytest.raises(ValueError):
        functions.area_correlation(pd.DataFrame({"x": [-1, 1, 2], "y": [1, 2, 3]}), "x", "y", log=True)


def test_area_correlation_constant_column_gives_nan() -> None:
    df = pd.DataFrame({"x": [1, 2, 3], "y": [5, 5, 5]})
    res = functions.area_correlation(df, "x", "y")
    assert pd.isna(res["pearson_r"]) and pd.isna(res["spearman_rho"])


def test_area_correlation_errors() -> None:
    with pytest.raises(ValueError, match="at least 3"):
        functions.area_correlation(pd.DataFrame({"x": [1, 2], "y": [1, 2]}), "x", "y")
    with pytest.raises(ValueError):
        functions.area_correlation(pd.DataFrame({"x": [], "y": []}), "x", "y")
    with pytest.raises(KeyError):
        functions.area_correlation(pd.DataFrame({"x": [1, 2, 3]}), "x", "y")


# ------------------------------------------------- get_data (no network)

_GD_PATH = Path(__file__).with_name("get_data.py")
_GD_SPEC = spec_from_file_location(f"get_data_{_GD_PATH.parent.name}", _GD_PATH)
get_data = module_from_spec(_GD_SPEC)
assert _GD_SPEC is not None and _GD_SPEC.loader is not None
_GD_SPEC.loader.exec_module(get_data)


def test_get_data_lists_every_notebook_file() -> None:
    assert set(get_data.NOTEBOOK_FILES) <= set(get_data.FILES)


def test_missing_files_reports_absent_and_empty_in_order(tmp_path) -> None:
    (tmp_path / "a.csv").write_text("x\n1\n")
    (tmp_path / "empty.csv").write_text("")
    assert get_data.missing_files(["a.csv", "b.csv", "empty.csv"], tmp_path) == ["b.csv", "empty.csv"]
    assert get_data.missing_files([], tmp_path) == []


def test_ensure_raw_keeps_existing_files_without_downloading(tmp_path, monkeypatch) -> None:
    for name in get_data.NOTEBOOK_FILES:
        (tmp_path / name).write_text("already here\n")

    def no_network(source, out):
        raise AssertionError("ensure_raw must not download files that exist")

    monkeypatch.setattr(get_data, "_fetch", no_network)
    assert get_data.ensure_raw(get_data.NOTEBOOK_FILES, tmp_path) == []


def test_ensure_raw_downloads_only_missing_files(tmp_path, monkeypatch) -> None:
    first, *rest = get_data.NOTEBOOK_FILES
    for name in rest:
        (tmp_path / name).write_text("already here\n")
    fetched = []

    def fake_fetch(source, out):
        fetched.append(out.name)
        out.write_text("downloaded\n")

    monkeypatch.setattr(get_data, "_fetch", fake_fetch)
    assert get_data.ensure_raw(get_data.NOTEBOOK_FILES, tmp_path) == [first]
    assert fetched == [first + ".part"]  # written under a temporary name, then renamed
    assert (tmp_path / first).read_text() == "downloaded\n"
    assert not (tmp_path / (first + ".part")).exists()


def test_failed_download_raises_clear_error_and_leaves_no_partial_file(tmp_path, monkeypatch) -> None:
    name = get_data.NOTEBOOK_FILES[0]

    def broken_fetch(source, out):
        out.write_text("half a fi")
        raise OSError("connection reset")

    monkeypatch.setattr(get_data, "_fetch", broken_fetch)
    with pytest.raises(RuntimeError, match=f"Could not download {name}.*by hand"):
        get_data.ensure_raw([name], tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_download_rejects_unknown_file(tmp_path) -> None:
    with pytest.raises(KeyError, match="not a file"):
        get_data.download("unknown.csv", tmp_path)
