"""Tests for this question's functions.

Pytest collects this file when you run ``pytest`` from the repository root.
The loader below imports this folder's ``functions.py`` under a unique module
name so the eight question folders do not shadow each other.
"""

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

# ---------------------------------------------------------------- load_raw

STOPS_CSV = (
    "\ufeffLEA_Record_ID,PersonNum,StopDate,StopTime,Latitude,Longitude,TypeOfStopDesc,\n"
    "B1,1,01/01/2024,01:20,37.87,-122.28,Vehicular Stop,\n"
    "B1,2,01/01/2024,01:20,37.87,-122.28,Vehicular Stop,\n"
    "B2,1,05/26/2026,23:59,,,Pedestrian Stop,\n"
)

# 1704096000000 ms = 2024-01-01 08:00 UTC = 2024-01-01 00:00 in Berkeley (PST).
# 1719792000000 ms = 2024-07-01 00:00 UTC = 2024-06-30 17:00 in Berkeley (PDT).
CRIME_CSV = (
    "Case_Number,Occurred_Datetime,Statute,Block_Address,ZIP_Code,lat,lon\n"
    "2024-00000001,1704096000000,PC 242,1900 SHATTUCK AVE,94704,37.8726,-122.2685\n"
    "2024-00000001,1704096000000,PC 459,1900 SHATTUCK AVE,94704,37.8726,-122.2685\n"
    "2024-00000002,1719792000000,PC 484,,94704,-361,-361\n"
)


def _write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_load_raw_stops_parses_local_time_and_coordinates(tmp_path) -> None:
    df = functions.load_raw(_write(tmp_path, "stops.csv", STOPS_CSV), "stops")
    assert len(df) == 3
    assert df["local_datetime"].tolist() == [
        pd.Timestamp("2024-01-01 01:20"),
        pd.Timestamp("2024-01-01 01:20"),
        pd.Timestamp("2026-05-26 23:59"),
    ]
    assert df["lat"].iloc[0] == pytest.approx(37.87)
    assert df["lon"].iloc[0] == pytest.approx(-122.28)
    assert df["lat"].isna().tolist() == [False, False, True]
    # The BOM is stripped and the blank trailing column is dropped.
    assert "LEA_Record_ID" in df.columns
    assert not any(col.startswith("Unnamed") for col in df.columns)
    # Identifiers stay as text.
    assert df["PersonNum"].tolist() == ["1", "2", "1"]


def test_load_raw_crime_converts_utc_millis_to_local(tmp_path) -> None:
    df = functions.load_raw(_write(tmp_path, "crime.csv", CRIME_CSV), "crime")
    assert df["local_datetime"].tolist() == [
        pd.Timestamp("2024-01-01 00:00"),
        pd.Timestamp("2024-01-01 00:00"),
        pd.Timestamp("2024-06-30 17:00"),  # daylight saving time: UTC-7
    ]
    assert df["local_datetime"].dt.tz is None
    assert df["ZIP_Code"].tolist() == ["94704"] * 3


def test_load_raw_crime_placeholder_coordinates_become_nan(tmp_path) -> None:
    df = functions.load_raw(_write(tmp_path, "crime.csv", CRIME_CSV), "crime")
    assert df["lat"].isna().tolist() == [False, False, True]
    assert df["lon"].isna().tolist() == [False, False, True]


def test_load_raw_rejects_unknown_kind(tmp_path) -> None:
    with pytest.raises(ValueError, match="kind"):
        functions.load_raw(_write(tmp_path, "x.csv", CRIME_CSV), "calls")


def test_load_raw_missing_column_raises_key_error(tmp_path) -> None:
    path = _write(tmp_path, "bad.csv", "Case_Number,lat,lon\n2024-1,37.8,-122.2\n")
    with pytest.raises(KeyError, match="Occurred_Datetime"):
        functions.load_raw(path, "crime")


def test_load_raw_bad_stop_date_raises(tmp_path) -> None:
    text = "LEA_Record_ID,StopDate,StopTime,Latitude,Longitude\nB1,2024-01-01,01:20,37.8,-122.2\n"
    with pytest.raises(ValueError):
        functions.load_raw(_write(tmp_path, "s.csv", text), "stops")


