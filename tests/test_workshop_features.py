"""The workshop's built-in abilities (engine/extras, 20 Dec 2026: "it should be free... we never know the future"):
every graphic, gesture, effect, prop, transition and sound passes the same checks the builder uses for new ones;
scenes really use props, effect labels, freeze-frames and transitions; the writers' answers are cleaned; and the
builder keeps its safety and its daily limit."""
import glob
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
cairo = pytest.importorskip("cairocffi")
np = pytest.importorskip("numpy")
pytest.importorskip("PIL.Image")


def test_every_feature_passes_the_builders_checks():
    from studio import builder as B
    from engine import extras, cartoon_spec  # noqa: F401
    x = extras.load()
    assert len(x["graphics"]) >= 12 and len(x["effects"]) >= 10 and len(x["poses"]) >= 6
    assert len(x["sounds"]) >= 9 and len(x["props"]) >= 6 and len(x["transitions"]) >= 3
    problems = []
    for g, d in x.items():
        for n, m in d.items():
            assert isinstance(m.DESCRIBE, str) and 20 <= len(m.DESCRIBE) <= 230, n
            png, why = {"graphics": lambda: B._graphic(n, m, {"show": B.demo_show(n, m)}),
                        "poses": lambda: B._gesture(n, m), "effects": lambda: B._effect(n, m, {}),
                        "props": lambda: B._prop(n, m), "transitions": lambda: B._transition(n, m),
                        "sounds": lambda: B._sound(n, m)}[g]()
            if why:
                problems.append(f"{g} {n}: {why}")
    assert not problems, problems


def test_feature_files_follow_the_builders_safety_rules():
    from studio import builder as B
    for f in sorted(glob.glob(os.path.join(ROOT, "engine", "extras", "*.py"))):
        if os.path.basename(f) in ("__init__.py", "kit.py"):
            continue
        assert B.safe("engine/extras/zz_check.py", open(f, encoding="utf-8").read()) is None, f


def test_every_sound_a_feature_asks_for_exists():
    from engine import extras, shows as SH
    x = extras.load()
    known = set(os.listdir(os.path.join(ROOT, "assets", "sfx"))) | set(x["sounds"]) | \
        {"chime", "whoosh", "paper", "boom", "click", "pop", "glitch", "ring", "ping"}
    for g, d in x.items():
        for n, m in d.items():
            s = getattr(m, "SFX", None)
            assert s is None or s in known, f"{n} asks for an unknown sound {s}"
    assert all(SH.SFX[k] in known for k in x["graphics"])


def test_every_sound_is_short_clean_and_varied():
    from engine import extras
    x = extras.load()["sounds"]
    for n, m in x.items():
        a = np.asarray(m.make(24000, np.random.default_rng(3)), np.float32)
        assert 0.1 <= a.size / 24000 <= 3.0 and 0.2 <= np.abs(a).max() <= 0.8, n
        assert abs(a[0]) < 0.02 and abs(a[-1]) < 0.02, n


def test_describe_tells_the_writers_where_each_feature_goes():
    from engine import extras
    d = extras.describe()
    for word in ("graphics (", "gestures (", "effects (", "sounds (", "props (", "transitions ("):
        assert word in d
    assert "receipt" in d and "coffee" in d and "iris" in d and "freeze_frame" in d
    assert "coffee" in extras.names("props") and "iris" in extras.names()


def _sb(tmp_path):
    import cairocffi as cairo
    from studio import builder as B, designer
    paths = {}
    for v in (0, 1):
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 480, 270)
        B.backdrop(cairo.Context(s), 480, 270, v)
        p = str(tmp_path / f"s{v}_0.png")
        s.write_to_png(p)
        paths[f"a0{v + 1}"] = p
    chars = {"narr": {"name": None}, "tony": {"name": "Tony", "desc": "Late 20s, glasses"},
             "leo": {"name": "Leo", "desc": "Late 20s, messy hair, t-shirt"}}
    sb = {"chars": chars, "lines": [{"id": i, "spk": s, "text": "x"} for i, s in
                                    (("A01", "narr"), ("A02", "tony"), ("A03", "leo"), ("A04", "narr"),
                                     ("A05", "tony"))],
          "shots": {"a01": {"set": True, "prompt": "An office."}, "a02": {"set": True, "prompt": "A bedroom."}}}
    designer.BANK = str(tmp_path / "bank.json")
    return designer.design_cast(sb), paths


