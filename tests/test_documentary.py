"""The documentary format: spoken numbers, the script's checks, the shot plan, the narrator's timing."""
import copy
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import doc as D, doc_plan as P, doc_write as W  # noqa: E402

EX = json.load(open(os.path.join(ROOT, "studio", "examples", "doc_example.json"), encoding="utf-8"))


def test_spoken_numbers():
    n = D.numbers
    assert n("a hundred and eighty-nine thousand dollars") == {189000}
    assert n("close to a quarter of a billion") == {250000000}
    assert n("$1.5 million by the end of 2025") == {1500000}
    assert n("In May, twenty twenty-five, eighty million dollars") == {80000000}
    assert n("Three friends. Every other day.") == set()
    assert n("Ten THOUSAND users") == {10000}


def test_the_example_and_finished_scripts_pass():
    import glob
    for p in glob.glob(os.path.join(ROOT, "episodes", "*", "doc.json")):
        slug = os.path.basename(os.path.dirname(p))
        log = os.path.join(ROOT, "episodes", slug, "doc_log.json")
        if os.path.exists(log) and json.load(open(log)).get("problems"):
            continue  # (still being rewritten)
        d = json.load(open(p, encoding="utf-8"))
        assert D.check(d, json.load(open(os.path.join(ROOT, "episodes", slug, "research.json"), encoding="utf-8"))) == []


FX = {"C1": {"id": "C1", "claim": "It made $5,000 in May 2026", "quote": "", "date": "2026-05", "url": "https://techcrunch.com/x", "page_date": "2026-06-02"}}
PAGES = [dict(ref="P1", url="https://x.com/", find=""), dict(ref="P2", url="https://a.org/b", find="hello there")]


def test_the_writer_cannot_invent_numbers_pages_or_advice():
    rows = [dict(say="It made nine thousand dollars.", facts=["C1"], show=dict(do="desk")), dict(say="It made five thousand dollars.", facts=["C1", "C9"], show=dict(do="page", ref="P7")),
            dict(say="You should copy this today.", facts=[], show=dict(do="nonsense")), dict(say="And then it rained.", show=dict(do="page", ref="P2"), then=dict(do="crowd", n="12,000", loose=True))]
    ls, bad = W.tidy(rows, "A", PAGES, FX)
    assert any("9000" in b for b in bad) and any("advice" in b for b in bad)
    more, b2 = W.tidy([dict(say="Evening light slants across the oak desk.", facts=["C1"], show=dict(do="desk")),
                       dict(say="He then wrote a long and very moving letter to all of his forty old customers.", show=dict(do="desk"))], "B", PAGES, FX)
    assert any("describes the picture" in b for b in b2) and any("without naming a fact" in b for b in b2)
    assert ls[1]["show"]["do"] == "desk" and ls[1]["facts"] == ["C1"]  # an unknown page or fact never gets through
    assert ls[3]["show"]["url"] == "https://a.org/b" and 20 <= ls[3]["then"]["n"] / ls[3]["then"]["each"] <= 500
    kept, _ = W.tidy(copy.deepcopy(rows), "A", PAGES, FX, keep_bad=True)
    assert [x["id"] for x in kept] == ["A01", "A02"] and "five" in kept[0]["say"]


def fake_voice(lines):
    t, out = .02, []
    for ln in lines:
        a, ws = t, []
        for w in ln["say"].split():
            ws.append([w, round(t, 2)])
            t += .33 + (.3 if w[-1] in ".?!" else 0)
        out.append(dict(id=ln["id"], t0=a, t1=t - .1, words=ws))
        t += .25
    return dict(lines=out)


def film():
    ls = [dict(id="A01", say="Fifteen people signed up that first week and that was all of them.", facts=[], show=dict(do="people", n=15)),
          dict(id="A02", say="He got back nothing.", facts=[], show=dict(do="lost")),
          dict(id="A03", say="So he sat there every single morning before work, reading the same three emails, wondering what on earth he had missed, and why nobody would tell him.",
               facts=["C1"], show=dict(do="scene", who="founder", what="he reads at the desk", move="he breathes"), words="what he|missed"),
          dict(id="A04", say="Gone.", facts=[], show=dict(do="page", url="https://a.org/b", find="hello there"))]
    return dict(slug="x", name="Ann Lee", product="X", founder="a woman", home="https://x.com/", chapters=[dict(id="A", title="One", time="dawn", mood="low", lines=ls)],
                short=dict(lines=[dict(ls[0], id="S01"), dict(ls[1], id="S02")]), thumbs=[])


