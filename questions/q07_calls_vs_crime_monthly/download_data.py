"""Download the Q7 Hub files into ``data/raw/`` when they are not already there.

The notebook calls ``ensure_raw()`` before it reads the CSVs. Run it from the
repository root with::

    python questions/q07_calls_vs_crime_monthly/download_data.py

Existing files are left as they are.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Published Hub CSVs. Same items documented in the Q3 and Q4 READMEs.
# The files use display names ("Call Type"). The notebooks use the field
# names ("Call_Type"), so the header is rewritten on the way in.
CALLS_URL = (
    "https://www.arcgis.com/sharing/rest/content/items/"
    "272dfb0d5c5144679368fb2f97422a35/data"
)
CASES_URL = (
    "https://www.arcgis.com/sharing/rest/content/items/"
    "2501f4e4924046afa2a2be6a685bc9b2/data"
)

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
FILES = {
    "callsforservice_csv.csv": CALLS_URL,
    "Berkeley_PD_Cases_2016_to_Current.csv": CASES_URL,
}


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


def ensure_raw() -> None:
    """Download any missing Q7 raw file. Skip files that are already on disk."""
    RAW.mkdir(parents=True, exist_ok=True)
    session = _session()
    for name, url in FILES.items():
        path = RAW / name
        if path.is_file() and path.stat().st_size > 0:
            print(f"already present: {path.relative_to(ROOT)}")
            continue
        print(f"downloading {name}")
        response = session.get(url, timeout=180)
        response.raise_for_status()
        _save_hub_csv(response.content, path)
        print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size} bytes)")


if __name__ == "__main__":
    ensure_raw()
