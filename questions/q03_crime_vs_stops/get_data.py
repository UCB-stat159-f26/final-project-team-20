"""Download the raw files used by Q3 and Q4 into ``data/raw/``.

Run from anywhere inside the repository::

    python questions/q03_crime_vs_stops/get_data.py

Existing files are kept unless ``--force`` is given. After each download the
script prints the file's SHA-256 so it can be compared with the values in the
Q3/Q4 READMEs. The BPD sources are live, so a new download can differ from
the documented snapshot; the script warns instead of failing in that case.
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
# record that falls on 2024-01-01 in Berkeley local time; the notebooks then
# filter on local dates.
CASES_WHERE = "Occurred_Datetime >= DATE '2023-12-31'"

# file name -> (how to get it, documented SHA-256 of the snapshot)
FILES = {
    "berkeley_pd_stop_data.csv": (
        ITEM.format("078f7d987228453ca30cf7a99311d8de"),
        "52eecf738f2021dc2fd165903db691d48a6bac17b25dfa45b7a37e0ba95938b3",
    ),
    "berkeley_pd_cases_2016_current.csv": (
        ITEM.format("2501f4e4924046afa2a2be6a685bc9b2"),
        "7a45811056eb7aca1b54831c725d2fb34523537e78c4a9bdb8987e55765c67c5",
    ),
    "berkeley_pd_calls_for_service_2019_current.csv": (
        ITEM.format("272dfb0d5c5144679368fb2f97422a35"),
        "af8bc7b1fc2dbaf9c751f643fd82b34cb600409bb944207cd8be254487602008",
    ),
    "berkeley_pd_cases_latlon_2024_current.csv": (
        "feature-layer",
        "f43a7e1ef206872762f877b1f5b58ec43f11d46e1a257e40c60869b2d8d20861",
    ),
    "berkeley_neighborhoods.geojson": (
        NEIGHBORHOODS,
        "da833a71eb03138136e4e94dfbab41be3eb7c378d2ba1cc8e8358d73e946f327",
    ),
}


def _get_json(url: str) -> dict:
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=120) as resp:
                return json.load(resp)
        except OSError as err:  # network hiccup: retry a few times
            print(f"  retry {attempt + 1}: {err}")
            time.sleep(3)
    raise RuntimeError(f"Could not fetch {url}")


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


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--force", action="store_true", help="re-download files that already exist")
    args = parser.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    for name, (source, expected) in FILES.items():
        out = RAW / name
        if out.exists() and not args.force:
            print(f"keep     {name}")
        else:
            print(f"download {name}")
            if source == "feature-layer":
                download_feature_layer(CASES_LATLON, CASES_WHERE, out)
            else:
                urllib.request.urlretrieve(source, out)
        actual = sha256(out)
        note = "matches documented snapshot" if actual == expected else "DIFFERS from documented snapshot (live source changed?)"
        print(f"         sha256 {actual}  {note}")


if __name__ == "__main__":
    main()