def test_shot_plan_keeps_the_house_rules():
    d = film()
    V = fake_voice(d["chapters"][0]["lines"])
    pages = {D.key({"u": "https://a.org/b", "f": "hello there"}): dict(ok=False)}
    f, jobs = P.plan(d, V, pages, FX)
    s = f["shots"]
    assert s[0]["t0"] == 0 and all(abs(a["t1"] - b["t0"]) < 1e-6 for a, b in zip(s, s[1:]))  # no holes, no overlaps
    assert all(D.MIN_S - .05 <= x["t1"] - x["t0"] <= 7.5 for x in s), [(x["line"], x["t1"] - x["t0"]) for x in s]
    assert not any(x["do"] == "page" for x in s)  # a page that couldn't be filmed is never shown
    assert not any(x.get("label") for x in s + P.plan(d, fake_voice(d["short"]["lines"]), pages, FX, tall=True)[0]["shots"])
    assert not any("AI" in n["s"] or "llustration" in n["s"] for n in f["notes"])  # nothing on the picture says AI (owner, 25 Dec 2026)
    people = [jobs[x["job"]] for x in s if x["kind"] == "ai" and jobs[x["job"]]["who"] != "nobody"]
    assert len({(p["who"], p["what"]) for p in people}) == len(people)  # the same people are never painted twice for one line
    assert all(jobs[x["job"]]["id"] == x["job"] for x in s)
    tall, _ = P.plan(d, fake_voice(d["short"]["lines"]), pages, FX, tall=True)
    assert tall["size"] == [1080, 1920] and tall["words"] and all(a["t1"] <= b["t0"] + 1e-6 for a, b in zip(tall["words"], tall["words"][1:]))


def test_the_same_picture_always_has_the_same_name():
    d, s = film(), dict(do="scene", who="founder", what="he reads at the desk")
    a, b, c = D.job(s, "dawn", 4, d), D.job(s, "dawn", 5.5, d), D.job(s, "dawn", 4, d, seed=7)
    assert a["id"] == b["id"] != c["id"]


def test_line_times_follow_the_sound_not_the_listener():
    """"he got back... nothing": the listening model put the word a second early, and a trim cut it out of the film."""
    from studio import doc_voice as V
    SR = V.SR
    tone = lambda s: .3 * np.sin(2 * np.pi * 140 * np.arange(int(s * SR)) / SR)  # noqa: E731
    x = np.concatenate([tone(1.0), np.zeros(int(1.1 * SR)), tone(.4), np.zeros(int(.7 * SR)), tone(1.0)])
    lines = [dict(id="A01", say="got back nothing"), dict(id="A02", say="some mornings")]
    heard = [["got", 0, .5], ["back", .5, 1.0], ["nothing", 1.0, 2.4], ["some", 2.5, 3.6], ["mornings", 3.6, 4.2]]
    T = V.line_times(lines, x, heard)
    assert abs(T[0]["words"][2][1] - 2.1) < .06 and abs(T[1]["t0"] - 3.2) < .06
    y, T2 = V.tighten(x, copy.deepcopy(T))
    a = int(T2[0]["words"][2][1] * SR)
    assert len(y) < len(x) and np.abs(y[a + 600:a + int(.35 * SR)]).max() > .25  # the pause is shorter, the word is still there


def test_captions_show_the_script_not_the_listener():
    t = dict(id="S01", t0=0.0, t1=3.0, words=[["people.", .7], ["He", 1.4], ["left.", 1.9]])  # "Fifteen" was heard as "15"
    w = P.every_word(t, "Fifteen people. He just left.")["words"]
    assert [x[0] for x in w] == ["Fifteen", "people.", "He", "just", "left."] and [x[1] for x in w] == sorted(x[1] for x in w)
    shown = " ".join(c["s"].replace("|", " ") for c in P.captions([dict(t, words=w)], 4.0))
    assert shown == "Fifteen people. He just left."


def test_a_crowd_grows_on_its_own_number_not_a_later_one():
    from studio import doc_plan as P
    t = {"words": [["Ten", 0.0], ["thousand", .3], ["people,", .7], ["in", 1.2], ["three", 1.5], ["weeks.", 1.8]]}
    assert P.moment({"do": "crowd"}, {}, t, P.LEAD, P.LEAD + 2.5) < .2


def test_a_real_quote_never_stands_over_someone_else():
    d = D.load("base44")
    assert D.check(d) == []
    line = next(x for x in D.lines(d) if x["id"] == "A03")
    line["show"] = dict(do="scene", who="founder", what="he looks at the window", where="desk", move="he breathes")
    assert any("exact words" in e for e in D.check(d))


def test_the_gate_stops_a_film_with_a_label_on_it():
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "identity", "gate.py")).read()
    assert "a label on the picture" in src and "without its label" not in src
