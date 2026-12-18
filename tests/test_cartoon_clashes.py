"""Places that still assumed painted people (faces, talking shots) and broke for drawn cartoon films (18 Dec 2026)."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def cartoon_sb():
    return {"slug": "x", "title": "T", "film": "x", "label": "l", "disclaimer": "d", "recap": ["a"],
            "style": "cartoon", "recipe": {},
            "chars": {"narr": {"name": None, "color": [1, 1, 1], "voice": "n.wav"},
                      "tony": {"name": "Tony", "color": [1, 1, 1], "desc": "man, glasses", "voice": None,
                               "face": None, "cast": {"voice_brief": "young man"}, "design": {"hair": "short"}}},
            "shots": {"a01": {"prompt": "An office at night. Nobody in the scene.", "set": True, "who": None,
                              "cam": "still", "light": "night"}},
            "lines": [{"id": "A01", "spk": "tony", "text": "hi", "sub": "Hi", "ex": 0.5, "cfg": 0.4}],
            "beats": [{"lines": ["A01"], "shots": ["a01"], "mood": "build",
                       "scene": {"who": {"tony": "desk"}, "moods": {"A01": "happy"}}}]}


@pytest.fixture
def studio(tmp_path, monkeypatch):
    from studio import conductor as C
    os.makedirs(tmp_path / "episodes" / "x")
    (tmp_path / "episodes" / "x" / "storyboard.json").write_text(json.dumps(cartoon_sb()))
    monkeypatch.setattr(C, "ROOT", str(tmp_path))
    said, files = [], {}
    monkeypatch.setattr(C, "say", lambda t: said.append(t))
    monkeypatch.setattr(C, "write_file", lambda p, t: files.__setitem__(p, t))
    monkeypatch.setattr(C, "commit_push", lambda *a: None)
    monkeypatch.setattr(C, "dispatch", lambda *a: "run1")
    return C, said, files


def test_thumb_make_retry_keeps_the_cartoon_path(studio):
    C, said, files = studio
    st = {"videos": {"x": {"step": "waiting_retry", "retry_step": "thumb_make", "thumb_kaggle_tag": "k-1 k-2"}}}
    C.retry(st, "x")  # (the retry had no cartoon flag: the workflow then tried to download "k-1 k-2" as one tag)
    assert files["episodes/THUMB"].splitlines()[2] == "cartoon"


def test_owner_casts_a_drawn_character_by_voice_only(studio, monkeypatch):
    C, said, files = studio
    picked = {}
    monkeypatch.setattr(C, "apply_cast", lambda st, slug: picked.update(st["videos"][slug]["cast_picks"]))
    monkeypatch.setattr(C, "start_kaggle", lambda *a, **k: None)
    st = {"videos": {"x": {"step": "cast_review", "waiting": "voice picks"}}, "current": "x", "paused": False}
    C.cmd(st, "/cast tony 2")
    assert picked == {"tony": [0, 2]}  # face 0: apply_cast never looks for a painted face that was never made
    picked.clear()
    C.cmd(st, "/cast tony 3 1")  # the old two-number form still works: the face number is ignored
    assert picked == {"tony": [0, 1]}


def test_change_notes_keep_sets_empty_and_can_change_acting(tmp_path, monkeypatch):
    from studio import storyboard as SB, writer
    d = tmp_path / "episodes" / "x"
    os.makedirs(d)
    sb = cartoon_sb()
    sb["chars"]["tony"].update({"voice": "t.wav", "cast": None})
    (d / "storyboard.json").write_text(json.dumps(sb))
    (d / "research.json").write_text("{}")
    monkeypatch.setattr(writer, "ROOT", str(tmp_path))
    monkeypatch.setattr(writer, "fact_gate", lambda sb, r: [])
    monkeypatch.setattr(SB, "check", lambda sb, **k: [])
    seen = {}

    def fake(prompt, **k):
        seen["prompt"] = prompt
        return {"shots": {"a01": {"prompt": "{tony} sits in an office at night"}},
                "scenes": {"0": {"moods": {"A01": "excited", "B9": "sad"}, "acts": {"A01": "point"}}}}
    monkeypatch.setattr(writer.ai, "generate", fake)
    lines, shots, staged = writer.revise("x", "make Tony happier")
    out = json.loads((d / "storyboard.json").read_text())
    assert shots == ["a01"] and staged == [0] and not lines
    assert "{tony}" not in out["shots"]["a01"]["prompt"] and "no people" in out["shots"]["a01"]["prompt"]
    assert out["beats"][0]["scene"]["moods"] == {"A01": "excited"}
    assert out["beats"][0]["scene"]["acts"] == {"A01": ["point"]}
    assert "EMPTY painted places" in seen["prompt"] and "{charid}" not in seen["prompt"]


def test_change_that_only_restages_just_cuts_again(studio, monkeypatch):
    C, said, files = studio
    from studio import writer
    monkeypatch.setattr(writer, "revise", lambda slug, notes: ([], [], [3]))
    cut = []
    monkeypatch.setattr(C, "start_cut", lambda st, slug: cut.append(slug))
    st = {"videos": {"x": {"step": "film_review", "waiting": "your OK"}}, "current": "x", "paused": False}
    C.cmd(st, "/change [film] Tony should look proud")
    assert cut == ["x"]


def test_film_check_repaints_sets_only_for_set_problems():
    from studio import film_qa
    probs = [{"shot": "a01", "kind": "anatomy", "severity": 3}, {"shot": "a02", "kind": "mismatch", "severity": 3},
             {"shot": "a03", "kind": "text", "severity": 3}, {"shot": "a04", "kind": "people", "severity": 2}]
    assert film_qa.repaint_list(probs, cartoon=True) == ["a03", "a04"]  # a drawn body isn't in the painting
    assert film_qa.repaint_list(probs) == ["a01", "a02", "a03", "a04"]  # painted films: as before


def test_variety_counts_drawn_cast():
    from studio import variety
    assert variety.features(cartoon_sb())["cast"] == ["tony"]


def test_trailer_without_sets_falls_back_to_the_films_picture(tmp_path, monkeypatch):
    pytest.importorskip("cairocffi")
    np = pytest.importorskip("numpy")
    from studio import trailer
    os.makedirs(tmp_path / "episodes" / "x")
    (tmp_path / "episodes" / "x" / "pick.json").write_text("{}")
    monkeypatch.setattr(trailer, "ROOT", str(tmp_path))
    monkeypatch.setenv("KDIR", str(tmp_path / "nothing"))
    tl = [{"t0": 0, "t1": 2, "shots": ["a01"], "lines": [["A01", 0.1, 1.9]]}]
    assert trailer.cartoon_director(cartoon_sb(), tl, np.zeros((48000, 2), np.float32), 24000) is None
