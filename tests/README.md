# Tests

Each question's tests live in that question's folder (`questions/qXX_*/test_functions.py`).

From the repository root, `pytest` (or `make test`) runs all of them. `pytest.ini` adds the repo root to `pythonpath` so tests can import `src`.
