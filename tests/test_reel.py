"""The story engine (reel/): every picture it can be asked for exists, no figure is shown that nobody said, a film never waits
for an AI, two films in a row never look alike, and the studio's steps lead through it."""
import json
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
pytest.importorskip("numpy")
from reel import direct as X  # noqa: E402
from reel import film as F  # noqa: E402
from studio import doc as D  # noqa: E402

JS = open(os.path.join(ROOT, "reel", "scenes.js")).read() + open(os.path.join(ROOT, "reel", "scenes2.js")).read()
DOC = D.load("base44")


def spoken(say, a=0.0):
    return [[w, round(a + .36 * i, 2)] for i, w in enumerate(say.split())]


def shot(do, a, say, facts=""):
    s = dict(do=do, a=a)
    return X.check_shot(s, say, say, spoken(say), 5.0, {}, {}, facts), s


def test_every_picture_in_the_vocabulary_can_be_drawn():
    drawn = set(re.findall(r"^S\.(\w+) = ", JS, re.M))
    assert set(X.VOC) <= drawn
    for k, v in X.VOC.items():
        assert set(v["need"]) <= set(v["a"]) and set(v["ex"]) <= set(v["a"]), k


def test_an_invented_figure_is_refused_and_a_spoken_one_is_not():
    say = "Six months later he sold it for eighty million dollars in cash."
    assert not shot("number", dict(pre="$", n=80000000, at="million"), say)[0]
    assert any("isn't said" in b for b in shot("number", dict(pre="$", n=90000000), say)[0])
    assert any("isn't said" in b for b in shot("say", dict(text="Sold for $95M"), say)[0])
    assert not shot("say", dict(text="Sold in 2025"), say, facts="sold in June 2025")[0]  # (it stands in the line's own source)


def test_a_cue_must_be_spoken():
    say = "He called the bank and they said no."
    assert not shot("press", dict(text="Call", at="called"), say)[0]
    assert any("isn't spoken" in b for b in shot("press", dict(text="Call", at="telephone"), say)[0])


def test_quotes_must_be_word_for_word():
    say = "He said: I had no idea what I was doing."
    assert not shot("quote", dict(text="I had no idea what I was doing.", who="A founder"), say)[0]
    assert shot("quote", dict(text="I never knew what I did.", who="A founder"), say)[0]


def test_unknown_things_are_taken_out_not_drawn():
    bad, s = shot("say", dict(text="Hello there", colour="pink"), "Hello there everybody")
    assert not bad and "colour" not in s["a"] and s["mode"] == "light"
    assert shot("hologram", {}, "x")[0]


@pytest.mark.parametrize("c", ["#ff5b1f", "#ffee00", "#00ff88", "#101050", "#ffffff", "nonsense", "#cc88ff"])
def test_colours_always_stay_readable(c):
    for g in X.GROUNDS:
        w = X.world(c, g)
        assert X.contrast(w["accent"], "#ffffff") >= 2.7 and X.contrast(w["accent"], w["dark"]["bg"]) >= 3
        assert X.contrast(w["light"]["ink"], w["light"]["bg"]) > 12 and X.contrast(w["light"]["dim"], w["light"]["bg"]) > 3.9


def test_two_films_in_a_row_never_look_alike():
    past = []
    for n in range(12):  # no AI at all: the rule finds a new look each time
        _, w, _ = X.own_world(lambda q: 1 / 0, dict(DOC, slug=f"film-{n}"), past)
        assert not X.too_alike(w, past)
        past.append(dict(w, slug=f"film-{n}"))


def test_a_film_can_be_planned_without_any_ai(tmp_path, monkeypatch):
    T, t = [], 0.0
    for x in D.lines(DOC):
        ws = spoken(x["say"], t)
        T.append(dict(id=x["id"], t0=t, t1=ws[-1][1] + .4, words=ws))
        t = ws[-1][1] + .85
    (tmp_path / "voice.json").write_text(json.dumps(dict(lines=T)))
    monkeypatch.setattr(X, "ROOT", str(tmp_path))
    monkeypatch.setattr(X, "WORLDS", str(tmp_path / "w.json"))
    monkeypatch.setattr(X.D, "load", lambda s: DOC)
    P = X.direct("base44", str(tmp_path), str(tmp_path), ask=lambda q: 1 / 0)
    assert set(P["lines"]) == {x["id"] for x in D.lines(DOC)} and all(P["lines"].values())
    says = {x["id"]: x["say"] for x in D.lines(DOC)}
    fx = D.facts_of(json.load(open(os.path.join(ROOT, "episodes", "base44", "research.json"), encoding="utf-8")))
    src = {x["id"]: " ".join(str(fx[f].get("claim")) for f in x.get("facts", []) if f in fx) for x in D.lines(DOC)}
    for i, ss in P["lines"].items():
        for s in ss:
            bad = X.check_shot(json.loads(json.dumps(s)), says[i], says[i], spoken(says[i]), 9, {}, {}, src[i])
            whole = s["do"] == "say" and s["a"]["text"].replace("|", " ").lower() in says[i].lower() and len(s["a"]["text"].replace("|", " ").split()) <= 14
            assert not [b for b in bad if not (whole and b.startswith("say.text: "))], (i, s)  # (a whole sentence may be a little longer: better than one broken off)


