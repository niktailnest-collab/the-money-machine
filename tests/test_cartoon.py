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


def _answer(monkeypatch, W, answer):
    monkeypatch.setattr(W, "gen", lambda *a, **k: json.loads(json.dumps(answer)))


def test_layout_survives_malformed_model_answers(monkeypatch):
    """A model answer with lists or dicts where names go used to crash the whole draft (unhashable type)."""
    from studio import screenwriter as W
    rows = [{"id": "A01", "spk": "narr", "line": "He made $22,000."}, {"id": "A02", "spk": "tony", "line": "I did."},
            {"id": "A03", "spk": "leo", "line": "How?"}]
    room = {"a01": {"prompt": "A room.", "light": ["night"]}}
    junk = [{"lines": ["A01", "A02", "A03"], "set": "a01", "acts": {"A02": [["point"], {"a": 1}], "A03": "think"},
             "moods": {"A02": ["proud"]}, "react": {"A02": {"leo": ["sad"]}}, "enter": [["tony"], {"a": 1}],
             "music": ["hype"], "screen": ["chart"], "insert": {"kind": ["number"], "value": "$22,000"}}]
    _answer(monkeypatch, W, {"scenes": junk, "new_sets": room})
    beats, sets = W._layout_cartoon({"n": 1}, rows, [], chars(), {}, "A", cap=2)
    assert beats[0]["lines"] == ["A01", "A02", "A03"] and beats[0]["mood"] == "build" and sets["a01"]["light"] == "day"
    assert beats[0]["scene"]["acts"] == {"A03": ["think"]}
    # a set id that is a list, and new_sets sent as a list: no crash (it asks again, then gives up cleanly)
    _answer(monkeypatch, W, {"scenes": [{"lines": ["A01", "A02", "A03"], "set": ["a01"]}], "new_sets": [room]})
    with pytest.raises(RuntimeError):
        W._layout_cartoon({"n": 1}, rows, [], chars(), {}, "A", cap=2)
    _answer(monkeypatch, W, "not json at all")
    with pytest.raises(RuntimeError):
        W._layout_cartoon({"n": 1}, rows, [], chars(), {}, "A", cap=2)


def test_layout_repeated_line_ids_and_upper_case_set_ids(monkeypatch):
    """The same line id twice in a scene, or "B01" for set "b01", used to fail all four tries and stop the film."""
    from studio import screenwriter as W
    rows = [{"id": "B01", "spk": "narr", "line": "x"}, {"id": "B02", "spk": "tony", "line": "y"},
            {"id": "B03", "spk": "leo", "line": "z"}]
    lib = {"a01": {"prompt": "A cafe.", "set": True}}
    _answer(monkeypatch, W, {"scenes": [{"lines": ["B01", "B01", "B02"], "set": "b01"}, {"lines": "B03", "set": "b01"}],
                             "new_sets": {"B01": {"prompt": "A park"}}})
    beats, sets = W._layout_cartoon({"n": 1}, rows, [], chars(), lib, "B", cap=1)
    assert [b["lines"] for b in beats] == [["B01", "B02"], ["B03"]]
    assert {b["shots"][0] for b in beats} == set(sets) and len(sets) == 1


def test_layout_keeps_speakers_when_too_many_people(monkeypatch):
    from studio import screenwriter as W
    cs = dict(chars(), **{f"x{i}": {"name": f"X{i}", "desc": ""} for i in range(4)})
    rows = [{"id": "A01", "spk": "tony", "line": "a"}, {"id": "A02", "spk": "leo", "line": "b"}]
    _answer(monkeypatch, W, {"scenes": [{"lines": ["A01", "A02"], "set": "a01",
                                         "who": {"x0": "left", "x1": "right", "x2": "centre"}}],
                             "new_sets": {"a01": {"prompt": "A room."}}})
    beats, _ = W._layout_cartoon({"n": 1}, rows, [], cs, {}, "A", cap=1)
    assert {"tony", "leo"} <= set(beats[0]["scene"]["who"]) and len(beats[0]["scene"]["who"]) == 3


def test_sets_without_a_description_are_never_merged():
    from studio import screenwriter as W
    sb = {"shots": {"a01": {"set": True}, "a02": {"set": True, "prompt": ""}, "a03": {"set": True, "prompt": None}},
          "beats": [{"shots": ["a02"]}]}
    assert set(W.merge_same_places(sb)["shots"]) == {"a01", "a02", "a03"}


def _sb_two(tmp_path):
    from studio import designer
    sb = {"chars": chars(), "lines": [{"id": f"A0{i}", "spk": s, "text": "x"} for i, s in
                                      enumerate(["narr", "tony", "leo", "tony", "leo"])],
          "shots": {"a01": {"set": True}}}
    designer.BANK = str(tmp_path / "bank.json")
    return designer.design_cast(sb)


