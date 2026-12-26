"""The writing learns from its own work: lessons are proposed by an AI, but kept or dropped by the marks."""
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import craft as C  # noqa: E402

GOOD = dict(lesson="Before naming a product, say in plain words what a person does with it, so that nobody has to wait for the meaning.", aim="clarity", because="viewers got lost twice")


@pytest.fixture(autouse=True)
def own_file(monkeypatch, tmp_path):
    monkeypatch.setattr(C, "FILE", str(tmp_path / "craft.json"))


def script(slug, clarity, by="kaggle gemma4:31b", **k):
    J = dict(scores=dict(clarity=clarity, hook=7), by=by, ok=True)
    return C.record(slug, J, J, ["what is a token?"], **k)


def test_a_lesson_that_helps_stays_and_one_that_does_not_goes_for_good(monkeypatch):
    for after, status in ((8.0, "kept"), (5.1, "dropped")):
        C.save(dict(scripts=[], lessons=[]))
        script("one-story", 5), script("two-story", 5)
        assert [x["id"] for x in C.learn(lambda q: dict(lessons=[GOOD]))] == ["L001"] and "plain words" in C.notes()
        for i in range(3):
            script(f"later-{i}", after)
        x = C.load()["lessons"][0]
        assert x["status"] == status, x
        assert ("plain words" in C.notes()) == (status == "kept")
        assert C.learn(lambda q: dict(lessons=[GOOD])) == []  # neither twice, nor a dropped one again


def test_empty_wishes_names_and_formulas_are_refused():
    script("listmint", 4)
    bad = [dict(GOOD, lesson="Be engaging."), dict(GOOD, lesson="Always open like the listmint film did, with the first customer and his doubts."), dict(GOOD, aim="views"), dict(GOOD, lesson="Say that he made $5000 in the first line, because figures like that make people curious.")]
    assert C.learn(lambda q: dict(lessons=bad)) == [] and C.notes() == ""


def test_marks_of_different_judges_are_not_compared():
    script("one-story", 9, by="gemini:gemini-3.5-flash")
    C.learn(lambda q: dict(lessons=[GOOD]))
    for i in range(3):
        script(f"later-{i}", 6)
    assert C.load()["lessons"][0]["status"] == "trial"


def test_the_owners_words_reach_the_teacher():
    script("one-story", 6, owner="boring in the middle")
    seen = []
    C.learn(lambda q: seen.append(q) or {})
    assert "boring in the middle" in seen[0]


def test_the_instructions_grow_with_the_lessons():
    from tools.yt_agent import pipeline as Y
    script("one-story", 5)
    C.learn(lambda q: dict(lessons=[GOOD]))
    assert "plain words what a person does with it" in Y.prompt("script", "x")


def test_the_examples_become_the_studios_own_films(monkeypatch, tmp_path):
    from studio import doc_write as W
    monkeypatch.setattr(W, "ROOT", str(tmp_path))
    monkeypatch.setattr(W, "STORY", True)
    assert "Fifteen people" in W.example("new")
    for i in range(3):
        d = tmp_path / "episodes" / f"f{i}"
        d.mkdir(parents=True)
        (d / "upload.json").write_text('{"film_id": "x"}')
        (d / "doc.json").write_text(json.dumps(dict(slug=f"f{i}", written=f"2027-01-0{i + 1}", chapters=[dict(title=f"T{i}{k}", time="dawn", mood="low", lines=[dict(id="A01", say=f"film {i} chapter {k}", facts=[])]) for k in range(4)])))
    e = W.example("new")
    assert "film 2 chapter 0" in e and "film 1 chapter" in e and "Fifteen people" not in e
    assert "film 2" not in W.example("f2")  # never its own old words
