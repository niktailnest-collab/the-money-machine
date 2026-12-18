"""The cartoon style (18 Dec 2026): drawn characters on painted empty sets."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
cairo = pytest.importorskip("cairocffi")
np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")


def chars():
    return {"narr": {"name": None, "color": [1, 1, 1], "voice": "n.wav"},
            "tony": {"name": "Tony", "color": [1, 1, 1], "desc": "Late 20s, Vietnamese, glasses", "voice": "t.wav"},
            "leo": {"name": "Leo", "color": [1, 1, 1], "desc": "Late 20s, messy hair, t-shirt", "voice": "l.wav"}}


def test_every_pose_and_face_draws():
    from engine import puppet as P
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 400, 600)
    ctx = cairo.Context(surf)
    d = P.Design(hair="curly", top="hoodie", beard=True, glasses=True)
    for pose in P.POSES:
        for emo in P.EMOTIONS:
            for mouth in "XBCDEFGH":
                P.draw(ctx, d, 200, 150, 0.5, 0.0, P.State(pose=dict(P.POSES[pose]), emotion=emo, mouth=mouth,
                                                           prop="phone", walk=1.0))
    a = np.frombuffer(surf.get_data(), np.uint8)
    assert a.max() > 0


def test_spots_never_clash():
    from engine.cartoon import resolve_spots
    out = resolve_spots({"a": "desk", "b": "desk", "c": "left", "d": "nonsense"})
    assert len({s for s, _ in out.values()}) == 4
    out = resolve_spots({"tony": "desk", "leo": "right young"})
    assert out["tony"][0] == "desk_left" and out["leo"] == ("right", True)


def test_designs_differ():
    from studio import designer
    cs = {f"c{i}": {"desc": "young man, short hair"} for i in range(4)}
    ds = designer.distinct({k: designer.from_look(k, v["desc"]) for k, v in cs.items()})
    sigs = [(d["hair"], d["top"], tuple(d["top_color"])) for d in ds.values()]
    assert len(set(sigs)) == 4
    t = designer.from_look("tony", "Late 20s, Vietnamese, casual attire, glasses")
    assert t["glasses"] and not t["feminine"]
    assert designer.from_look("x", "a woman in her 30s, ponytail")["hair"] == "ponytail"


def make_set(tmp_path, name):
    p = tmp_path / f"{name}_0.png"
    Image.new("RGB", (1344, 768), (80, 90, 120)).save(p)
    return str(p)


def test_director_draws_wide_vertical_and_inserts(tmp_path):
    from engine.cartoon import Director, rough_cues
    from studio import designer
    sb = {"chars": chars(), "lines": [{"id": "A01", "spk": "narr", "text": "x"}, {"id": "A02", "spk": "tony",
                                                                                   "text": "y"},
                                      {"id": "A03", "spk": "leo", "text": "z"}],
          "shots": {"a01": {"set": True, "light": "night"}}}
    designer.BANK = str(tmp_path / "bank.json")
    sb = designer.design_cast(sb)
    beats = [{"t0": 0, "t1": 6, "shots": ["a01"], "lines": [("A01", 0.2, 2), ("A02", 2.2, 4), ("A03", 4.2, 6)],
              "scene": {"who": {"tony": "desk", "leo": "right"}, "enter": ["leo"], "acts": {"A02": ["point"]},
                        "moods": {"A02": "proud"}, "screen": "chart"}},
             {"t0": 6, "t1": 8, "shots": ["a01"], "lines": [("A01", 6.2, 8)],
              "scene": {"insert": {"kind": "date", "value": "20 September 2021"}}}]
    d = Director(sb, beats, {"a01": make_set(tmp_path, "a01")}, {"A02": rough_cues(2), "A03": rough_cues(2)})
    assert len(d.scenes) == 2
    for t in (0.5, 3.0, 5.0, 7.0):
        f = d.frame(t)
        assert f.shape == (1080, 1920, 3) and f.mean() > 10
        v = d.frame(t, vertical=True)
        assert v.shape == (1920, 1080, 3) and v.mean() > 10
    assert d.frame(3.0, size=(960, 540)).shape == (540, 960, 3)  # FAST previews draw at their own size
    kinds = [s[4] for s in d.scenes[0].shots]
    assert kinds[0] == "wide" and "close" in kinds  # establishing shot, then the speakers


def test_layout_parser_keeps_only_valid_staging(monkeypatch):
    from studio import screenwriter as W
    rows = [{"id": "A01", "spk": "narr", "line": "He made $22,000 in 7 days."},
            {"id": "A02", "spk": "tony", "line": "I launched it."},
            {"id": "A03", "spk": "leo", "line": "How?"}]
    answer = {"scenes": [
        {"lines": ["A01"], "set": "a01", "who": {"tony": "desk", "ghost": "left"}, "insert":
         {"kind": "number", "value": "$22,000"}, "music": "hype"},
        {"lines": ["A02", "A03"], "set": "zz9", "who": {"tony": "flying", "leo": "right"},
         "acts": {"A02": ["moonwalk", "point"]}, "moods": {"A02": "proud", "A03": "furious"},
         "insert": {"kind": "number", "value": "$99"}}],
        "new_sets": {"a01": {"prompt": "A small {tony} apartment at night", "light": "night"}}}
    monkeypatch.setattr(W, "gen", lambda *a, **k: json.loads(json.dumps(answer)))
    beats, sets = W._layout_cartoon({"n": 1}, rows, [], chars(), {}, "A", cap=2)
    assert [b["lines"] for b in beats] == [["A01"], ["A02", "A03"]]
    assert beats[0]["scene"]["insert"] == {"kind": "number", "value": "$22,000"}  # the line says it
    assert "insert" not in beats[1]["scene"]  # $99 is never said
    assert beats[1]["shots"] == ["a01"]  # unknown set -> the scene before's set
    assert beats[1]["scene"]["who"] == {"tony": "centre", "leo": "right"}
    assert beats[1]["scene"]["acts"] == {"A02": ["point"]} and beats[1]["scene"]["moods"] == {"A02": "proud"}
    assert "ghost" not in beats[0]["scene"]["who"]
    assert sets["a01"]["set"] and sets["a01"]["who"] is None and "{tony}" not in sets["a01"]["prompt"]
    assert "no people" in sets["a01"]["prompt"]


def test_check_flags_bad_cartoon_scenes():
    from studio import storyboard as SB
    sb = {"slug": "x", "title": "t", "film": "x", "label": "l", "disclaimer": "d", "recap": ["a"], "style": "cartoon",
          "chars": chars(), "shots": {"a01": {"prompt": "p", "set": True, "who": None}},
          "lines": [{"id": "A01", "spk": "tony", "text": "hi", "ex": 0.5, "cfg": 0.4}],
          "beats": [{"lines": ["A01"], "shots": ["a01"], "mood": "build",
                     "scene": {"who": {"bob": "left"}, "acts": {"A01": ["moonwalk"]}}}]}
    errs = " ".join(SB.check(sb, repo="/nonexistent", draft=True))
    assert "unknown actor 'bob'" in errs and "unknown gesture 'moonwalk'" in errs
    assert "needs casting" not in errs


def test_thumbnail_portrait_is_a_clean_cutout():
    from studio import thumbnail as T
    from studio import designer
    im = T.portrait(designer.from_look("x", "woman, curly hair"), "delighted", size=600)
    a = np.asarray(im)[:, :, 3]
    assert im.mode == "RGBA" and a.max() == 255 and a[0].max() == 0


def test_layout_puts_speakers_on_stage_and_merges_same_place(monkeypatch):
    from studio import screenwriter as W
    rows = [{"id": "B01", "spk": "tony", "line": "Hi."}, {"id": "B02", "spk": "leo", "line": "Hey."}]
    lib = {"a01": {"prompt": "A modern office at night with a large window overlooking a city skyline, dim light."
                   + W.SET_TAIL, "set": True}}
    answer = {"scenes": [{"lines": ["B01", "B02"], "set": "b01", "who": {"tony": "desk"}}],
              "new_sets": {"b01": {"prompt": "A modern office at night, large window overlooking the city skyline, "
                                             "dim light", "light": "night"}}}
    monkeypatch.setattr(W, "gen", lambda *a, **k: json.loads(json.dumps(answer)))
    beats, sets = W._layout_cartoon({"n": 2}, rows, [], chars(), lib, "B", cap=2)
    assert set(beats[0]["scene"]["who"]) == {"tony", "leo"}
    assert beats[0]["shots"] == ["a01"] and sets == {}


def test_clear_action_gestures_draw():
    from engine import puppet as P
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 300, 500)
    for pose in ("call", "read", "thumbsup", "scratch", "slump"):
        P.draw(cairo.Context(surf), P.Design(), 150, 120, 0.4, 0, P.State(pose=dict(P.POSES[pose])))


def test_same_place_sets_become_one():
    from studio import screenwriter as W
    sb = {"shots": {"a01": {"set": True, "prompt": "A cramped student bedroom in Hanoi, 2021. A bed."},
                    "a02": {"set": True, "prompt": "A cramped student bedroom in Hanoi, 2021. Posters, rain."},
                    "b01": {"set": True, "prompt": "A cafe in Hanoi, 2022. Tables."}},
          "beats": [{"shots": ["a02"], "lines": ["A01"]}, {"shots": ["b01"], "lines": ["A02"]}]}
    sb = W.merge_same_places(sb)
    assert set(sb["shots"]) == {"a01", "b01"} and sb["beats"][0]["shots"] == ["a01"]
