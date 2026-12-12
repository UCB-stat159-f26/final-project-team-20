"""Tests for Q7 monthly-count and correlation helpers.

Each test uses a tiny frame with a known answer. The loader imports this
folder's functions.py under a unique module name so it does not collide
with the other question folders.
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


def test_to_pacific_month_keeps_evening_calls_in_the_local_month() -> None:
    # 08:00 UTC on Jan 1 is midnight Pacific, still January.
    # 07:30 UTC on Jan 1 is 23:30 on Dec 31 Pacific.
    stamps = pd.Series(["2021-01-01 08:00:00+00", "2021-01-01 07:30:00+00", pd.NA])
    months = functions.to_pacific_month(stamps)
    assert months.iloc[0] == pd.Period("2021-01", freq="M")
    assert months.iloc[1] == pd.Period("2020-12", freq="M")
    assert pd.isna(months.iloc[2])


def test_to_pacific_month_empty_input() -> None:
    months = functions.to_pacific_month(pd.Series([], dtype="object"))
    assert len(months) == 0


def test_monthly_counts_counts_rows_and_drops_missing_dates() -> None:
    frame = pd.DataFrame(
        {
            "when": [
                "2021-03-10 18:00:00+00",
                "2021-03-11 18:00:00+00",
                "2021-04-02 18:00:00+00",
                None,
            ]
        }
    )
    counts = functions.monthly_counts(frame, "when")
    assert list(counts.index) == [pd.Period("2021-03", freq="M"), pd.Period("2021-04", freq="M")]
    assert counts.loc[pd.Period("2021-03", freq="M"), "count"] == 2
    assert counts.loc[pd.Period("2021-04", freq="M"), "count"] == 1


def test_monthly_counts_wide_categories_and_distinct_ids() -> None:
    frame = pd.DataFrame(
        {
            "when": ["2021-05-10 18:00:00+00"] * 4,
            "kind": ["Theft", "Theft", "Theft", "Disturbance"],
            "case": ["c1", "c1", "c2", "c3"],
        }
    )
    wide = functions.monthly_counts(
        frame, "when", category_col="kind", unique_id_col="case"
    )
    month = pd.Period("2021-05", freq="M")
    # Two Theft rows share one case number, so Theft is 2 distinct cases.
    assert wide.loc[month, "Theft"] == 2
    assert wide.loc[month, "Disturbance"] == 1
    assert list(wide.columns) == ["Disturbance", "Theft"]


def test_monthly_counts_empty_input() -> None:
    frame = pd.DataFrame({"when": pd.Series(dtype="object"), "kind": pd.Series(dtype="object")})
    assert functions.monthly_counts(frame, "when", category_col="kind").empty


def test_monthly_counts_drops_missing_categories() -> None:
    frame = pd.DataFrame(
        {
            "when": ["2021-06-10 18:00:00+00", "2021-06-11 18:00:00+00"],
            "kind": ["Theft", pd.NA],
        }
    )
    wide = functions.monthly_counts(frame, "when", category_col="kind")
    assert list(wide.columns) == ["Theft"]
    assert wide.iloc[0, 0] == 1


def test_top_categories_known_order_and_share() -> None:
    frame = pd.DataFrame({"kind": ["b", "a", "a", "a", "b"]})
    ranked = functions.top_categories(frame, "kind", n=2)
    assert ranked[ranked.columns[0]].tolist() == ["a", "b"]
    assert ranked["count"].tolist() == [3, 2]
    assert ranked["share"].tolist() == pytest.approx([0.6, 0.4])


def test_top_categories_tie_uses_alphabetical_order() -> None:
    frame = pd.DataFrame({"kind": ["b", "a", "b", "a", "c"]})
    ranked = functions.top_categories(frame, "kind", n=1)
    assert ranked.iloc[0, 0] == "a"
    assert ranked["count"].iloc[0] == 2


def test_top_categories_empty_and_missing() -> None:
    empty = pd.DataFrame({"kind": pd.Series(dtype="object")})
    assert functions.top_categories(empty, "kind", n=5).empty
    missing = pd.DataFrame({"kind": [pd.NA, pd.NA]})
    assert functions.top_categories(missing, "kind", n=5).empty
    assert functions.top_categories(pd.DataFrame({"kind": ["a"]}), "kind", n=0).empty


def test_benjamini_hochberg_known_values_and_ties() -> None:
    p_values = pd.Series([0.04, 0.20, 0.01])
    adjusted = functions._benjamini_hochberg(p_values)
    # Sorted p-values 0.01, 0.04, 0.20 become 0.03, 0.06, 0.20.
    assert adjusted.tolist() == pytest.approx([0.06, 0.20, 0.03])

    tied = functions._benjamini_hochberg(pd.Series([0.02, 0.02]))
    assert tied.tolist() == pytest.approx([0.02, 0.02])

    assert functions._benjamini_hochberg(pd.Series([np.nan])).isna().all()


def test_spearman_with_fdr_perfect_correlation_and_adjustment() -> None:
    target = list(range(1, 11))
    mild = [1, 3, 2, 5, 4, 6, 8, 7, 9, 10]
    weak = [10, 1, 9, 2, 8, 3, 7, 4, 6, 5]
    frame = pd.DataFrame({"cases": target, "mild": mild, "weak": weak})
    result = functions.spearman_with_fdr(frame, "cases", ["mild", "weak"])

    assert result["variable"].tolist() == ["mild", "weak"]
    assert result["n"].tolist() == [10, 10]
    assert result["correlation"].tolist() == pytest.approx(
        [0.9636363636363635, -0.1515151515151515]
    )
    # Two tests. The smaller p-value is multiplied by 2; the larger is unchanged.
    assert result["p_bh"].iloc[0] == pytest.approx(result["p_value"].iloc[0] * 2)
    assert result["p_bh"].iloc[1] == pytest.approx(result["p_value"].iloc[1])


def test_spearman_with_fdr_edges() -> None:
    perfect = pd.DataFrame({"y": [1, 2, 3, 4], "x": [4, 3, 2, 1]})
    negative = functions.spearman_with_fdr(perfect, "y", ["x"])
    assert negative["correlation"].iloc[0] == pytest.approx(-1.0)

    # A constant column has no rank correlation.
    constant = pd.DataFrame({"y": [1, 2, 3, 4], "x": [5, 5, 5, 5]})
    flat = functions.spearman_with_fdr(constant, "y", ["x"])
    assert flat["n"].iloc[0] == 4
    assert pd.isna(flat["correlation"].iloc[0])
    assert pd.isna(flat["p_bh"].iloc[0])

    # Pairwise deletion keeps the four complete pairs, which line up exactly.
    missing = pd.DataFrame({"y": [1, 2, None, 4, 5], "x": [1, 2, 9, 4, 5]})
    kept = functions.spearman_with_fdr(missing, "y", ["x"])
    assert kept["n"].iloc[0] == 4
    assert kept["correlation"].iloc[0] == pytest.approx(1.0)

    empty_cols = functions.spearman_with_fdr(perfect, "y", [])
    assert empty_cols.empty
    assert list(empty_cols.columns) == ["variable", "n", "correlation", "p_value", "p_bh"]
