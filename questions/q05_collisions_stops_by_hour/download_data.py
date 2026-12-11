"""Download a small 2021–2022 subset from the supplied BPD Transparency Hub."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

HUB = "https://bpd-transparency-initiative-berkeleypd.hub.arcgis.com"
BASE = "https://services7.arcgis.com/vIHhVXjE1ToSg0Fz/ArcGIS/rest/services"
SOURCES = {
    "collisions": {
        "url": f"{BASE}/Collision_Data_(2011_to_Current)/FeatureServer/0",
        "item_id": "fcb1720b81844fed9d2212ffe2f35c74",
        "fields": "ObjectId,Date,Time,Hour,Year",
        "where": "Year >= 2021 AND Year < 2023",
        "geometry": True,
    },
    "stops": {
        "url": f"{BASE}/Berkeley_PD_Stop_Data_October_2020_Current/FeatureServer/0",
        "item_id": "7669ae27b0654792afd20c67c0e0952f",
        "fields": "ObjectId,LEA_RecordID,PersonNum,DateTimeSortable,DateTimeOfStop,City,TypeOfStop,PrimaryReasonForStop,Latitude,Longitude",
        "where": "DateTimeSortable >= 20210101000000 AND DateTimeSortable < 20230101000000",
        "geometry": False,
    },
}


def fetch_records(source: dict) -> tuple[pd.DataFrame, int]:
    """Fetch all matching ArcGIS rows and check count and unique ObjectIds.

    Parameters
    ----------
    source : dict
        A SOURCES entry defining url, fields, where, and geometry.

    Returns
    -------
    tuple[pandas.DataFrame, int]
        Selected fields (plus WGS84 point coordinates) and the server's row
        count. Raises on API errors, incomplete downloads, or duplicate IDs.
    """
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=Retry(
        total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504]
    )))

    def query(**params):
        response = session.get(source["url"] + "/query", params={
            "f": "pjson", "where": source["where"], **params,
        }, timeout=60)
        response.raise_for_status()
        payload = response.json()
        if "error" in payload:
            raise RuntimeError(payload["error"])
        return payload

    count = int(query(returnCountOnly="true")["count"])
    rows = []
    for offset in range(0, count, 1000):
        payload = query(outFields=source["fields"], orderByFields="ObjectId ASC",
                        resultOffset=offset, resultRecordCount=1000, outSR=4326,
                        returnGeometry=str(source["geometry"]).lower())
        for feature in payload.get("features", []):
            row = feature["attributes"].copy()
            if source["geometry"]:
                point = feature.get("geometry") or {}
                row.update(longitude=point.get("x"), latitude=point.get("y"))
            rows.append(row)
        print(f"{source['item_id']}: {len(rows)}/{count}", flush=True)
    frame = pd.DataFrame(rows)
    if len(frame) != count or frame["ObjectId"].isna().any() or frame["ObjectId"].duplicated().any():
        raise ValueError("Download is incomplete or has repeated ObjectIds.")
    return frame, count


def main():
    """Write compressed source subsets and a provenance manifest beside the notebook."""
    destination = Path(__file__).with_name("data")
    destination.mkdir(exist_ok=True)
    manifest = {"hub": HUB + "/search", "retrieved_utc": datetime.now(timezone.utc).isoformat(),
                "window": "2021-01-01 <= local date < 2023-01-01", "sources": {}}
    for name, source in SOURCES.items():
        frame, count = fetch_records(source)
        path = destination / f"{name}_2021_2022.csv.gz"
        frame.to_csv(path, index=False, compression={"method": "gzip", "mtime": 0})
        manifest["sources"][name] = {
            **source, "rows": count, "file": path.name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    (destination / "sources.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
