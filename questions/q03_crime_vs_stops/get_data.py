"""Download the raw files used by Q3 into ``data/raw/``.

The notebook calls ``ensure_raw`` before it reads any data, so on a fresh clone
(or on Binder) the files it needs are downloaded automatically. You can also
run the script yourself from anywhere inside the repository::

    python questions/q03_crime_vs_stops/get_data.py           # download missing files
    python questions/q03_crime_vs_stops/get_data.py --force   # download everything again

Existing files are kept. Each file's SHA-256 is compared with the value
documented in the Q3 README. The BPD sources are live, so a new download can
differ from the documented snapshot; the script then warns instead of failing.

Q4 has its own copy of this logic (``questions/q04_crime_vs_calls_by_neighborhood/
get_data.py``) so the two folders do not depend on each other.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"

ITEM = "https://www.arcgis.com/sharing/rest/content/items/{}/data"
CASES_LATLON = (
    "https://services7.arcgis.com/vIHhVXjE1ToSg0Fz/arcgis/rest/services/"
    "cases_latlon/FeatureServer/0"
)
NEIGHBORHOODS = (
    "https://services1.arcgis.com/IYiCpZoSIq9lAxi8/arcgis/rest/services/"
    "Neighborhoods/FeatureServer/8/query?where=1%3D1&outFields=*&outSR=4326&f=geojson"
)
# The layer stores UTC. Querying from 2023-12-31 (one day early) keeps every
# record that falls on 2024-01-01 in Berkeley local time; the notebook then
# filters on local dates.
CASES_WHERE = "Occurred_Datetime >= DATE '2023-12-31'"
FEATURE_LAYER = "feature-layer"

# file name -> (where it comes from, documented SHA-256 of the snapshot)
FILES = {
    "berkeley_pd_stop_data.csv": (
        ITEM.format("078f7d987228453ca30cf7a99311d8de"),
        "52eecf738f2021dc2fd165903db691d48a6bac17b25dfa45b7a37e0ba95938b3",
    ),
    "berkeley_pd_cases_latlon_2024_current.csv": (
        FEATURE_LAYER,
        "f43a7e1ef206872762f877b1f5b58ec43f11d46e1a257e40c60869b2d8d20861",
    ),
    "berkeley_neighborhoods.geojson": (
        NEIGHBORHOODS,
        "da833a71eb03138136e4e94dfbab41be3eb7c378d2ba1cc8e8358d73e946f327",
    ),
    # Not read by the notebook; used only for the README's cross-check of the
    # crime layer against the hub's crime CSV.
    "berkeley_pd_cases_2016_current.csv": (
        ITEM.format("2501f4e4924046afa2a2be6a685bc9b2"),
        "7a45811056eb7aca1b54831c725d2fb34523537e78c4a9bdb8987e55765c67c5",
    ),
}

#: Files the Q3 notebook reads.
NOTEBOOK_FILES = (
    "berkeley_pd_stop_data.csv",
    "berkeley_pd_cases_latlon_2024_current.csv",
    "berkeley_neighborhoods.geojson",
)

_RETRIES = 4


def _get_json(url: str) -> dict:
    """Fetch and parse JSON, retrying a few times on network errors."""
    for attempt in range(1, _RETRIES + 1):
        try:
            with urllib.request.urlopen(url, timeout=120) as resp:
                return json.load(resp)
        except OSError as err:
            if attempt == _RETRIES:
                raise
            print(f"  retry {attempt}: {err}")
            time.sleep(3 * attempt)
    raise AssertionError("unreachable")


def _fetch_url(url: str, out: Path) -> None:
    """Save the body of ``url`` to ``out``, retrying a few times on network errors."""
    for attempt in range(1, _RETRIES + 1):
        try:
            urllib.request.urlretrieve(url, out)
            return
        except OSError as err:
            if attempt == _RETRIES:
                raise
            print(f"  retry {attempt}: {err}")
            time.sleep(3 * attempt)


def download_feature_layer(layer: str, where: str, out: Path) -> int:
    """Save every attribute row of an ArcGIS feature layer matching ``where``."""
    info = _get_json(layer + "?f=json")
    fields = [f["name"] for f in info["fields"]]
    page = min(info.get("maxRecordCount", 1000), 2000)
    params = {"where": where, "f": "json"}
    total = _get_json(layer + "/query?" + urllib.parse.urlencode({**params, "returnCountOnly": "true"}))["count"]
    written = 0
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        while written < total:
            query = {**params, "outFields": "*", "returnGeometry": "false", "orderByFields": "ObjectId",
                     "resultOffset": written, "resultRecordCount": page}
            feats = _get_json(layer + "/query?" + urllib.parse.urlencode(query)).get("features", [])
            if not feats:
                break
            writer.writerows(f["attributes"] for f in feats)
            written += len(feats)
    return written


def _fetch(source: str, out: Path) -> None:
    """Download one source (a URL, or the crime feature layer) to ``out``."""
    if source == FEATURE_LAYER:
        download_feature_layer(CASES_LATLON, CASES_WHERE, out)
    else:
        _fetch_url(source, out)


def sha256(path: Path) -> str:
    """Return the SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def missing_files(names=NOTEBOOK_FILES, raw: Path = RAW) -> list[str]:
    """Return the names in ``names`` that are absent (or empty) in ``raw``, in order.

    Examples
    --------
    >>> missing_files(["no_such_file.csv"], Path("."))
    ['no_such_file.csv']
    """
    return [name for name in names if not (raw / name).is_file() or (raw / name).stat().st_size == 0]


