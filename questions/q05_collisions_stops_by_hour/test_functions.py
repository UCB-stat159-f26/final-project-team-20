"""Example test for this question's functions.

Pytest collects this file when you run ``pytest`` from the repository root.
The loader below imports this folder's ``functions.py`` under a unique module
name so the eight question folders do not shadow each other.
"""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pandas as pd

_PATH = Path(__file__).with_name("functions.py")
_SPEC = spec_from_file_location(f"functions_{_PATH.parent.name}", _PATH)
functions = module_from_spec(_SPEC)
assert _SPEC is not None and _SPEC.loader is not None
_SPEC.loader.exec_module(functions)


def test_count_rows_matches_known_length() -> None:
    frame = pd.DataFrame({"value": [1, 2, 3]})
    assert functions.count_rows(frame) == 3
