"""Tests for Q8 street-name and overlap helpers.

Each test uses a tiny hand-built input with a known answer. The loader
imports this folder's functions.py under a unique module name.
"""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import math

import pandas as pd
import pytest

_PATH = Path(__file__).with_name("functions.py")
_SPEC = spec_from_file_location(f"functions_{_PATH.parent.name}", _PATH)
functions = module_from_spec(_SPEC)
assert _SPEC is not None and _SPEC.loader is not None
_SPEC.loader.exec_module(functions)


def test_normalize_street_matches_blocks_and_intersections() -> None:
    block = functions.normalize_street("1700 UNIVERSITY AVE")
    ampersand = functions.normalize_street("UNIVERSITY AVE  &  SHATTUCK AVE")
    slash = functions.normalize_street("University Ave / Shattuck Ave")
    spelled = functions.normalize_street("Shattuck Avenue & University Avenue")
    assert block == "UNIVERSITY AVENUE"
    assert ampersand == slash == spelled == "SHATTUCK AVENUE & UNIVERSITY AVENUE"


def test_normalize_street_aliases_and_real_names() -> None:
    assert functions.normalize_street("MLK Jr Way") == "MARTIN LUTHER KING JR WAY"
    assert functions.normalize_street("2100 MARTIN LUTHER KING JR WAY") == (
        "MARTIN LUTHER KING JR WAY"
    )
    assert functions.normalize_street("Dwight Wy") == "DWIGHT WAY"
    assert functions.normalize_street("HEARST AVE") == "HEARST AVENUE"
    assert functions.normalize_street("2000 BERKELEY WAY") == "BERKELEY WAY"
    assert functions.normalize_street("2300 OAK ST") == "OAK STREET"
    assert functions.normalize_street("1800 6TH ST") == "6TH STREET"
    assert functions.normalize_street("Ashby Avenue & King Street") == (
        "ASHBY AVENUE & KING STREET"
    )


def test_bare_mlk_maps_to_martin_luther_king_jr_way() -> None:
    # Collision intersections often say "MLK" with no "Jr Way".
    # One call row is the block "1700 MARTIN LUTHER KING JR" with no type.
    raw_variants = [
        "MLK & Vine Street",
        "Ashby Avenue & MLK",
        "Adeline Street & MLK",
        "MLK & University Avenue",
        "1700 MARTIN LUTHER KING JR",
        "MLK",
    ]
    for text in raw_variants:
        parts = functions.normalize_street(text).split(" & ")
        assert "MARTIN LUTHER KING JR WAY" in parts
        assert "MARTIN LUTHER KING JR" not in parts
    assert functions.normalize_street("MLK & Vine Street") == (
        "MARTIN LUTHER KING JR WAY & VINE STREET"
    )
    # King Street is a different road and must not inherit the Way alias.
    assert functions.normalize_street("Ashby Avenue & King Street") == (
        "ASHBY AVENUE & KING STREET"
    )


def test_normalize_street_empty_and_unknown() -> None:
    assert functions.normalize_street(None) is None
    assert functions.normalize_street("") is None
    assert functions.normalize_street("Unknown") is None
    assert functions.normalize_street("   ") is None
    assert functions.normalize_street(float("nan")) is None
    # A number plus a bare suffix is not a street.
    assert functions.normalize_street("3865 Ave, Oak") is None


def test_top_n_units_known_counts_shares_and_ties() -> None:
    frame = pd.DataFrame({"street": ["B", "A", "B", "A", "C", None]})
    ranked = functions.top_n_units(frame, "street", n=2)
    # A and B both occur twice. Alphabetical order keeps A first.
    # The missing value is not in the denominator, so each share is 2/5.
    assert ranked["street"].tolist() == ["A", "B"]
    assert ranked["count"].tolist() == [2, 2]
    assert ranked["share"].tolist() == pytest.approx([0.4, 0.4])

    winner = functions.top_n_units(frame, "street", n=1)
    assert winner["street"].iloc[0] == "A"


def test_top_n_units_empty_and_missing() -> None:
    empty = pd.DataFrame({"street": pd.Series(dtype="object")})
    assert functions.top_n_units(empty, "street", n=5).empty
    missing = pd.DataFrame({"street": [None, None]})
    assert functions.top_n_units(missing, "street", n=5).empty
    assert functions.top_n_units(pd.DataFrame({"street": ["A"]}), "street", n=0).empty


def test_rank_overlap_known_jaccard() -> None:
    assert functions.rank_overlap(["A", "B", "C"], ["B", "C", "D"], n=3) == pytest.approx(0.5)
    assert functions.rank_overlap(["A", "A", "B"], ["B", "A"], n=2) == pytest.approx(1.0)
    assert functions.rank_overlap(["A", "B"], ["C", "D"], n=2) == pytest.approx(0.0)
    # n stops before later names, so D is ignored.
    assert functions.rank_overlap(["A", "B", "D"], ["A", "B", "C"], n=2) == pytest.approx(1.0)


def test_rank_overlap_empty_and_one_sided() -> None:
    assert math.isnan(functions.rank_overlap([], [], n=10))
    assert functions.rank_overlap([], ["A"], n=10) == 0.0
    assert functions.rank_overlap(["A", None, "A"], [None], n=5) == 0.0
    assert math.isnan(functions.rank_overlap(["A", "B"], ["A"], n=0))
