"""Every storyboard must pass the quality gate, and the gate must catch common mistakes."""
import copy
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import storyboard as SB  # noqa: E402


def all_storyboards():
    return sorted(glob.glob(os.path.join(ROOT, "episodes", "*", "storyboard.json")))


def test_every_storyboard_passes():
    assert all_storyboards(), "no storyboards found"
    for p in all_storyboards():
        sb = SB.load(p)
        draft = any(c.get("cast") and not c.get("face") for c in sb["chars"].values())  # still waiting for casting
        assert SB.check(sb, draft=draft) == [], p


def test_gate_catches_mistakes():
    sb = SB.load(all_storyboards()[0])
    bad = copy.deepcopy(sb)
    bad["lines"][0]["text"] = "It made 22,000 dollars. You can copy this."
    bad["lines"][1]["talk"] = "zz"
    bad["beats"][0]["shots"] = ["nope"]
    problems = " | ".join(SB.check(bad))
    assert "digits" in problems
    assert "tone rule" in problems
    assert "'zz'" in problems
    assert "'nope'" in problems


def test_prompt_fills_in_characters():
    sb = SB.load(all_storyboards()[0])
    for sid in sb["shots"]:
        assert "{" not in SB.prompt(sb, sid)


def test_variety_gate_blocks_a_copy():
    from studio import variety
    made = {v["slug"] for v in variety.load_ledger()["videos"]}
    sb = copy.deepcopy(SB.load(next(p for p in all_storyboards() if os.path.basename(os.path.dirname(p)) in made)))
    sb["slug"] = "a-new-video"
    assert any("too close" in p for p in SB.check(sb))
    sb["recipe"] = variety.choose(variety.load_ledger(), seed=1)
    assert not any("too close" in p for p in SB.check(sb))