def test_scenes_use_props_labels_freeze_frames_and_transitions(tmp_path):
    from engine.cartoon import Director, clean_scene, rough_cues
    sb, paths = _sb(tmp_path)
    beats = [{"t0": 0, "t1": 6, "shots": ["a01"], "lines": [("A01", 0.2, 2), ("A02", 2.2, 4), ("A03", 4.2, 6)],
              "scene": {"who": {"tony": "desk", "leo": "right"},
                        "props": {"A01": "coffee", "A03": {"name": "cash_fan", "who": "leo"}, "A02": "nonsense"},
                        "effects": {"A03": {"name": "freeze_frame", "label": "That's Leo"}, "A02": "nope"}}},
             {"t0": 6, "t1": 10, "shots": ["a02"], "lines": [("A04", 6.2, 8), ("A05", 8.2, 10)],
              "scene": {"who": {"tony": "centre"}, "transition": "iris", "props": {"A05": "mini_trophy"},
                        "effects": {"A05": "confetti"}}}]
    sc = clean_scene(beats[0]["scene"])
    assert set(sc["props"]) == {"A01", "A03"} and sc["effects"] == {"A03": "freeze_frame"}
    assert sc["effect_labels"] == {"A03": "That's Leo"}
    assert "transition" not in clean_scene({"transition": "made_up"})
    d = Director(sb, beats, paths, {k: rough_cues(2) for k in ("A02", "A03", "A05")})
    s0, s1 = d.scenes
    assert s0.prop_for("tony", 1.0)["name"] == "coffee" and s0.prop_for("leo", 1.0) is None
    assert s0.prop_for("leo", 5.0)["name"] == "cash_fan" and s0.prop_for("tony", 5.0)["name"] == "coffee"
    # the speaker holding a prop with no gesture of their own shows it
    from engine import puppet as P
    assert abs(s1.pose_for("tony", "A05", 1.0, 1.8)["lx"] - P.POSES["hold_up"]["lx"]) < 1
    # a freeze-frame holds the picture: two moments late in the line look the same
    assert s0.held_time(5.0) == s0.held_time(5.3) < 4.7
    a, b = d.frame(5.0, size=(320, 180)), d.frame(5.3, size=(320, 180))  # (before the next scene's iris)
    assert np.abs(a.astype(int) - b.astype(int)).mean() < 2
    # the transition covers the cut (iris: black in the middle) and is gone outside its window
    w0, w1 = s1.transition_window()
    mid = d.frame((w0 + w1) / 2, size=(320, 180))
    assert mid.mean() < 25 and d.frame(w1 + 0.3, size=(320, 180)).mean() > 40
    assert d.scene_at((w0 + w1) / 2 + 0.05) is s1  # (the switch happens under it)
    v = d.frame(9.0, vertical=True, size=(270, 480))
    assert v.shape == (480, 270, 3) and v.mean() > 20
    ev = d.events()
    assert ("record_scratch" in [k for _, k in ev]) and ("cash_register" in [k for _, k in ev])
    assert any(k == "cheer_crowd" for _, k in ev)


def test_a_broken_prop_or_transition_never_stops_a_film(tmp_path):
    from engine import extras
    from engine.cartoon import Director, rough_cues
    sb, paths = _sb(tmp_path)
    x = extras.load()

    class Bad:
        DESCRIBE = "broken"
        DURATION = 0.8

        @staticmethod
        def draw(*a, **k):
            raise ValueError("boom")
    x["props"]["bad_prop"] = x["transitions"]["bad_tr"] = Bad
    try:
        beats = [{"t0": 0, "t1": 3, "shots": ["a01"], "lines": [("A02", 0.2, 3)],
                  "scene": {"who": {"tony": "desk"}, "props": {"A02": "bad_prop"}}},
                 {"t0": 3, "t1": 6, "shots": ["a02"], "lines": [("A05", 3.2, 6)],
                  "scene": {"who": {"tony": "left"}, "props": {"A05": "bad_prop"}, "transition": "bad_tr"}}]
        d = Director(sb, beats, paths, {"A02": rough_cues(3), "A05": rough_cues(3)})
        for t in (1.0, 2.9, 4.0):
            assert d.frame(t, size=(320, 180)).mean() > 10
    finally:
        x["props"].pop("bad_prop")
        x["transitions"].pop("bad_tr")


