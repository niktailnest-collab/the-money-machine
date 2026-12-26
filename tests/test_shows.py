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


def test_upload_sends_the_ai_label_on_its_own(monkeypatch):
    from studio import youtube as Z
    calls = []
    monkeypatch.setattr(Z, "api", lambda *a, **k: calls.append(a) or {})
    Z._label("v1", "t", "d", ["a"], "private", "2026-12-26T14:00:00Z")  # (never fails on a read-back)
    assert calls[-1][2] == {"part": "status"} and calls[-1][3]["status"]["containsSyntheticMedia"] is True
    assert calls[-1][3]["status"]["publishAt"] == "2026-12-26T14:00:00Z"


def test_style_trials_are_bounded_and_undo_themselves(tmp_path, monkeypatch):
    import json
    from engine import style
    monkeypatch.setattr(style, "ROOT", str(tmp_path))
    (tmp_path / "data").mkdir()
    rule = {"id": "R9", "area": "style", "status": "trial", "knobs": {"camera_secs": 1.0, "nonsense": 5, "cut_whoosh": 0.3}}
    json.dump({"rules": [rule]}, open(tmp_path / "data" / "playbook.json", "w"))
    s = style.load()
    assert s["camera_secs"] == style.BOUNDS["camera_secs"][0] and s["cut_whoosh"] == 0.3 and "nonsense" not in s
    rule["status"] = "dropped"  # our results didn't improve: back to the approved settings
    json.dump({"rules": [rule]}, open(tmp_path / "data" / "playbook.json", "w"))
    assert style.load() == style.DEFAULTS


def test_watcher_keeps_only_sane_numbers():
    from studio import watcher
    n = watcher.clean({"camera_changes_per_min": "12", "sfx_per_min": 900, "camera_moves_share": 2,
                       "shot_sizes": {"wide": 1, "medium": 1, "close": 2}, "standout": "fast cuts on numbers"})
    assert n["camera_changes_per_min"] == 12 and n["sfx_per_min"] == 60 and n["camera_moves_share"] == 1.0
    assert n["shot_sizes"]["close"] == 0.5
    assert watcher.clean({"standout": "x"}) is None  # no numbers: not a production note