def test_frames_are_the_same_in_any_order(tmp_path):
    """Film parts, trailers and thumbnails draw moments out of order: the picture at t must not depend on which frame
    was drawn before it (the gesture ease used to remember the last frame drawn)."""
    from engine.cartoon import Director, rough_cues
    sb = _sb_two(tmp_path)
    lines = [("A01", 0.2, 1.0), ("A02", 1.1, 2.0), ("A03", 2.1, 3.0), ("A04", 3.1, 4.0)]
    beat = {"t0": 0, "t1": 4, "shots": ["a01"], "lines": lines,
            "scene": {"who": {"tony": "left", "leo": "right"}, "acts": {"A02": ["point"], "A04": ["shrug"]}}}
    cues = {l[0]: rough_cues(0.9) for l in lines}
    ts = [1.0, 1.15, 2.95, 3.15, 3.2]
    a = Director(sb, [beat], {"a01": make_set(tmp_path, "a01")}, cues)
    seq = [a.frame(t) for t in ts]
    b = Director(sb, [beat], {"a01": make_set(tmp_path, "a01")}, cues)
    b.frame(1.5)  # (a moment from another line drawn first)
    for t, f in zip(reversed(ts), reversed(seq)):
        assert np.array_equal(b.frame(t), f), t


def test_scene_tolerates_bad_shapes_missing_sets_and_pauses(tmp_path):
    """Hand-edited scenes, a broken set picture, a beat with no lines: drawn, never a crash or a black hole."""
    from engine.cartoon import Director
    sb = _sb_two(tmp_path)
    sb["chars"]["leo"]["design"] = {"hair": 5, "height": "tall", "skin": [1, 1], "glasses": True}
    bad = tmp_path / "bad_0.png"
    bad.write_bytes(b"not a png")
    beats = [{"t0": 0, "t1": 2, "shots": ["a01"], "lines": [("A02", 0.2, 0.1)],
              "scene": {"who": ["tony"], "acts": {"A02": "point"}, "moods": {"A02": ["x"]}, "enter": "tony",
                        "screen": ["chart"], "insert": {"kind": ["number"]}}},
             {"t0": 2, "t1": 4, "shots": ["a01"], "lines": [("A03", 2.2, 3.5)], "scene": {"who": {"leo": "left"}}},
             {"t0": 4, "t1": 5, "shots": ["zz"], "lines": [], "scene": {"who": {"tony": "centre"}}}]
    d = Director(sb, beats, {"a01": str(bad)}, {})
    assert len(d.scenes) == 3
    for t in (0.5, 1.5, 3.0, 4.5):
        assert d.frame(t).mean() > 10 and d.frame(t, vertical=True).mean() > 10


def test_partial_designs_are_completed():
    from studio import designer
    import tempfile
    designer.BANK = os.path.join(tempfile.mkdtemp(), "bank.json")
    sb = {"chars": {"narr": {}, "p": {"desc": "man", "design": {"glasses": True}},
                    **{f"c{i}": {"desc": ""} for i in range(7)}}}
    sb = designer.design_cast(sb)
    assert sb["chars"]["p"]["design"]["glasses"] and "top" in sb["chars"]["p"]["design"]


def test_check_reports_badly_shaped_scenes():
    from studio import storyboard as SB
    sb = {"slug": "x", "title": "t", "film": "x", "label": "l", "disclaimer": "d", "recap": ["a"], "style": "cartoon",
          "chars": chars(), "shots": {"a01": {"prompt": "p", "set": True, "who": None}},
          "lines": [{"id": "A01", "spk": "tony", "text": "hi", "ex": 0.5, "cfg": 0.4}],
          "beats": [{"lines": ["A01"], "shots": ["a01"], "mood": "build",
                     "scene": {"who": {"tony": "left"}, "acts": {"A01": [["point"]]}, "moods": {"A01": ["x"]},
                               "insert": {"kind": ["number"]}}}]}
    errs = " ".join(SB.check(sb, repo="/nonexistent", draft=True))
    assert "wrong shape: acts.A01" in errs


def test_thumbnail_cast_member_and_set_picture(tmp_path):
    """A concept naming "Tony" or the narrator, and a missing picked take, used to stop the thumbnail (KeyError) or
    show the trailer a different set than the film."""
    from studio import thumbnail as T
    from engine.cartoon import set_picture
    sb = {"chars": chars(), "lines": [{"id": "A01", "spk": "leo"}, {"id": "A02", "spk": "leo"}, {"id": "A03", "spk": "tony"}]}
    assert T.cast_member(sb, "tony") == "tony" and T.cast_member(sb, "Tony") == "tony"
    assert T.cast_member(sb, "narr") == "leo" and T.cast_member(sb, None) == "leo"
    assert T.portrait(None, "nope", size=200).mode == "RGBA"
    (tmp_path / "shots").mkdir()
    Image.new("RGB", (8, 8)).save(tmp_path / "shots" / "a01_2.png")
    assert set_picture(str(tmp_path), "a01", 0).endswith("a01_2.png") and set_picture(str(tmp_path), "a02") is None


