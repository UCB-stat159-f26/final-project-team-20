"""Download the Q2 raw files into ``data/raw/`` when they are not already there.

The notebook calls ``ensure_raw()`` before it reads the CSVs. Run it from the
repository root with::

    python questions/q02_weekday_vs_weekend/download_data.py

Existing files are left as they are.

Based on ``questions/q07_calls_vs_crime_monthly/download_data.py``, with one
difference: this question needs the ArcGIS feature-service exports of the calls
and the cases, whose timestamps look like ``2026/12/05 13:31:03+00`` (UTC),
because that is the only format ``parse_bpd_datetime`` (from Q1) accepts. Q7
saves the Hub CSVs, which store times as ``2026-12-09 05:41:45-08:00`` (calls)
and ``2026-12-08 00:39:00`` (cases), under the same file names. If a file is
already there in another format, ``ensure_raw`` stops with an error instead of
quietly giving the notebook a file it would read as empty.

This is a copy of ``questions/q01_night_vs_day_calls/download_data.py`` with
the cases file added, so the download step does not depend on the Q1 folder.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# ArcGIS Hub CSV exports of the "callsforservice_csv" feature service
# (item 3be134af40954e19a3d308779a65f175) and the "Berkeley PD Cases 2016 to
# Current" feature service (item 4f77ec668f354c24aeabc101cfc23e35), saved
# exactly as downloaded.
CALLS_URL = (
    "https://hub.arcgis.com/api/download/v1/items/"
    "3be134af40954e19a3d308779a65f175/csv?redirect=true&layers=0"
)
CASES_URL = (
    "https://hub.arcgis.com/api/download/v1/items/"
    "4f77ec668f354c24aeabc101cfc23e35/csv?redirect=true&layers=0"
)

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"

# file name -> (download URL, timestamp column checked for the "+00" format)
FILES = {
    "callsforservice_csv.csv": (CALLS_URL, "CreateDatetime"),
    "Berkeley_PD_Cases_2016_to_Current.csv": (CASES_URL, "Occurred_Datetime"),
}

#: Timestamp format parse_bpd_datetime accepts, e.g. "2026/12/05 13:31:03+00".
BPD_TIME = re.compile(r"\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}\+00")

# How many data rows to scan for the first non-blank timestamp.
_ROWS_TO_SCAN = 1000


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


def first_timestamp(path: Path, column: str) -> str | None:
    """Return the first non-blank value of ``column`` in a CSV, or None.

    Raises
    ------
    KeyError
        If the file has no ``column``.
    """
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if column not in (reader.fieldnames or []):
            raise KeyError(f"{path.name} has no column {column!r}; columns: {reader.fieldnames}")
        for i, row in enumerate(reader):
            value = (row[column] or "").strip()
            if value:
                return value
            if i + 1 >= _ROWS_TO_SCAN:
                break
    return None


def format_problem(path: Path, column: str) -> str | None:
    """Describe why ``column`` does not hold "+00" timestamps, or return None if it does.

    Examples of rejected values: ``2026-12-09 05:41:45-08:00`` (Hub CSV, as
    saved by Q7's download script) and ``2026-12-08 00:39:00``.
    """
    try:
        value = first_timestamp(path, column)
    except KeyError:
        return f"it has no {column} column"
    if value is None:
        return f"its {column} column is blank in the first {_ROWS_TO_SCAN} rows"
    if not BPD_TIME.fullmatch(value):
        return f"its first {column} value is {value!r}"
    return None


def check_existing(path: Path, column: str) -> None:
    """Raise RuntimeError if an existing raw file is not in the "+00" format."""
    problem = format_problem(path, column)
    if problem:
        raise RuntimeError(
            f"data/raw/{path.name} is in a different format than this notebook needs: "
            f"{problem}, but parse_bpd_datetime expects UTC times like "
            f"'2026/12/05 13:31:03+00'. It was probably downloaded by Q7's "
            f"download_data.py, which saves the Hub CSV under the same name. To fix it, "
            f"move data/raw/{path.name} aside (for example rename it to "
            f"{path.stem}_q07{path.suffix}) and run this cell again; the right file will "
            f"be downloaded. The file was not changed."
        )


def _download(session: requests.Session, url: str, out: Path) -> None:
    """Save the body of ``url`` to ``out`` exactly as received."""
    with session.get(url, timeout=180, stream=True) as response:
        response.raise_for_status()
        with out.open("wb") as fh:
            for chunk in response.iter_content(chunk_size=1 << 20):
                fh.write(chunk)


def ensure_raw(raw: Path = RAW) -> None:
    """Download any missing Q2 raw file. Check files that are already on disk.

    A download is written to ``<name>.part`` and renamed only when it is
    complete and in the expected format, so an interrupted download never
    looks like a finished file.

    Raises
    ------
    RuntimeError
        If an existing file is not in the "+00" format (it is left untouched),
        or a new download is not (nothing is saved).
    requests.HTTPError, requests.ConnectionError
        If the download fails after retries.
    """
    raw.mkdir(parents=True, exist_ok=True)
    session = None
    for name, (url, column) in FILES.items():
        path = raw / name
        if path.is_file() and path.stat().st_size > 0:
            check_existing(path, column)
            print(f"already present: data/raw/{name}")
            continue
        print(f"downloading {name}")
        session = session or _session()
        part = raw / (name + ".part")
        try:
            _download(session, url, part)
            problem = format_problem(part, column)
            if problem:
                raise RuntimeError(
                    f"The download of {name} from {url} is not in the expected format "
                    f"({problem}; expected UTC times like '2026/12/05 13:31:03+00'). "
                    "The source may have changed; nothing was saved."
                )
            part.replace(path)
        finally:
            part.unlink(missing_ok=True)
        print(f"wrote data/raw/{name} ({path.stat().st_size} bytes)")


if __name__ == "__main__":
    ensure_raw()
