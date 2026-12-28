"""28 Dec 2026: takes 3 semitones apart in one film, and half of the day's recordings spent on it."""
import os
import shutil
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from studio import doc_voice as V  # noqa: E402


def _voice(hz, sec=4):
    t = np.arange(int(sec * V.SR)) / V.SR
    return sum(np.sin(2 * np.pi * hz * k * t) / k for k in range(1, 12)) * .1


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="no ffmpeg")
def test_a_low_take_is_brought_back_without_changing_its_length():
    x = _voice(116)
    y = V.steady(x, V.pitch(x), V.NARRATOR_HZ)
    if y is x:
        pytest.skip("this ffmpeg has no rubberband")
    assert len(y) == len(x) and 126 < V.pitch(y) < 136
    z = _voice(136)
    assert V.steady(z, 136, V.NARRATOR_HZ) is z  # a good take stays as it was recorded


def test_without_the_tool_the_take_stays_as_it_is(monkeypatch):
    monkeypatch.setattr(V.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError("ffmpeg")))
    x = _voice(116, 1)
    assert V.steady(x, 116, V.NARRATOR_HZ) is x
