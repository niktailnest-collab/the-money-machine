"""Explainer graphics (engine/shows.py): every kind draws, the planner's graphics are checked, scenes show them."""
import cairocffi as cairo

from engine import shows as SH
from studio import screenwriter as S


def test_every_kind_and_icon_draws():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 480, 270)
    ctx = cairo.Context(surf)
    samples = [{"kind": "chart_up", "value": "$22,000", "label": "sales"}, {"kind": "chart_down", "value": "40%"},
               {"kind": "counter", "value": "$1,000", "label": "first month"},
               {"kind": "timeline", "items": ["2019 a", "2021 b"]}, {"kind": "versus", "items": ["a", "b"]},
               {"kind": "steps", "items": ["a", "b", "c"]}, {"kind": "app"}, {"kind": "map", "items": ["x", "y"]}]
    samples += [{"kind": "icon", "value": i, "label": "x"} for i in SH.ICONS]
    for s in samples:
        for k, u in ((0, 0), (0.5, 0.2), (1, 1), (3, 2)):
            ctx.save()
            SH.draw(ctx, s, k, u, 480, 270)
            ctx.restore()
    assert set(SH.SFX) >= set(SH.KINDS)


def test_planner_graphics_are_checked():
    by_id = {"A1": {"line": "He made $22,000 in 7 days."}, "A2": {"line": "Then it broke."},
             "A3": {"line": "So he sold it."}}
    raw = {"A1": {"kind": "counter", "value": "$22,000", "label": "in 7 days"},
           "A2": {"kind": "chart_up", "value": "$90,000"},       # a number the line doesn't say
           "A3": {"kind": "icon", "value": "unicorn"}}           # not an icon we draw
    out = S.clean_shows(raw, ["A1", "A2", "A3"], by_id)
    assert list(out) == ["A1"]
    out = S.clean_shows({"A2": {"kind": "icon", "value": "bug", "label": "It broke"},
                         "A3": {"kind": "timeline", "items": ["one"]}}, ["A2", "A3"], by_id)
    assert list(out) == ["A2"]  # a one-step timeline is no timeline


def test_scene_shows_graphic_and_sound():
    from engine import cartoon as C
    import inspect
    assert "shows" in C.clean_scene({"shows": {"A1": {"kind": "icon", "value": "bug"}, "A2": {"kind": "nope"}}})
    sc = C.clean_scene({"shows": {"A1": {"kind": "icon", "value": "bug"}, "A2": {"kind": "nope"}}})
    assert list(sc["shows"]) == ["A1"]
    assert "events" in dict(inspect.getmembers(C.Scene))


def test_short_story_script_is_checked():
    import json
    from studio import short_plan as SP
    sb = json.load(open("episodes/typingmind/storyboard.json"))
    ok = {"hook": "He built an app in one day", "end": "Full story on our channel",
          "scenes": [{"set": "d01", "who": {"tony": "desk"}, "lines": [
              {"spk": "narr", "line": "In March 2023, Tony Dinh built a chat app in about one day, on his own. " * 2},
              {"spk": "narr", "line": "Within a week, it made $22,000, and people started to notice him. " * 2},
              {"spk": "tony", "line": "I did not expect this at all, honestly, not even close.", "mood": "surprised"},
              {"spk": "narr", "line": "So how did a weekend project grow into a real business with real customers?"}]}]}
    short = SP.clean_story(sb, ok)
    assert short and [l["id"] for l in short["lines"]] == ["S01", "S02", "S03", "S04"]
    assert "tony" in short["beats"][0]["scene"]["who"]
    bad = json.loads(json.dumps(ok))
    bad["scenes"][0]["lines"][1]["line"] = "Within a week, it made $990,000. " * 4  # a number the film never says
    assert SP.clean_story(sb, bad) is None
    bad = json.loads(json.dumps(ok))
    bad["scenes"][0]["set"] = "zz9"  # not one of the film's sets
    assert SP.clean_story(sb, bad) is None


def test_own_short_falls_back_without_voices(tmp_path):
    from studio import trailer
    assert trailer.build_story("typingmind", str(tmp_path), kdir=str(tmp_path)) is None


def test_shorts_learn_from_their_results(tmp_path, monkeypatch):
    import json, os
    from studio import analytics as A, ai, short_plan as SP
    os.makedirs(tmp_path / "data" / "timelines")
    json.dump({"hook": "He built an app", "total": 40, "lines": [
        {"id": "S01", "t0": 0.7, "t1": 5, "spk": "narr", "sub": "In 2021, Tony quit.", "show": "counter"},
        {"id": "S02", "t0": 5.3, "t1": 9, "spk": "tony", "sub": "I want something new."}]},
        open(tmp_path / "data" / "timelines" / "x-trailer.json", "w"))
    monkeypatch.setattr(A, "ROOT", str(tmp_path))
    monkeypatch.setattr(A, "LESSONS_S", str(tmp_path / "data" / "short_lessons.json"))
    led = {"videos": [{"slug": "x-trailer", "kind": "short", "title": "t", "results": {
        "views": 900, "avg_view_pct": 71, "subs_per_1k": 2, "retention": [[0.0, 1.0], [0.1, 0.8], [0.25, 0.55]]}}]}
    seen = []
    monkeypatch.setattr(ai, "generate", lambda p, **k: (seen.append(p), {"lessons": ["Open on the number."]})[1])
    assert A.short_lessons(led) == ["Open on the number."]
    assert "still watching" in seen[0] and "In 2021, Tony quit." in seen[0]
    assert json.load(open(tmp_path / "data" / "short_lessons.json")) == ["Open on the number."]


def test_upload_insists_on_the_ai_label(monkeypatch):
    import pytest
    from studio import zapier as Z
    calls = []
    monkeypatch.setattr(Z, "youtube_api", lambda *a, **k: calls.append(a) or {})
    monkeypatch.setattr(Z, "youtube_read", lambda url: {"items": [{"status": {"privacyStatus": "private"}}]})
    with pytest.raises(RuntimeError):
        Z._label("v1", "t", "d", ["a"], "private", "2026-12-26T14:00:00Z")
    assert calls[-1][2] == {"part": "status"} and calls[-1][3]["status"]["containsSyntheticMedia"] is True
    monkeypatch.setattr(Z, "youtube_read", lambda url: {"items": [{"status": {"containsSyntheticMedia": True}}]})
    Z._label("v1", "t", "d", ["a"], "private", "2026-12-26T14:00:00Z")