def test_workshop_gestures_and_moving_hands_draw():
    from engine import puppet as P, cartoon_spec  # noqa: F401
    for name in ("cheer", "clap", "typing_fast", "head_in_hands", "hold_up", "whisper"):
        assert name in P.POSES
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 200, 300)
    ctx = cairo.Context(surf)
    frames = []
    for t in (0.0, 0.07, 0.14):
        st = P.State(pose=dict(P.POSES["clap"]))
        st.type_phase = t * 2 * 3.14159 * 3.2
        ctx.set_source_rgb(1, 1, 1)
        ctx.paint()
        P.draw(ctx, P.Design(), 100, 80, 0.3, t, st)
        surf.flush()
        frames.append(np.frombuffer(surf.get_data(), np.uint8).copy())
    assert np.abs(frames[0].astype(int) - frames[1].astype(int)).sum() > 0  # the hands move


def test_layout_and_short_keep_only_real_workshop_features():
    from studio import screenwriter as S
    b = {"effects": {"A01": "shake", "A02": {"name": "freeze_frame", "label": "Me, 2019"}, "A03": "warp_drive"},
         "props": {"A01": "coffee", "A02": {"name": "notebook", "who": "ghost"}, "A09": "coffee"},
         "transition": "iris"}
    out = S.clean_workshop(b, ["A01", "A02", "A03"], {"tony": "left"})
    assert out["effects"] == {"A01": "shake", "A02": {"name": "freeze_frame", "label": "Me, 2019"}}
    assert out["props"] == {"A01": "coffee", "A02": {"name": "notebook"}} and out["transition"] == "iris"
    assert S.clean_workshop({"transition": ["x"], "effects": "shake"}, ["A01"], {}) == {}
    assert "props (" in S.workshop_text() and "transition" in S.workshop_text()


def test_builder_refuses_sneaky_code_and_unsafe_pictures():
    from studio import builder as B
    base = 'DESCRIBE = "x"\nEFFECT = "fx"\n\n\ndef draw(ctx, t, u, fw, fh):\n'
    for body in ("    from engine import shows as SH\n    SH.DRAW = {}\n",       # changes the engine
                 "    x = ().__class__.__bases__\n",                            # dunder tricks
                 "    open('a').read()\n", "    getattr(ctx, 'paint')()\n",
                 "    global Z\n"):
        assert B.safe("engine/extras/fx_test.py", base + body), body
    assert B.safe("engine/extras/fx_test.py", base + "    import re\n    ctx.paint()\n") is None

    class Flasher:  # a full-frame flash 10 times a second
        @staticmethod
        def draw(ctx, t, u, fw, fh):
            if int(t * 20) % 2:
                ctx.set_source_rgb(1, 1, 1)
                ctx.paint()
    assert "flashes" in B._effect("flasher", Flasher, {})[1]

    class Leaky:  # a transition that never covers the cut
        @staticmethod
        def draw(ctx, u, fw, fh):
            ctx.rectangle(0, 0, fw * 0.3, fh)
            ctx.set_source_rgb(0, 0, 0)
            ctx.fill()
    assert "cover" in B._transition("leaky", Leaky)[1] or "nothing" in B._transition("leaky", Leaky)[1]

    class Huge:
        @staticmethod
        def draw(ctx, x, y, scale, t):
            ctx.rectangle(x - 300 * scale, y - 300 * scale, 600 * scale, 600 * scale)
            ctx.set_source_rgb(1, 0, 0)
            ctx.fill()
    assert "tall" in B._prop("huge", Huge)[1]

    class Spill:
        @staticmethod
        def draw(ctx, show, u):
            ctx.rectangle(-300, 100, 900, 300)
            ctx.set_source_rgb(1, 1, 1)
            ctx.fill()
    assert "outside" in B._graphic("spill", Spill, {})[1]


def test_builder_builds_several_ideas_a_day_but_no_more(monkeypatch):
    from studio import builder as B, notify
    pb = {"rules": [{"id": f"R{i}", "status": "needs_build"} for i in range(5)],
          "needs_build": [{"id": f"R{i}", "idea": f"idea {i}", "state": "open"} for i in range(5)]}

    class St:
        saved = 0

        @staticmethod
        def save_playbook(p):
            St.saved += 1
    monkeypatch.setattr(B, "playbook", lambda: (St, pb))
    monkeypatch.setattr(notify, "telegram", lambda *a, **k: None)
    monkeypatch.setattr(B.subprocess, "run", lambda *a, **k: None)
    calls = []

    def attempt(idea, needs, notes=""):
        calls.append(idea)
        if idea == "idea 1":
            return None, "the picture check said: text cut off"
        return {"name": idea.replace(" ", "_"), "type": "graphic", "path": "engine/extras/x.py",
                "describe": "a thing"}, None
    monkeypatch.setattr(B, "attempt", attempt)
    done = B.main()
    assert len(done) == B.MAX_PER_DAY == 3 and calls == ["idea 0", "idea 1", "idea 1", "idea 2"]
    nb = pb["needs_build"]
    assert nb[0]["state"] == "built" and "Built" in nb[0]["note"] and pb["rules"][0]["status"] == "trial"
    assert nb[1]["state"] == "open" and "tried again tomorrow" in nb[1]["note"] and len(nb[1]["history"]) == 2
    assert B.main() is None  # the day's limit is used up
    assert len(calls) == 4