def download(name: str, raw: Path = RAW) -> Path:
    """Download one file listed in ``FILES`` into ``raw`` and return its path.

    The data are written to ``<name>.part`` first and renamed only when the
    download finished, so an interrupted download never looks like a complete
    file.

    Raises
    ------
    KeyError
        If ``name`` is not in ``FILES``.
    RuntimeError
        If the download fails; the message says how to get the file by hand.
    """
    if name not in FILES:
        raise KeyError(f"{name!r} is not a file this script knows how to download: {sorted(FILES)}")
    source = FILES[name][0]
    raw.mkdir(parents=True, exist_ok=True)
    out = raw / name
    part = raw / (name + ".part")
    try:
        _fetch(source, part)
        part.replace(out)
    except Exception as err:
        part.unlink(missing_ok=True)
        where = CASES_LATLON if source == FEATURE_LAYER else source
        raise RuntimeError(
            f"Could not download {name} from {where} ({type(err).__name__}: {err}). "
            "Check the internet connection and run the cell again, or download the file "
            f"by hand into {raw} (links in questions/q03_crime_vs_stops/README.md)."
        ) from err
    return out


def check_hash(path: Path) -> bool:
    """Print whether ``path`` matches its documented SHA-256; return True if it does."""
    actual = sha256(path)
    matches = actual == FILES[path.name][1]
    note = "matches documented snapshot" if matches else "DIFFERS from documented snapshot (live source changed?)"
    print(f"         sha256 {actual[:16]}...  {note}")
    return matches


def ensure_raw(names=NOTEBOOK_FILES, raw: Path = RAW, force: bool = False) -> list[str]:
    """Make sure every file in ``names`` is in ``raw``; download the missing ones.

    Existing files are kept (unless ``force``). Every file's SHA-256 is checked
    against the documented snapshot and the result printed; a mismatch is a
    warning, not an error, because the sources are live.

    Returns
    -------
    list of str
        The names that were downloaded.
    """
    todo = list(names) if force else missing_files(names, raw)
    for name in names:
        if name in todo:
            print(f"download {name}")
            start = time.perf_counter()
            path = download(name, raw)
            print(f"         {path.stat().st_size / 1e6:.1f} MB in {time.perf_counter() - start:.0f} s")
        else:
            print(f"keep     {name}")
        check_hash(raw / name)
    return todo


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--force", action="store_true", help="re-download files that already exist")
    args = parser.parse_args()
    ensure_raw(list(FILES), RAW, force=args.force)


if __name__ == "__main__":
    main()
