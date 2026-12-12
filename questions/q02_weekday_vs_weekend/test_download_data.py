"""Offline tests for this folder's ``download_data.py`` (no network is used).

The download itself is replaced by a fake, so these tests check only the
logic: which files are downloaded, the "+00" format check, and that a failed
or wrong download never leaves a file behind.
"""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

_PATH = Path(__file__).with_name("download_data.py")
_SPEC = spec_from_file_location(f"download_data_{_PATH.parent.name}", _PATH)
download_data = module_from_spec(_SPEC)
assert _SPEC is not None and _SPEC.loader is not None
_SPEC.loader.exec_module(download_data)


def _csv(column: str, *values: str, bom: bool = True) -> str:
    """A tiny CSV with an ID column and the given timestamp values."""
    rows = "".join(f"{i},{v}\n" for i, v in enumerate(values))
    return ("﻿" if bom else "") + f"Id,{column}\n" + rows


GOOD = "2026/12/05 13:31:03+00"
HUB_CALLS = "2026-12-09 05:41:45-08:00"  # what Q7's script saves
HUB_CASES = "2026-12-08 00:39:00"


def _write_all(raw: Path, value: str) -> None:
    for name, (_, column) in download_data.FILES.items():
        (raw / name).write_text(_csv(column, value), encoding="utf-8")


def _no_network(*args, **kwargs):
    raise AssertionError("ensure_raw must not download a file that is already there")


def test_existing_files_in_right_format_are_kept(tmp_path, monkeypatch) -> None:
    _write_all(tmp_path, GOOD)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    monkeypatch.setattr(download_data, "_download", _no_network)
    download_data.ensure_raw(tmp_path)
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


@pytest.mark.parametrize("value", [HUB_CALLS, HUB_CASES])
def test_existing_file_in_other_format_stops_and_is_not_changed(tmp_path, monkeypatch, value) -> None:
    _write_all(tmp_path, value)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    monkeypatch.setattr(download_data, "_download", _no_network)
    with pytest.raises(RuntimeError, match=r"different format.*Q7.*move data/raw/"):
        download_data.ensure_raw(tmp_path)
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


def test_format_check_skips_blank_times_and_handles_no_bom(tmp_path) -> None:
    path = tmp_path / "x.csv"
    path.write_text(_csv("CreateDatetime", "", "  ", GOOD, bom=False), encoding="utf-8")
    assert download_data.format_problem(path, "CreateDatetime") is None
    path.write_text(_csv("CreateDatetime", "", ""), encoding="utf-8")
    assert "blank" in download_data.format_problem(path, "CreateDatetime")
    assert "no Other column" in download_data.format_problem(path, "Other")


def test_missing_files_are_downloaded_and_renamed(tmp_path, monkeypatch) -> None:
    seen = []

    def fake_download(session, url, out):
        seen.append(out.name)
        column = next(col for name, (u, col) in download_data.FILES.items() if u == url)
        out.write_text(_csv(column, GOOD), encoding="utf-8")

    monkeypatch.setattr(download_data, "_download", fake_download)
    download_data.ensure_raw(tmp_path)
    assert seen == [name + ".part" for name in download_data.FILES]
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(download_data.FILES)


def test_download_in_wrong_format_saves_nothing(tmp_path, monkeypatch) -> None:
    def fake_download(session, url, out):
        out.write_text(_csv("CreateDatetime", HUB_CALLS), encoding="utf-8")

    monkeypatch.setattr(download_data, "_download", fake_download)
    with pytest.raises(RuntimeError, match="not in the expected format"):
        download_data.ensure_raw(tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_failed_download_leaves_no_partial_file(tmp_path, monkeypatch) -> None:
    def broken_download(session, url, out):
        out.write_text("Id,Create")
        raise OSError("connection reset")

    monkeypatch.setattr(download_data, "_download", broken_download)
    with pytest.raises(OSError, match="connection reset"):
        download_data.ensure_raw(tmp_path)
    assert list(tmp_path.iterdir()) == []