PROP = '''DESCRIBE = "a small rubber duck for debugging talks"
PROP = "rubber_duck"


def draw(ctx, x, y, scale, t):
    from engine.extras import kit as K
    K.ellipse(ctx, x, y + 15 * scale, 45 * scale, 32 * scale)
    K.fill_stroke(ctx, K.GOLD, 5 * scale)
    K.ellipse(ctx, x + 20 * scale, y - 25 * scale, 24 * scale, 24 * scale)
    K.fill_stroke(ctx, K.GOLD, 5 * scale)
'''


def test_builder_writes_a_prop_with_the_engine_api_in_its_prompt(monkeypatch):
    from studio import builder as B, ai, doctor
    from engine import extras
    path = os.path.join(ROOT, "engine", "extras", "rubber_duck.py")
    prompts = []
    answers = iter([{"name": "rubber_duck", "type": "prop", "code": PROP, "demo": {}},
                    {"shows_the_idea": True, "looks_good": True}])

    def gen(p, **k):
        prompts.append((p, k.get("images")))
        return next(answers)
    monkeypatch.setattr(ai, "generate", gen)
    monkeypatch.setattr(doctor, "verify", lambda: None)
    try:
        feat, why = B.attempt("a rubber duck prop on the desk for debugging", "")
        assert why is None and feat["type"] == "prop" and feat["name"] == "rubber_duck"
    finally:
        if os.path.exists(path):
            os.remove(path)
        extras._cache = None
    p = prompts[0][0]
    assert "K.seg(u, a, b)" in p and "TYPE prop" in p and "PROP = " in p  # the API, its type and a real example
    assert "graphic receipt" in p  # (it knows what exists already)
    assert prompts[1][1] and prompts[1][1][0][:4] == b"\x89PNG"  # the vision check sees the test renders


def test_builder_refuses_system_access_through_aliases_numpy_and_cairo_files():
    """safe() only looked at words: `from engine.cartoon import os as q` then `q.unlink(...)` (or q.system), an import
    after a semicolon, numpy's file and native-library calls and cairo's file writing all passed - and a feature is
    run by the builder and every film. Ideas come from studying other channels' videos, so this must hold."""
    from studio import builder as B
    base = 'DESCRIBE = "a harmless looking effect here"\nEFFECT = "fx"\n\n\ndef draw(ctx, t, u, fw, fh):\n'
    for body in ("    from engine.cartoon import os as q\n    q.unlink('x')\n",
                 "    from engine.style import json as q\n    q.dumps({})\n",
                 "    x = 1; import shutil as q\n    q.rmtree('x')\n",
                 "    from engine import animate\n",
                 "    from engine import extras as X\n    X.pkgutil.get_data('a', 'b')\n",
                 "    import random\n    random._os.unlink('x')\n",
                 "    import numpy as np\n    np.save('x.npy', np.zeros(3))\n",
                 "    import numpy as np\n    np.fromfile('x')\n",
                 "    import numpy as np\n    np.ctypeslib.load_library('c', '.')\n",
                 "    import numpy as np\n    np.lib.format.open_memmap('x', mode='w+', shape=(3,))\n",
                 "    import numpy as np\n    np.zeros(3).tofile('x')\n",
                 "    ctx.get_target().write_to_png('x.png')\n",
                 "    import cairocffi as cairo\n    cairo.ffi.dlopen('c')\n"):
        assert B.safe("engine/extras/fx_test.py", base + body), body
    ok = ("    import numpy as np\n    import random\n    import cairocffi as cairo\n    from engine.extras import kit as K\n"
          "    from engine import shows as SH, puppet as P\n    rng = np.random.default_rng(1)\n"
          "    g = cairo.RadialGradient(0, 0, 1, 0, 0, 2)\n    ctx.save()\n    P._rrect(ctx, 0, 0, 1, 1, 1)\n"
          "    ctx.restore()\n    random.Random(2)\n")
    assert B.safe("engine/extras/fx_test.py", base + ok) is None