def test_cues_are_found_by_word_and_by_count():
    ws = spoken("He pays influencers. Nothing. He pays for ads. Nothing.")
    assert F.find(ws, "nothing", 0) == ws[3][1] and F.find(ws, "nothing#2", 0) == ws[8][1]
    assert F.find(ws, "pays for", 0) == ws[5][1] and F.find(ws, "salary", 0) is None and F.find(ws, 1.5, 10) == 11.5


def test_the_conductor_sends_a_story_film_through_the_engine(monkeypatch):
    from studio import conductor as C
    wrote, ran = {}, []
    monkeypatch.setattr(C, "write_file", lambda p, t: wrote.update({p: t}))
    monkeypatch.setattr(C, "commit_push", lambda m: None)
    monkeypatch.setattr(C, "dispatch", lambda wf, *a, **k: ran.append(wf) or 1)
    v = dict(look="story", step="doc_paint", title="x", history=[], kind="long")
    assert C.documentary(v)
    v["fails"] = 1
    C.count_failure(v, "some-film")  # the painted scenes failed twice: the film is made without them
    assert ran == ["reel.yml"] and wrote["episodes/REEL"].splitlines()[:3] == ["some-film", "ai", "film"] and v["step"] == "doc_cut"
    v = dict(look="documentary", step="doc_cut", history=[], kind="long")
    C.start_doc(dict(videos=dict(a=v)), "a", "doc_cut")
    assert ran[-1] == "doc_cut.yml"


def test_a_real_film_waits_for_the_free_ai_and_goes_on_where_it_stopped(tmp_path, monkeypatch):
    T, t = [], 0.0
    for x in D.lines(DOC):
        ws = spoken(x["say"], t)
        T.append(dict(id=x["id"], t0=t, t1=ws[-1][1] + .4, words=ws))
        t = ws[-1][1] + .85
    (tmp_path / "voice.json").write_text(json.dumps(dict(lines=T)))
    monkeypatch.setattr(X, "ROOT", str(tmp_path))
    monkeypatch.setattr(X, "WORLDS", str(tmp_path / "w.json"))
    monkeypatch.setattr(X.D, "load", lambda s: DOC)

    class AIUnavailable(Exception):
        pass
    asked = []

    def ask(q):
        asked.append(q)
        if "art director" in q:
            return dict(idea="a", accent="#0a7d5a", ground="cool", texture="grid", motif="crop", radius=4)
        if len(asked) > 2:
            raise AIUnavailable("used up")
        return {"lines": {x["id"]: [dict(do="say", a=dict(text=" ".join(x["say"].split()[:4])))] for x in D.lines(DOC) if f"{x['id']} (" in q}}
    with pytest.raises(X.Waiting):
        X.direct("base44", str(tmp_path), str(tmp_path), ask=ask, wait=True, rounds=1)
    kept = json.loads((tmp_path / "episodes" / "base44" / "reel" / "plan_progress.json").read_text())
    assert len(kept["got"]) == 1 and kept["world"]["texture"] == "grid"
    assert len(X.batches(DOC["chapters"])) <= 5


def test_a_unit_behind_a_whole_number_is_taken_off():
    bad, s = shot("number", dict(pre="$", n=80000000, post="M"), "It was sold for eighty million dollars.")
    assert not bad and "post" not in s["a"]
    assert shot("number", dict(pre="$", n=80, post=" billion"), "It was sold for eighty million dollars.")[0]
    assert shot("team", dict(n=1, of=1, label="One man"), "One man did it.")[1]["a"]["of"] == 7


