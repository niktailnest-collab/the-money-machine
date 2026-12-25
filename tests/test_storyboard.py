"""Every storyboard must pass the quality gate, and the gate must catch common mistakes."""
import copy
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import storyboard as SB  # noqa: E402


EXAMPLE = os.path.join(ROOT, "studio", "examples", "storyboard_format_example.json")


def all_storyboards():
    """Live episodes, plus the format example (so the gate is always tested even with no episode in progress)."""
    return sorted(glob.glob(os.path.join(ROOT, "episodes", "*", "storyboard.json"))) + [EXAMPLE]


def still_writing():
    """Films whose script is still being written (or that were stopped): their storyboard is a working draft whose
    problems the studio itself sends back for rewriting, so it isn't held to the finished-film gate."""
    import json
    try:
        st = json.load(open(os.path.join(ROOT, "data", "state.json")))
    except (OSError, ValueError):
        return set()
    return {k for k, v in st.get("videos", {}).items()
            if v.get("step") in ("research", "write", "draft", "judge", "stopped", "waiting_retry")
            and v.get("retry_step", v.get("step")) in ("research", "write", "draft", "judge", "stopped")}


def test_every_storyboard_passes():
    skip = still_writing()
    for p in all_storyboards():
        if os.path.basename(os.path.dirname(p)) in skip:
            continue
        sb = SB.load(p)
        draft = any(c.get("cast") and not c.get("face") for c in sb["chars"].values())  # still waiting for casting
        assert SB.check(sb, draft=draft) == [], p


def test_gate_catches_mistakes():
    sb = next(s for s in map(SB.load, all_storyboards()) if s.get("style") != "documentary")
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


def test_variety_gate_blocks_a_copy(monkeypatch):
    from studio import variety
    sb = copy.deepcopy(SB.load(EXAMPLE))
    fake = {"videos": [{"slug": "earlier", "kind": "long", "title": "x", "recipe": dict(sb["recipe"]), "results": {}}]}
    monkeypatch.setattr(variety, "load_ledger", lambda: fake)
    sb["slug"] = "a-new-video"
    assert any("too close" in p for p in SB.check(sb))
    sb["recipe"] = variety.choose(fake, seed=1)
    assert not any("too close" in p for p in SB.check(sb))