def test_more_free_ai_services_join_the_chain(monkeypatch):
    from studio import ai
    tried = []
    for k in ("NVIDIA_API_KEY", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID", "COHERE_API_KEY", "GROQ_API_KEY"):
        monkeypatch.setenv(k, "x")
    for k in ("GEMINI_API_KEY", "MISTRAL_API_KEY", "OPENROUTER_API_KEY", "LOCAL_LLM_URL", "GITHUB_MODELS_ON"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(ai, "models", lambda k: {"groq": ["g1"], "nvidia": ["n1"], "cloudflare": ["c1"],
                                                 "cohere": ["co1"]}.get(k, []))
    def fake(url, key, model, *a, **kw):
        tried.append(model)
        raise KeyError("busy")
    monkeypatch.setattr(ai, "_openai_style", fake)
    monkeypatch.setattr(ai, "_spent", set())
    for job, first in (("bulk", "n1"), (None, "g1")):
        tried.clear()
        try:
            ai.generate("hi", retries=0, job=job)
        except Exception:
            pass
        assert tried[0] == first and {"n1", "c1", "co1", "g1"} <= set(tried), tried


def test_story_search_follows_the_weekly_brief(monkeypatch, tmp_path):
    from studio import research, trends, search, ai
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(research, "ROOT", str(tmp_path))  # (never touches the real data/topics.json)
    monkeypatch.setattr(trends, "notes", lambda k: {"brief": "Teen-run AI agents are rising.",
                                                    "searches": "AI agent startup founder 2026|vibe coded app revenue",
                                                    "topics": ""}.get(k, ""))
    asked, prompts = [], []
    monkeypatch.setattr(search, "search", lambda q, n: asked.append(q) or [])
    for name in ("hn", "hn_authors", "hn_by", "links", "read", "sitemap", "wiki", "yt_transcript"):
        monkeypatch.setattr(search, name, lambda *a, **k: [])  # (no real network in tests)
    monkeypatch.setattr(research.time, "sleep", lambda s: None)
    monkeypatch.setattr(ai, "generate", lambda p, **k: prompts.append(p) or {"topics": []})
    try:
        research.topics()
    except Exception:
        pass
    assert asked[:2] == ["AI agent startup founder 2026", "vibe coded app revenue"]
    assert not prompts or ("Teen-run AI agents are rising." in prompts[0] and "Gen Z" not in prompts[0])


def test_learned_style_is_really_used_in_films_and_shorts(monkeypatch, tmp_path):
    """End to end: a style trial in the playbook changes the camera of the next film AND its Short, is frozen in the
    storyboard, and an older trial value can't leak into a film written before it."""
    import json
    from engine import style, cartoon
    sb = json.load(open("episodes/typingmind/storyboard.json"))
    beat = dict(sb["beats"][1], t0=0.0, t1=30.0, lines=[(sb["beats"][1]["lines"][0], 0.0, 30.0)])
    def shots(knobs):
        s = dict(sb, style_knobs=knobs)
        return len(cartoon.Scene(s, beat, None, {})._direct())
    slow, fast = shots(dict(style.DEFAULTS, camera_secs=6.0)), shots(dict(style.DEFAULTS, camera_secs=2.5))
    assert fast > slow  # a faster-camera trial really makes more camera changes
    monkeypatch.setattr(style, "ROOT", str(tmp_path))
    (tmp_path / "data").mkdir()
    json.dump({"rules": [{"id": "R1", "area": "style", "status": "trial", "knobs": {"sfx_level": 0.95}}]},
              open(tmp_path / "data" / "playbook.json", "w"))
    assert style.load()["sfx_level"] == 0.95  # what the next script freezes
    assert style.of({"style_knobs": style.DEFAULTS})["sfx_level"] == style.DEFAULTS["sfx_level"]  # older film keeps its own


def test_short_rules_are_judged_by_shorts(monkeypatch):
    from studio import strategist, variety
    monkeypatch.setattr(variety, "load_ledger", lambda: {"videos": [
        {"slug": "a", "kind": "film", "youtube_id": "x", "playbook_rules": ["R1"], "results": {"views": 10}},
        {"slug": "a-trailer", "kind": "short", "youtube_id": "y", "playbook_rules": ["R1", "R2"],
         "results": {"views": 900, "avg_view_pct": 71, "subs_per_1k": 2}}]})
    res = strategist.our_results()
    assert {r["kind"] for r in res} == {"film", "short"} and res[-1]["rules_tried"] == ["R1", "R2"]


def test_rules_must_be_doable_by_the_engine(monkeypatch):
    from studio import strategist as S, ai
    monkeypatch.setattr(S, "story_look", lambda: False)  # (the cartoon engine's own features)
    assert "versus" in S.capabilities() and "facepalm" in S.capabilities()
    pb = {"rules": [{"id": "R7", "area": "script", "rule": "pull the AI from a drawer", "status": "trial", "tried_in": []},
                    {"id": "R8", "area": "script", "rule": "animated receipt for money", "status": "trial", "tried_in": []},
                    {"id": "R1", "area": "hook", "rule": "old", "status": "kept", "tried_in": ["a"]}]}
    monkeypatch.setattr(ai, "generate", lambda p, **k: {"rules": [
        {"id": "R7", "verdict": "fits", "rule": "a drawer opens", "uses": ["drawer", "open"]},  # no drawer: caught
        {"id": "R8", "verdict": "fits", "rule": "show money with a counter graphic", "uses": ["counter", "chime"]}]})
    pb = S.fit(pb)
    r7, r8 = pb["rules"][0], pb["rules"][1]
    assert r7["status"] == "needs_build" and pb["needs_build"][0]["id"] == "R7" and "drawer" in pb["needs_build"][0]["needs"]
    assert r8["rule"] == "show money with a counter graphic" and r8["was"] == "animated receipt for money"
    assert "R7" not in S.shown_ids.__wrapped__(pb) if hasattr(S.shown_ids, "__wrapped__") else True
    assert all(x["id"] != "R7" for x in S.shown(pb, "writer"))  # never sent to the writer