def test_the_plans_that_are_there_show_only_proven_figures(monkeypatch):
    assert X.unproven("base44") == [] and X.unproven("base44", True) == []
    real = json.load
    P = json.load(open(os.path.join(ROOT, "episodes", "base44", "reel", "plan.json"), encoding="utf-8"))
    P["lines"]["F07"][-1]["a"]["plan"] = "12 months"  # (26 Dec 2026: a person's own slip, on screen for five seconds)
    monkeypatch.setattr(X.json, "load", lambda f: P if f.name.endswith("plan.json") else real(f))
    assert X.unproven("base44") == ['F07: "12 months"']


def test_a_film_keeps_the_look_it_began_with(tmp_path, monkeypatch):
    """26 Dec 2026: film 1 had no look noted; a change of settings would have changed it half way."""
    from studio import conductor as C, doc_plan as P
    monkeypatch.setattr(C, "todays_look", lambda: "story")
    v = dict(kind="long", step="doc_cut", film_tag="film-a-1", history=["2026-12-25T11:03:43Z doc_prepare"])
    assert C.documentary(v) and v["look"] == "documentary"
    v = dict(kind="long", step="research", history=["2026-12-27T00:00:00Z research"])
    assert C.documentary(v) and v["look"] == "story"
    v = dict(kind="long", step="done", film_tag="film-b-1", history=["2026-12-13T00:00:00Z write"])
    assert not C.documentary(v) and v["look"] == "cartoon"
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "settings.json").write_text('{"look": "story"}')
    (tmp_path / "data" / "state.json").write_text(json.dumps(dict(videos=dict(a=dict(history=["x doc_prepare"]), b=dict(history=["x research"])))))
    monkeypatch.setattr(P, "ROOT", str(tmp_path))
    assert P.look_of("a") == "documentary" and P.look_of("b") == "story"


def test_small_slips_of_the_director_cost_no_question():
    """29 Dec 2026: the day's free questions ran out in the middle of a film's plan; seven of fifteen had gone on slips like these."""
    line = "She paid the bill for strangers, twenty-four hours a day, and nobody told her."
    assert X.exact("paid the bill for strangers", line) == "paid the bill for strangers"
    assert X.exact("She paid the bill for some strangers", line) == "She paid the bill for strangers"
    assert X.exact("The company made a fortune", line) is None
    ws = [["Then", 0.], ["silence.", .5]]
    P = {"A01": [dict(do="say", a=dict(text="Then silence"))]}
    bad, last = X.check_part(P, [dict(id="A01", say="Then silence.")], {"A01": (ws, 1.2)}, ["page"], {}, {}, set())
    assert not bad and P["A01"] == [] and last == ["page"]


def test_corrections_go_to_the_model_with_the_big_allowance(monkeypatch, tmp_path):
    import inspect
    src = inspect.getsource(X.direct)
    assert "(mend if r else ask)" in src and "strong" not in src.split("def mend")[1].split("mend = ")[0]


def test_a_still_called_a_clip_is_still_shown():
    s = dict(do="clip", a=dict(clip="s1"))
    assert not X.check_shot(s, "She writes.", "She writes.", [["She", 0.], ["writes.", .4]], 3, {"s1": dict(kind="still", what="writing")}, {}) and s["a"].get("still") == "s1" and "clip" not in s["a"]


def test_colours_are_written_in_full():
    """'#fff' + '66' is no colour: a crowd on a coloured ground crashed the whole film (found in a rehearsal, 29 Dec 2026)."""
    kit = open(os.path.join(ROOT, "reel", "kit.js"), encoding="utf-8").read()
    part = kit[kit.index("function vars("):kit.index("style.setProperty")]
    assert '"#fff"' not in part and "catch (e) { const m = `shot" in kit


def test_what_falls_is_drawn_falling():
    a = dict(a="Simple login", b="Team signups", ka=.75, kb=.2)
    X.falls(a, "Then a login change sent new team signups falling.")
    assert a["kb"] < 0 < a["ka"]
    b = dict(a="Income", b="Costs", ka=.5, kb=.9)
    X.falls(b, "Income grew, but costs grew faster.")
    assert b["ka"] > 0 and b["kb"] > 0


def test_a_page_is_marked_only_where_it_proves_the_line():
    assert X.proves("The review covered 286 skills", "We looked at them all. The review covered 286 skills. We published revisions")
    assert not X.proves("The review covered 286 skills", "She was chief product officer three times")


def test_a_plain_line_is_never_broken_off():
    t = "She says that was all she hoped this project would cover."
    s = X.by_rule(dict(id="B02", say=t), [["She", 0.]], 4, ["page"], {}, {}, set())[0]
    assert s["a"]["text"].replace("|", " ") == t
