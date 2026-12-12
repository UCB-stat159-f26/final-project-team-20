"""Download the Q8 Hub files into ``data/raw/`` when they are not already there.

The notebook calls ``ensure_raw()`` before it reads the CSVs. A fresh clone
has no raw files. Fill in the URLs below, then run this script from the
repository root::

    python questions/q08_call_hotspots_vs_collisions/download_data.py

Calls use the same filename as Q7. Any existing ``Collision_Data*.csv`` counts
as the collision file, because the notebook loads that pattern. Existing
files are left as they are.
"""

from __future__ import annotations

from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Fill these in with the Transparency Hub file URLs. Leave the name as
# TODO_URL until then. The script will not guess a URL.
TODO_URL = "TODO_URL"

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
CALLS_NAME = "callsforservice_csv.csv"
# Used only when no Collision_Data*.csv is already in data/raw/.
COLLISION_NAME = "Collision_Data.csv"
FILES = {
    CALLS_NAME: TODO_URL,
    COLLISION_NAME: TODO_URL,
}


def ensure_raw() -> None:
    """Download any missing Q8 raw file. Skip files that are already on disk."""
    RAW.mkdir(parents=True, exist_ok=True)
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
    for name, url in FILES.items():
        if name == COLLISION_NAME and any(RAW.glob("Collision_Data*.csv")):
            found = sorted(RAW.glob("Collision_Data*.csv"))[0]
            print(f"already present: {found.relative_to(ROOT)}")
            continue
        path = RAW / name
        if path.is_file() and path.stat().st_size > 0:
            print(f"already present: {path.relative_to(ROOT)}")
            continue
        if url == TODO_URL or not str(url).startswith("http"):
            raise SystemExit(
                f"Missing {path}. Set the Hub URL for {name} in "
                f"{Path(__file__).name}. It is still TODO_URL."
            )
        print(f"downloading {name}")
        response = session.get(url, timeout=180)
        response.raise_for_status()
        path.write_bytes(response.content)
        print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size} bytes)")


if __name__ == "__main__":
    ensure_raw()