def test_load_raw_empty_file_returns_empty_frame(tmp_path) -> None:
    path = _write(tmp_path, "empty.csv", CRIME_CSV.splitlines()[0] + "\n")
    df = functions.load_raw(path, "crime")
    assert df.empty
    assert {"local_datetime", "lat", "lon"} <= set(df.columns)


# The same two cases as CRIME_CSV, as the team's feature-service export
# (Berkeley_PD_Cases_2016_to_Current.csv): BOM, UTC text with "+00", no lat/lon.
TEAM_CRIME_CSV = (
    "﻿Case_Number,Occurred_Datetime,Incident_Type,Block_Address,ZIP_Code,ObjectId\n"
    "2024-00000001,2024/01/01 08:00:00+00,Assault,1900 SHATTUCK AVE,94704,1\n"
    "2024-00000002,2024/07/01 00:00:00+00,Theft,,94704,2\n"
)

# ... and as the Open Data hub CSV: spaced names, index column, local time.
HUB_CRIME_CSV = (
    ",Case Number,Occurred Datetime,Incident Type,Block Address,ZIP Code\n"
    "10,2024-00000001,2024-01-01 00:00:00,Assault,1900 SHATTUCK AVE,94704\n"
    "11,2024-00000002,2024-06-30 17:00:00,Theft,,94704\n"
)

EXPECTED_LOCAL = [pd.Timestamp("2024-01-01 00:00"), pd.Timestamp("2024-06-30 17:00")]


def test_load_raw_crime_accepts_team_export_without_coordinates(tmp_path) -> None:
    path = _write(tmp_path, "Berkeley_PD_Cases_2016_to_Current.csv", TEAM_CRIME_CSV)
    with pytest.warns(UserWarning, match="lat/lon"):
        df = functions.load_raw(path, "crime")
    assert df["Case_Number"].tolist() == ["2024-00000001", "2024-00000002"]
    assert df["local_datetime"].tolist() == EXPECTED_LOCAL
    assert df["lat"].isna().all() and df["lon"].isna().all()


def test_load_raw_crime_accepts_hub_spaced_names_and_local_time(tmp_path) -> None:
    path = _write(tmp_path, "berkeley_pd_cases_2016_current.csv", HUB_CRIME_CSV)
    with pytest.warns(UserWarning, match="lat/lon"):
        df = functions.load_raw(path, "crime")
    assert {"Case_Number", "Occurred_Datetime", "Block_Address", "ZIP_Code"} <= set(df.columns)
    assert df["local_datetime"].tolist() == EXPECTED_LOCAL
    assert df["ZIP_Code"].tolist() == ["94704", "94704"]


# ------------------------------------------------------- to_local_datetime

def test_to_local_datetime_same_moment_in_every_format() -> None:
    # Case 2026-00054436 as stored by the three BPD exports.
    formats = ["1796719140000", "2026/12/08 08:39:00+00", "2026-12-08 00:39:00-08:00",
               "2026-12-08T08:39:00Z", "2026-12-08 00:39:00"]
    for text in formats:
        out = functions.to_local_datetime(pd.Series([text]))
        assert out.iloc[0] == pd.Timestamp("2026-12-08 00:39"), text
        assert out.dt.tz is None


def test_to_local_datetime_daylight_saving_and_blanks() -> None:
    out = functions.to_local_datetime(
        pd.Series(["2025/07/16 01:19:00+00", "", None, "2025/01/16 02:19:00+00"], index=[7, 8, 9, 10])
    )
    assert out.index.tolist() == [7, 8, 9, 10]
    assert out.iloc[0] == pd.Timestamp("2025-07-15 18:19")  # PDT, UTC-7
    assert out.iloc[1:3].isna().all()
    assert out.iloc[3] == pd.Timestamp("2025-01-15 18:19")  # PST, UTC-8


def test_to_local_datetime_empty_and_all_blank() -> None:
    assert functions.to_local_datetime(pd.Series([], dtype=str)).empty
    out = functions.to_local_datetime(pd.Series(["", None]))
    assert out.isna().all() and pd.api.types.is_datetime64_any_dtype(out)


def test_to_local_datetime_rejects_mixed_or_bad_values() -> None:
    with pytest.raises(ValueError, match="mix"):
        functions.to_local_datetime(pd.Series(["2026/12/08 08:39:00+00", "2026-12-08 00:39:00"]))
    with pytest.raises(ValueError):
        functions.to_local_datetime(pd.Series(["not a date"]))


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
