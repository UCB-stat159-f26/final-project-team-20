"""Download the Q8 Hub files into ``data/raw/`` when they are not already there.

The notebook calls ``ensure_raw()`` before it reads the CSVs. Run it from the
repository root with::

    python questions/q08_call_hotspots_vs_collisions/download_data.py

Calls use the same Hub file as Q7. Collisions are the feature layer used by
Q5. That layer returns 1,000 rows per request, so the download pages through
it. Any existing ``Collision_Data*.csv`` counts as the collision file.
Existing files are left as they are.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

CALLS_URL = (
    "https://www.arcgis.com/sharing/rest/content/items/"
    "272dfb0d5c5144679368fb2f97422a35/data"
)
COLLISION_LAYER = (
    "https://services7.arcgis.com/vIHhVXjE1ToSg0Fz/arcgis/rest/services/"
    + quote("Collision_Data_(2011_to_Current)")
    + "/FeatureServer/0"
)

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
CALLS_NAME = "callsforservice_csv.csv"
COLLISION_NAME = "Collision_Data.csv"
PAGE = 1000


def _session() -> requests.Session:
    session = requests.Session()
    session.mount(
        "https://",
        HTTPAdapter(
            max_retries=Retry(
                total=3,
                backoff_factor=1,
                status_forcelist=[429, 500, 502, 503, 504],
            )
        ),
    )
    return session


def _save_hub_csv(content: bytes, path: Path) -> None:
    """Write a Hub CSV using field names instead of display names."""
    frame = pd.read_csv(BytesIO(content), low_memory=False)
    frame.columns = [str(name).strip().replace(" ", "_") for name in frame.columns]
    frame = frame.loc[:, [name for name in frame.columns if name and not name.startswith("Unnamed")]]
    frame.to_csv(path, index=False)


def _download_collisions(session: requests.Session, path: Path) -> None:
    """Page the collision feature layer and save the columns the notebook uses."""
    info = session.get(COLLISION_LAYER, params={"f": "json"}, timeout=60)
    info.raise_for_status()
    aliases = {field["name"]: field["alias"] for field in info.json()["fields"]}
    rows: list[dict] = []
    offset = 0
    while True:
        response = session.get(
            COLLISION_LAYER + "/query",
            params={
                "where": "1=1",
                "outFields": "*",
                "returnGeometry": "true",
                "outSR": 3857,
                "orderByFields": "ObjectId",
                "resultOffset": offset,
                "resultRecordCount": PAGE,
                "f": "json",
            },
            timeout=120,
        )
        response.raise_for_status()
        payload = response.json()
        if "error" in payload:
            raise RuntimeError(payload["error"])
        features = payload.get("features", [])
        for feature in features:
            row = {
                aliases.get(name, name): value
                for name, value in feature["attributes"].items()
            }
            point = feature.get("geometry") or {}
            row["x"] = point.get("x")
            row["y"] = point.get("y")
            rows.append(row)
        print(f"collisions: {len(rows)}", flush=True)
        if len(features) < PAGE:
            break
        offset += PAGE
    pd.DataFrame(rows).to_csv(path, index=False)


def ensure_raw() -> None:
    """Download any missing Q8 raw file. Skip files that are already on disk."""
    RAW.mkdir(parents=True, exist_ok=True)
    session = _session()

    calls_path = RAW / CALLS_NAME
    if calls_path.is_file() and calls_path.stat().st_size > 0:
        print(f"already present: {calls_path.relative_to(ROOT)}")
    else:
        print(f"downloading {CALLS_NAME}")
        response = session.get(CALLS_URL, timeout=180)
        response.raise_for_status()
        _save_hub_csv(response.content, calls_path)
        print(f"wrote {calls_path.relative_to(ROOT)} ({calls_path.stat().st_size} bytes)")

    found = sorted(RAW.glob("Collision_Data*.csv"))
    if found:
        print(f"already present: {found[0].relative_to(ROOT)}")
        return
    collision_path = RAW / COLLISION_NAME
    print(f"downloading {COLLISION_NAME}")
    _download_collisions(session, collision_path)
    print(f"wrote {collision_path.relative_to(ROOT)} ({collision_path.stat().st_size} bytes)")


if __name__ == "__main__":
    ensure_raw()
