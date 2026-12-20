"""The studio's workshop (engine/extras) and builder (studio/builder.py): every feature there is - including ones
the studio builds for itself later - must draw (or sound) without errors, and the builder keeps only safe,
working, checked features."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

GRAPHIC = '''DESCRIBE = "a stopwatch graphic that counts down, for deadlines"
KIND = "stopwatch"
SFX = "click"


def draw(ctx, show, u):
    import math
    from engine import shows as SH
    SH.card(ctx, 500, 150, 600, 600, SH.PAPER, r=300)
    ctx.set_source_rgb(*SH.RED)
    ctx.set_line_width(24)
    ctx.arc(800, 450, 250, -math.pi / 2, -math.pi / 2 + 2 * math.pi * (1 - SH.ease(u)))
    ctx.stroke()
    SH.text(ctx, str(show.get("label") or "deadline")[:20], 800, 470, 60, SH.INK)
'''


def test_everything_in_the_workshop_and_engine_draws():
    import cairocffi as cairo
    import numpy as np
    from engine import extras, shows as SH, puppet as P, cartoon_spec  # noqa: F401
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, 320, 180)
    ctx = cairo.Context(surf)
    for k in SH.KINDS:
        ctx.save()
        SH.draw(ctx, {"kind": k, "value": "$1,000", "label": "test", "items": ["a", "b", "c"]}, 1, 0.7, 320, 180)
        ctx.restore()
    for name in P.POSES:
        st = P.State()
        st.pose = dict(P.POSES[name])
        P.draw(ctx, P.Design(), 160, 40, 0.25, 1.0, st)
    x = extras.load()
    for m in x["effects"].values():
        ctx.save()
        m.draw(ctx, 1.0, 0.5, 320, 180)
        ctx.restore()
    for m in x["sounds"].values():
        a = np.asarray(m.make(24000, np.random.default_rng(0)), dtype=np.float32)
        assert a.size and np.isfinite(a).all()


def test_builder_keeps_a_good_feature_and_refuses_unsafe_code(monkeypatch, tmp_path):
    from studio import builder, ai, doctor
    from engine import extras
    path = os.path.join(ROOT, "engine", "extras", "stopwatch.py")
    assert not os.path.exists(path)
    answers = iter([{"name": "stopwatch", "type": "graphic", "code": GRAPHIC, "demo": {"show": {"label": "Day 7"}}},
                    {"shows_the_idea": True, "looks_good": True}])
    monkeypatch.setattr(ai, "generate", lambda *a, **k: next(answers))
    monkeypatch.setattr(doctor, "verify", lambda: None)  # (the real one runs these tests again)
    try:
        feat, why = builder.attempt("a countdown stopwatch for deadlines", "")
        assert why is None and feat["name"] == "stopwatch" and os.path.exists(path)
        extras._cache = None
        assert "stopwatch" in extras.load()["graphics"]
    finally:
        if os.path.exists(path):
            os.remove(path)
        extras._cache = None
    bad = GRAPHIC.replace("import math", "import os\n    os.remove('x')")
    assert builder.safe("engine/extras/stopwatch.py", bad)
    assert builder.safe("engine/cartoon.py", GRAPHIC)  # never the core engine
    assert builder.safe("engine/extras/stopwatch.py", GRAPHIC.replace("from engine import shows as SH",
                                                                      "import urllib.request")) 
    # a picture that doesn't show the idea is not kept
    answers = iter([{"name": "stopwatch", "type": "graphic", "code": GRAPHIC, "demo": {}},
                    {"shows_the_idea": False, "looks_good": True, "notes": "it's a circle, not a stopwatch"}])
    try:
        feat, why = builder.attempt("a stopwatch", "")
        assert feat is None and "circle" in why and not os.path.exists(path)
    finally:
        if os.path.exists(path):
            os.remove(path)
        extras._cache = None


def test_builder_finds_a_feature_named_differently_inside(monkeypatch):
    from studio import builder, ai, doctor
    from engine import extras
    path = os.path.join(ROOT, "engine", "extras", "timer_widget.py")
    answers = iter([{"name": "timer_widget", "type": "effect", "code": GRAPHIC, "demo": {}},  # file says KIND stopwatch
                    {"shows_the_idea": True, "looks_good": True}])
    monkeypatch.setattr(ai, "generate", lambda *a, **k: next(answers))
    monkeypatch.setattr(doctor, "verify", lambda: None)
    try:
        feat, why = builder.attempt("a stopwatch", "")
        assert why is None and feat["name"] == "stopwatch" and feat["type"] == "graphic"
    finally:
        if os.path.exists(path):
            os.remove(path)
        extras._cache = None


def test_films_are_filed_into_playlists(monkeypatch, tmp_path):
    from studio import playlists, ai
    monkeypatch.setattr(playlists, "FILE", str(tmp_path / "playlists.json"))
    monkeypatch.setattr(ai, "generate", lambda *a, **k: {"playlist": "Solo founders"})
    calls = []
    def api(method, url, q, body):
        calls.append((url.rsplit("/", 1)[1], body))
        return {"id": f"PL{len(calls)}"} if url.endswith("playlists") else {}
    assert playlists.add("vid1", {"title": "Tony"}, api=api) == [playlists.ALL, "Solo founders"]
    assert playlists.add("vid1", {"title": "Tony"}, api=api) == [playlists.ALL, "Solo founders"]  # never twice
    assert [c[0] for c in calls] == ["playlists", "playlistItems", "playlists", "playlistItems"]
    assert playlists.add("vid2", {"title": "Ben"}, api=api)  # existing playlists are reused
    assert [c[0] for c in calls[4:]] == ["playlistItems", "playlistItems"]


def test_thumbnail_then_title_test_keeps_the_winner(monkeypatch, tmp_path):
    import datetime
    from studio import abtest
    monkeypatch.setattr(abtest, "TITLE_LESSONS", str(tmp_path / "t.json"))
    monkeypatch.setattr(abtest, "THUMB_LESSONS", str(tmp_path / "th.json"))
    acts = []
    monkeypatch.setattr(abtest, "other_thumb", lambda v, sb, st: ("http://x/thumbnail_2.jpg", "2"))
    monkeypatch.setattr(abtest, "set_thumb", lambda v, url: acts.append(("thumb", url)))
    monkeypatch.setattr(abtest, "set_title", lambda v, t: acts.append(("title", t)))
    monkeypatch.setattr(abtest, "alt_title", lambda v, sb: "He turned down $500K")
    numbers = {"A": (400, 3.0, 40.0), "B": (420, 4.5, 41.0)}
    def reach(tok, vid, s, e):
        return numbers["B"] if s >= datetime.date(2026, 12, 22) and e >= datetime.date(2026, 12, 28) else numbers["A"]
    monkeypatch.setattr(abtest, "reach", reach)
    v = {"slug": "typingmind", "title": "Tony Dinh: The 36-Hour Interface", "youtube_id": "Y", "published": "2026-12-18"}
    d = datetime.date(2026, 12, 18)
    lines = [abtest.step(v, None, {}, d + datetime.timedelta(days=i)) for i in range(0, 26)]
    lines = [x for x in lines if x]
    assert acts[0] == ("thumb", "http://x/thumbnail_2.jpg")           # thumbnail B on day 5
    assert v["test"]["results"]["thumbnail"]["verdict"] == "B" and v["thumb_option"] == "2"
    assert ("title", "He turned down $500K") in acts                    # then the title test
    assert v["test"]["stage"] == "done" and v["test"]["results"]["title"]["verdict"] in ("A", "B")
    assert json.load(open(tmp_path / "th.json"))  # a real lesson was written
    assert len(lines) == 4  # owner told: thumbnail started, its result, title started, its result


def test_clickbait_loses(monkeypatch, tmp_path):
    import datetime
    from studio import abtest
    monkeypatch.setattr(abtest, "THUMB_LESSONS", str(tmp_path / "th.json"))
    monkeypatch.setattr(abtest, "other_thumb", lambda v, sb, st: ("u", "2"))
    monkeypatch.setattr(abtest, "set_thumb", lambda v, url: None)
    monkeypatch.setattr(abtest, "reach", lambda tok, vid, s, e: (500, 6.0, 20.0) if s > datetime.date(2026, 12, 22)
                        else (500, 3.0, 40.0))  # twice the clicks, half the watching
    v = {"slug": "typingmind", "title": "T", "youtube_id": "Y", "published": "2026-12-18"}
    for i in range(0, 13):
        abtest.step(v, None, {}, datetime.date(2026, 12, 18) + datetime.timedelta(days=i))
    assert v["test"]["results"]["thumbnail"]["verdict"] == "A"


def test_reach_reports_are_read_into_daily_numbers(monkeypatch, tmp_path):
    from studio import reach
    monkeypatch.setattr(reach, "FILE", str(tmp_path / "reach.json"))
    csv_text = ("date,channel_id,video_id,video_thumbnail_impressions,video_thumbnail_impressions_ctr\n"
                "20261221,C,YNr,300,0.05\n20261221,C,YNr,100,0.01\n20261222,C,YNr,600,0.04\n")
    def fake(tok, url, raw=False):
        if url.endswith("/reportTypes"):
            return {"reportTypes": [{"id": "channel_basic_a2"}, {"id": "channel_reach_basic_a1"}]}
        if url.endswith("/jobs"):
            return {"jobs": [{"id": "J1", "reportTypeId": "channel_reach_basic_a1"}]}
        if url.endswith("/reports"):
            return {"reports": [{"id": "R1", "startTime": "2026-12-21", "downloadUrl": "http://d/1"}]}
        return csv_text.encode()
    monkeypatch.setattr(reach, "_get", fake)
    assert reach.update("tok") == 1 and reach.update("tok") == 0  # each daily file read once
    imp, ctr = reach.window("YNr", "2026-12-21", "2026-12-22")
    assert imp == 1000 and abs(ctr - 3.9) < 0.01  # (300*5% + 100*1% + 600*4%) / 1000 = 3.9%