def test_release_frees_sets_the_story_returns_to_later(tmp_path):
    from engine.cartoon import Director
    sb = _sb_two(tmp_path)
    sb["shots"]["b01"] = {"set": True}
    beats = [{"t0": i * 10, "t1": i * 10 + 10, "shots": [sid], "lines": [("A01", i * 10 + 1, i * 10 + 2)],
              "scene": {"who": {"tony": "left"}}} for i, sid in enumerate(["a01", "b01", "b01", "b01", "a01"])]
    d = Director(sb, beats, {"a01": make_set(tmp_path, "a01"), "b01": make_set(tmp_path, "b01")}, {})
    d.frame(5)
    d.frame(25)
    d.release(25)
    assert d.sets["a01"].surface is None and d.sets["b01"].surface is not None
    assert d.frame(45).mean() > 10  # (loaded again when the story comes back)


def test_preview_size_frames(tmp_path):
    """FAST=1 previews are 960x540: the cartoon frame used to stay 1920x1080 and the film crashed on the first frame."""
    from engine.cartoon import Director
    sb = _sb_two(tmp_path)
    d = Director(sb, [{"t0": 0, "t1": 2, "shots": ["a01"], "lines": [("A02", 0.2, 1.5)],
                       "scene": {"who": {"tony": "desk"}}}], {"a01": make_set(tmp_path, "a01")}, {})
    assert d.frame(1.0, size=(960, 540)).shape == (540, 960, 3) and d.frame(1.0).shape == (1080, 1920, 3)


def test_sets_are_painted_with_a_style_that_never_mentions_people():
    import importlib.util
    spec = importlib.util.spec_from_file_location("painter", os.path.join(os.path.dirname(__file__), "..", "kaggle",
                                                                          "common", "painter.py"))
    painter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(painter)
    for word in ("character", "hands", "proportions", "person", "people"):
        assert word not in painter.SET_STYLE.lower()


def test_only_one_desk_outside_a_workplace():
    from engine.cartoon import resolve_spots
    out = resolve_spots({"tony": "desk", "leo": "desk"}, workplace=False)
    assert out["tony"][0].startswith("desk") and not out["leo"][0].startswith("desk")
    out = resolve_spots({"tony": "desk", "leo": "desk"}, workplace=True)
    assert out["tony"][0].startswith("desk") and out["leo"][0].startswith("desk")


def test_thumbnail_plan_survives_concepts_with_missing_or_odd_fields(monkeypatch, tmp_path):
    from studio import thumb_plan as TP
    sb = {"slug": "x", "title": "T", "style": "cartoon", "chars": chars(),
          "shots": {"a01": {"set": True, "prompt": "A small cafe in Hanoi, 2022. Tables."}}, "beats": [], "lines": []}
    sb["chars"]["tony"]["design"] = {"hair": "short"}
    monkeypatch.setattr(TP, "concepts_ai", lambda sb_, recipes: [
        {"layout": "face_text_split", "emotion": "Quiet Shock", "light": "Night Glow", "who": "tony", "words": "X"},
        {"layout": "before_after", "emotion": "delighted", "who": "nobody"},
        {"layout": "two_characters", "emotion": "??", "who": "tony", "who2": "tony", "side": "middle"}])
    monkeypatch.setattr(TP, "ROOT", str(tmp_path))
    (tmp_path / "episodes" / "x").mkdir(parents=True)
    (tmp_path / "data").mkdir()
    json.dump(sb, open(tmp_path / "episodes" / "x" / "storyboard.json", "w"))
    out = TP.plan("x")
    assert all(c["scene"] and c["emotion"] in TP.EMO and c["light"] in TP.LIGHT for c in out["concepts"])
    assert out["paint"]


def test_inspector_turns_findings_into_safe_actions_and_plain_words():
    from studio import inspector as I
    probs = [{"where": "set", "kind": "people", "set": "a01", "severity": 3, "what": "a man in the office"},
             {"where": "set", "kind": "people", "set": "zz", "severity": 3},  # not a set of this film
             {"where": "film", "kind": "blank", "severity": 3, "what": "a blank frame at 1:02"},
             {"where": "thumb", "kind": "face", "severity": 2, "what": "words over Tony's face"}]
    a = I.actions(probs, {"a01", "a02"})
    assert a == {"repaint": ["a01"], "recut": False, "rethumb": True}  # one blank frame isn't worth a new cut
    s = I.summary({"problems": probs, "missed": ["thumbnail 3"]})
    assert "In a background: a man in the office" in s and "thumbnail 3" in s and "severity" not in s
    assert I.yes({"person": "True"}, "person") and not I.yes({"person": False}, "person")


def test_inspector_spots_blank_frames_in_code():
    import io as _io
    from studio import inspector as I
    b = _io.BytesIO()
    Image.new("RGB", (64, 36), (0, 0, 0)).save(b, "PNG")
    assert I.blank(b.getvalue())
    b = _io.BytesIO()
    im = Image.new("RGB", (64, 36), (90, 120, 160))
    im.paste((250, 240, 200), (10, 10, 40, 30))
    im.save(b, "PNG")
    assert not I.blank(b.getvalue())
