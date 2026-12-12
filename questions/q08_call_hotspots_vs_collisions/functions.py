"""Street-name helpers for Q8 (call locations vs. collision locations).

Calls are mostly hundred-block addresses (``1700 UNIVERSITY AVE``).
Collisions are mostly intersections (``University Avenue & Shattuck Avenue``).
There is no beat, district, or call coordinate, so the shared unit is a
street name.

The Q8 window used with these helpers is January 2021 through June 2026.
The functions themselves do not filter dates.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

import pandas as pd

# Abbreviations used in Block_Address, expanded toward the collision spellings.
_SUFFIXES = {
    "ST": "STREET",
    "AVE": "AVENUE",
    "AV": "AVENUE",
    "BLVD": "BOULEVARD",
    "RD": "ROAD",
    "DR": "DRIVE",
    "WY": "WAY",
    "LN": "LANE",
    "CT": "COURT",
    "PL": "PLACE",
    "TER": "TERRACE",
    "CIR": "CIRCLE",
    "PKWY": "PARKWAY",
    "HWY": "HIGHWAY",
    "ALY": "ALLEY",
    "CRES": "CRESCENT",
    "SQ": "SQUARE",
    "GDNS": "GARDENS",
}
_BARE_SUFFIXES = set(_SUFFIXES.values()) | {
    "PATH",
    "WALK",
    "ROW",
    "LOOP",
    "WAY",
    "STREET",
    "AVENUE",
}
# Single-letter directionals are expanded and kept. WEST STREET and
# NORTH VALLEY STREET are real names, so the words are not deleted.
_DIRECTIONS = {
    "N": "NORTH",
    "S": "SOUTH",
    "E": "EAST",
    "W": "WEST",
    "NE": "NORTHEAST",
    "NW": "NORTHWEST",
    "SE": "SOUTHEAST",
    "SW": "SOUTHWEST",
}
_BOUND = {
    "NB": "NORTHBOUND",
    "SB": "SOUTHBOUND",
    "EB": "EASTBOUND",
    "WB": "WESTBOUND",
}
# Longest suffix first, so AVENUE is not read as AV.
_GLUED_SUFFIXES = tuple(
    sorted(
        (
            ("AVENUE", "AVENUE"),
            ("BOULEVARD", "BOULEVARD"),
            ("STREET", "STREET"),
            ("TERRACE", "TERRACE"),
            ("CIRCLE", "CIRCLE"),
            ("COURT", "COURT"),
            ("PLACE", "PLACE"),
            ("DRIVE", "DRIVE"),
            ("BLVD", "BOULEVARD"),
            ("AVE", "AVENUE"),
            ("HWY", "HIGHWAY"),
            ("WAY", "WAY"),
            ("WY", "WAY"),
            ("RD", "ROAD"),
            ("DR", "DRIVE"),
            ("ST", "STREET"),
            ("LN", "LANE"),
            ("CT", "COURT"),
            ("PL", "PLACE"),
            ("CIR", "CIRCLE"),
            ("TER", "TERRACE"),
        ),
        key=lambda item: len(item[0]),
        reverse=True,
    )
)
_CITY_TAIL = re.compile(r",\s*(BERKELEY|OAKLAND|OAK|ALBANY|EMERYVILLE)\b", re.IGNORECASE)
_INTERSECTION = re.compile(r"\s*(?:&|/)\s*")


def _clean_piece(piece: str) -> str | None:
    """Normalize one side of an address. Return None if no street remains."""
    text = piece.upper().replace(".", " ")
    text = re.sub(r"\([^)]*\)?", " ", text)
    text = _CITY_TAIL.sub(" ", text)
    text = text.replace(",", " ").replace("-", " ")
    text = re.sub(r"[^A-Z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    # "1700 UNIVERSITY AVE" -> "UNIVERSITY AVE". Ordinals such as 6TH stay.
    text = re.sub(r"^\d+\s+", "", text)
    text = re.sub(r"\b\d{4,}\b", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if text in {"", "UNKNOWN", "UNK", "NULL", "NONE", "NAN"}:
        return None

    tokens: list[str] = []
    for token in text.split():
        if token.isdigit():
            # Keep highway numbers (I-80). Long ids were already removed.
            tokens.append(token)
            continue
        # A few collision strings glue the suffix on: "SHATTUCKAVE".
        # Require a stem of 5+ letters so HEARST and OXFORD stay intact.
        for short, full in _GLUED_SUFFIXES:
            stem = token[: -len(short)]
            if token.endswith(short) and len(stem) >= 5 and stem.isalpha():
                tokens.append(stem)
                token = full
                break
        if token in _BOUND:
            token = _BOUND[token]
        elif token in _DIRECTIONS:
            token = _DIRECTIONS[token]
        elif token in _SUFFIXES:
            token = _SUFFIXES[token]
        tokens.append(token)

    joined = " ".join(tokens)
    joined = re.sub(r"\bMARTIN LUTHER KING\b", "MLK", joined)
    joined = re.sub(r"\bMLK JR\b", "MARTIN LUTHER KING JR", joined)
    # A bare "MLK", as in "Ashby Avenue & MLK", has no street type. In these
    # files that name is Martin Luther King Jr Way. "King Street" never
    # matches MLK, so it stays a different street.
    joined = re.sub(r"\bMLK\b", "MARTIN LUTHER KING JR", joined)
    joined = re.sub(r"\bMARTIN LUTHER KING JR STREET\b", "MARTIN LUTHER KING JR WAY", joined)
    joined = re.sub(r"\bMARTIN LUTHER KING JR WAY WAY\b", "MARTIN LUTHER KING JR WAY", joined)
    joined = re.sub(r"\bMARTIN LUTHER KING JR KING WAY\b", "MARTIN LUTHER KING JR WAY", joined)
    joined = re.sub(r"\bMARTIN LUTHER KING JR\b(?!\s+WAY\b)", "MARTIN LUTHER KING JR WAY", joined)
    joined = re.sub(r"\bEL CAMINO REAL ROAD\b", "EL CAMINO REAL", joined)
    words = [word for word in joined.split() if not (word.isdigit() and len(word) >= 4)]
    joined = " ".join(words).strip()
    if not joined or not any(character.isalpha() for character in joined):
        return None
    # "3865 Ave" becomes the bare word AVENUE after the number is removed.
    if joined in _BARE_SUFFIXES:
        return None
    return joined


def normalize_street(text: object) -> str | None:
    """Standardize a block address or intersection to one street key.

    Intersections, whether written with ``&`` or ``/``, are split. Each side
    is normalized, the sides are sorted A to Z, and they are joined with
    `` & ``. ``University Ave & Shattuck Ave`` and ``Shattuck Avenue /
    University Ave`` therefore become the same key. A block address such as
    ``1700 UNIVERSITY AVE`` becomes the single name ``UNIVERSITY AVENUE``.

    Directional prefixes are expanded (``N`` to ``NORTH``, ``W`` to ``WEST``)
    and kept, because they are part of street names. ``MLK JR WAY``, bare
    ``MLK``, and ``MARTIN LUTHER KING JR`` with no street type are all
    ``MARTIN LUTHER KING JR WAY``. ``King Street`` is left unchanged. A trailing city after
    a comma (``, BERKELEY``) is removed. The word BERKELEY inside
    ``BERKELEY WAY`` is kept.

    Parameters
    ----------
    text : str or None
        One ``Block_Address`` or ``Accident Location`` value.

    Returns
    -------
    str or None
        The normalized key, or None when no street name can be read
        (blank, ``Unknown``, or only a house number).

    Examples
    --------
    >>> normalize_street("University Ave / Shattuck Ave")
    'SHATTUCK AVENUE & UNIVERSITY AVENUE'
    >>> normalize_street("1700 UNIVERSITY AVE")
    'UNIVERSITY AVENUE'
    """
    if not isinstance(text, str):
        if text is None or pd.isna(text):
            return None
        text = str(text)

    raw = text.strip()
    if raw == "" or raw.lower() in {"nan", "none", "unknown", "unk"}:
        return None

    names: list[str] = []
    for part in _INTERSECTION.split(raw):
        cleaned = _clean_piece(part)
        if cleaned is not None and cleaned not in names:
            names.append(cleaned)
    if not names:
        return None
    names.sort()
    return " & ".join(names)


def top_n_units(df: pd.DataFrame, unit_col: str, n: int) -> pd.DataFrame:
    """Return the n most frequent units, with counts and shares.

    Ties are broken by the unit label, A to Z. Shares divide by the number
    of non-missing units, so missing locations do not shrink the shares of
    the streets that were read. ``n <= 0`` or an empty column returns no rows.

    Parameters
    ----------
    df : pandas.DataFrame
        Table that holds ``unit_col``.
    unit_col : str
        Column of location keys, usually the output of ``normalize_street``.
    n : int
        How many units to keep.

    Returns
    -------
    pandas.DataFrame
        Columns ``unit_col``, ``count``, and ``share``. ``share`` is a
        fraction from 0 to 1.

    Examples
    --------
    >>> import pandas as pd
    >>> frame = pd.DataFrame({"street": ["A", "A", "B", "B"]})
    >>> top_n_units(frame, "street", 1)["share"].iloc[0]
    0.5
    """
    labels = df[unit_col].dropna()
    columns = [unit_col, "count", "share"]
    if n <= 0 or labels.empty:
        return pd.DataFrame(columns=columns)

    counts = labels.value_counts(dropna=True)
    ranked = counts.rename("count").rename_axis(unit_col).reset_index()
    ranked = ranked.sort_values(
        ["count", unit_col], ascending=[False, True], kind="mergesort"
    )
    ranked = ranked.head(n).reset_index(drop=True)
    ranked["share"] = ranked["count"] / int(counts.sum())
    return ranked


def rank_overlap(a: Sequence[object], b: Sequence[object], n: int = 10) -> float:
    """Jaccard similarity of the first n distinct items in two ranked lists.

    Order inside each list is the rank order (best first). Jaccard itself
    ignores order and uses set membership: intersection size divided by
    union size. Duplicate labels in one list count once. Missing labels
    are skipped. If both top-n sets are empty, the similarity is undefined
    and the result is missing.

    Parameters
    ----------
    a : sequence
        Ranked labels, best first. A call street list in the Q8 use.
    b : sequence
        Ranked labels, best first. A collision street list in the Q8 use.
    n : int, optional
        How many distinct labels to take from the front of each list.
        Defaults to 10.

    Returns
    -------
    float
        Jaccard similarity between 0 and 1, or NaN when both sets are empty.

    Examples
    --------
    >>> rank_overlap(["A", "B", "C"], ["B", "C", "D"], n=3)
    0.5
    """
    left = _top_items(a, n)
    right = _top_items(b, n)
    if not left and not right:
        return float("nan")
    if not left or not right:
        return 0.0
    shared = len(left & right)
    return shared / len(left | right)


def _top_items(items: Sequence[object], n: int) -> set[object]:
    """First n distinct non-missing items, preserving rank order."""
    if n <= 0:
        return set()
    chosen: list[object] = []
    for item in items:
        if item is None or pd.isna(item):
            continue
        if item not in chosen:
            chosen.append(item)
        if len(chosen) == n:
            break
    return set(chosen)
