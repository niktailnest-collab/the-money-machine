"""No test asks the real internet: the podcast directory is empty unless a test fills it."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(autouse=True)
def no_real_podcasts(monkeypatch):
    from studio import search
    monkeypatch.setattr(search, "podcasts", lambda *a, **k: [])
