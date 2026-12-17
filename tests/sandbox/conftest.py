import os
import socket
import sys
import urllib.request

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fakeworld import FakeWorld  # noqa: E402


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """The sandbox never reaches the internet: any attempt fails the test loudly."""
    def refuse(*a, **k):
        raise AssertionError(f"sandbox: network access attempted {a[:1]}")
    monkeypatch.setattr(urllib.request, "urlopen", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)


@pytest.fixture
def world(tmp_path, monkeypatch):
    return FakeWorld(tmp_path / "repo", monkeypatch)


@pytest.fixture
def make_world(tmp_path, monkeypatch):
    def make(**kw):
        return FakeWorld(tmp_path / "repo", monkeypatch, **kw)
    return make
