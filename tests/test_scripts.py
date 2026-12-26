"""Owner, 26 Dec 2026: the story decides the length and the shape; a beginner must be able to follow; a Short is complete in itself."""
import json
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai, doc as D, doc_plan as P, doc_write as W, describe  # noqa: E402


def research(n=160):
    cl = [dict(id=f"C{i:03d}", strong=True, claim=f"In step {i} she changed the sign-up page and wrote down what happened with it afterwards", quote="", phase="growth", source="primary", kind="step",
               url="https://ann.dev/x", date=f"20{24 + i // 80}-01") for i in range(n)]
    return dict(version=2, subject="Ann Lee", product="Paperly", claims=cl)


def test_the_judge_sees_every_fact_the_script_names():
    F = W.facts(research(), limit=160, chars=60000)
    last = F.split("\n")[-1].split(" ")[0]
    assert last not in F[:9000]  # (this is what the judge used to get: true lines were called unsupported)
    assert W.cited(F, [dict(facts=[last])], 9000).startswith(last) and len(W.cited(F, [dict(facts=[last])], 9000)) <= 9000


def film(words, chapters=3):
    per = words // chapters
    line = lambda c, k: dict(id=f"{c}{k + 1:02d}", say="She called him and he said no again that day.", facts=["C001"], show=dict(do="page", url="https://a.org/b", find="x") if k == 0 else dict(do="desk"))  # noqa: E731
    return dict(slug="x", name="Ann Lee", product="Paperly", title="T", founder="a woman", home="https://x.com/", chapters=[
        dict(id=c, title="One", time="dawn", mood="low", lines=[line(c, k) for k in range(max(1, per // 10))]) for c in W.LETTERS[:chapters]],
        short=dict(hook="h", lines=[dict(id=f"S{k:02d}", say="She called him and he said no again that day.", facts=[], show=dict(do="desk")) for k in range(1, 6)]),
        thumbs=[dict(words="A", show=dict(do="desk"))] * 2)


def test_the_story_decides_how_long_a_film_is():
    assert D.check(film(300, 2)) == [] and D.check(film(900, 3)) == [] and D.check(film(4500, 16)) == []
    assert any("more than one film" in e for e in D.check(film(9000, 9)))
    assert any("that is a Short" in e for e in D.check(film(300, 1)))


def test_no_prompt_asks_for_a_fixed_length_shape_or_a_trailer(monkeypatch):
    got = []
    monkeypatch.setattr(W, "gen", lambda p, **k: got.append(p) or {})
    R, les = research(20), dict(text="", short="", rules=[])
    F = W.facts(R)
    W.outline(R, F, "", les, ["https://x.com/"], "x")
    W.write_short(R, F, [], les, "", "x", film="T")
    text = "\n".join(got)
    assert not re.search(r"7 to 9 minute|\b6 to 9 chapters|tell it in order from before|come back to an image from the opening", text)
    assert "no target" in got[0] and "never mentions it" in got[1] and "Never hold a fact back" in got[1]


def ask(answers, seen):
    def gen(prompt, **k):
        for key, a in answers.items():
            if key in prompt:
                seen.append(key)
                a = a.pop(0) if isinstance(a, list) and len(a) > 1 else (a[0] if isinstance(a, list) else a)
                return json.loads(json.dumps(a))
        raise AssertionError(prompt[:200])
    return gen


LINES = [dict(say=s, facts=["C001"], act="calm", show=dict(do="desk")) for s in (
    "Ann wanted people to sign up for Paperly, a tool that keeps bills in order.", "Hardly anybody got to the end of her form.", "So she watched one of them try.",
    "He gave up in the middle, and he told her why.", "She took out every question she didn't need that day.", "The next people got through. She asks the rest later.")]
GOOD = dict(who="Ann", what="w", learned="ask less at first", clear=8, complete=9, worth=8, told=8, held_back="", sells=False, unexplained=[], fix="")
TEASER = dict(GOOD, complete=3, held_back="what she removed", sells=True, fix="say what she removed")


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setattr(W, "ROOT", str(tmp_path))
    monkeypatch.setattr(D, "ROOT", str(tmp_path))
    monkeypatch.setattr(W, "learned", lambda: dict(text="", short="", rules=[]))
    monkeypatch.setattr(W, "checked", lambda *a, **k: None)
    d = tmp_path / "episodes" / "x"
    d.mkdir(parents=True)
    (tmp_path / "data").mkdir()
    (d / "research.json").write_text(json.dumps(research(30)))
    (tmp_path / "data" / "state.json").write_text(json.dumps(dict(videos=dict(x=dict(kind="doc_short")))))
    return tmp_path


def test_a_short_of_its_own_is_rewritten_until_a_stranger_gets_the_whole_thing(desk, monkeypatch):
    seen = []
    monkeypatch.setattr(ai, "generate", ask({"You make standalone YouTube Shorts": dict(idea="i", approach="one watched visitor", hook="She watched one man give up", home="", founder="a woman", lines=LINES),
                                             "You scroll through YouTube Shorts": [TEASER, GOOD]}, seen))
    W.main("x")
    d = json.loads((desk / "episodes/x/doc.json").read_text())
    log = json.loads((desk / "episodes/x/doc_log.json").read_text())
    assert D.is_short(d) and d["chapters"] == [] and log["problems"] == [] and d["short"]["stranger"]["ok"] and len(seen) == 4
    assert D.check(d, research(30)) == []
    sb = json.loads((desk / "episodes/x/storyboard.json").read_text())
    assert sb["kind"] == "doc_short" and "CHAPTERS" not in describe.default_template(sb)


def test_a_short_that_stays_a_teaser_is_not_let_through(desk, monkeypatch):
    monkeypatch.setattr(ai, "generate", ask({"You make standalone": dict(idea="i", approach="a", hook="h h h", lines=LINES), "You scroll through": TEASER}, []))
    W.main("x")
    assert any("stand on its own" in p for p in json.loads((desk / "episodes/x/doc_log.json").read_text())["problems"])


def test_what_a_newcomer_did_not_understand_is_mended_in_its_chapter(monkeypatch):
    monkeypatch.setattr(ai, "generate", ask({"strictest commissioning editor": dict({k: 8 for k in ("hook", "story", "clarity", "how", "business", "honesty", "voice", "own")}, wrong=[], weak=[]),
                                             "You are watching a documentary": dict(what_happened="", how_the_money_works="not clear", lost=["B01: API", "B02: churn", "A01: ARR"], score=4)}, []))
    d = film(300, 3)
    J = W.judge(d, W.facts(research(5)))
    assert not J["ok"] and {w["chapter"] for w in J["weak"]} == {1, 2} and any("churn" in w["why"] for w in J["weak"])


def test_a_short_without_a_film_gets_its_own_shot_plan(tmp_path, monkeypatch):
    d = dict(film(300, 2), format="short", chapters=[], thumbs=[])
    t, L = 0.0, []
    for x in d["short"]["lines"]:
        w = x["say"].split()
        L.append(dict(id=x["id"], t0=t, t1=t + len(w) * .3, words=[[q, round(t + i * .3, 2)] for i, q in enumerate(w)]))
        t += len(w) * .3 + .2
    (tmp_path / "short.json").write_text(json.dumps(dict(lines=L)))
    ep = tmp_path / "episodes" / "x"
    ep.mkdir(parents=True)
    for n, v in (("doc.json", d), ("research.json", research(3))):
        (ep / n).write_text(json.dumps(v))
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "settings.json").write_text('{"look": "story"}')
    monkeypatch.setattr(D, "ROOT", str(tmp_path))
    monkeypatch.setattr(P, "ROOT", str(tmp_path))
    P.main("x", str(tmp_path), str(tmp_path / "none.json"))
    c = json.loads((ep / "cut.json").read_text())
    assert c["film"]["shots"] == [] and c["short"]["shots"] and json.loads((ep / "jobs.json").read_text())["jobs"] == []


def test_the_thumbnail_adds_to_the_title():
    sys.path.insert(0, os.path.join(ROOT, "reel"))
    import direct
    assert direct.apart("15 Signups, Then $80 Million: The One-Man App", ["15 USERS|$80 MILLION", "HE BUILT IT|ALONE", "NO INVESTORS|$80 MILLION"]) == 2
