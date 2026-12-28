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


# ---- 26 Dec 2026: why the studio's own scripts failed
def test_spoken_years_are_years_and_true_lines_survive():
    """"twenty sixteen" was read as 36: every line with a year from 2010 to 2019 was struck out as a false figure."""
    from studio import doc as D
    for t in ("He finished in twenty sixteen.", "By twenty nineteen it was over.", "in nineteen ninety-nine", "in twenty ten", "in the twenty twenties", "until twenty thirty-one"):
        assert D.numbers(t) == set(), t
    assert D.numbers("nineteen thousand dollars") == {19000} and D.numbers("twenty people") == {20} and D.numbers("twenty five hundred") == {2500}
    fx = {"C1": dict(id="C1", claim="He finished his degree in 2016", quote="", date="2016", strong=True)}
    ls, bad = W.tidy([dict(say="He finished his degree in twenty sixteen.", facts=["C1"])], "A", [], fx, keep_bad=True)
    assert len(ls) == 1 and not bad


def test_a_true_figure_finds_its_fact_and_an_invented_one_does_not():
    fx = {"C1": dict(id="C1", claim="Marc shared daily progress on Twitter", quote="", date="2025", strong=True), "C2": dict(id="C2", claim="It took 124 days to reach the first recurring revenue", quote="124 days", date="2025", strong=True)}
    ls, bad = W.tidy([dict(say="It took one hundred twenty-four days to reach that first recurring revenue.", facts=["C1"]), dict(say="He sent ninety emails about recurring revenue.", facts=["C1"])], "A", [], fx)
    assert ls[0]["facts"] == ["C1", "C2"] and len(bad) == 1 and "90" in bad[0]


def test_documentaries_get_no_cartoon_lessons(monkeypatch):
    import json
    from studio import strategist as S
    monkeypatch.setattr(W, "STORY", True)
    assert S.story_look() and "drawer" not in json.dumps(W.learned()).lower() and "animated" not in json.dumps(W.learned()).lower()
    assert "characters on painted sets" not in S.capabilities() and "loop" in S.features() and "character-driven" not in S.identity()
    assert "oak desk" not in W.pictures() and "lamp" not in W.example() and '"do"' not in W.example()


def test_the_judge_is_another_ai_than_the_writer(monkeypatch):
    from studio import ai
    monkeypatch.setattr(ai, "models", lambda k: {"gemini": ["gemini-3.8-flash", "gemini-3.5-flash-lite"], "groq": ["openai/gpt-oss-120b"], "openrouter": ["z-ai/glm-5.3:free"], "nvidia": ["moonshotai/kimi-k3.1-pro"]}.get(k, []))
    for k in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "NVIDIA_API_KEY"):
        monkeypatch.setenv(k, "x")
    monkeypatch.delenv("LOCAL_LLM_URL", raising=False)
    used = []
    monkeypatch.setattr(ai, "_openai_style", lambda url, key, m, *a, **k: used.append(m) or '{"a": 1}')
    monkeypatch.setattr(ai, "_gemini", lambda m, *a, **k: used.append(m) or '{"a": 1}')
    ai._spent.clear(), ai._rest.clear()
    ai.generate("mark this", want_json=True, strong=True, job="judge")
    ai.generate("write this", want_json=True, strong="best")
    assert used == ["z-ai/glm-5.3:free", "gemini-3.8-flash"]
    monkeypatch.setattr(ai, "models", lambda k: {"gemini": ["gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite"], "groq": ["openai/gpt-oss-120b"]}.get(k, []))
    ai.generate("mark this", want_json=True, strong=True, job="judge")
    assert used[-1] == "gemini-3.5-flash"  # never the model that can't tell good from bad, nor the one that writes


def test_the_judges_doubts_are_settled_by_the_fact_checker(monkeypatch):
    from studio import audit
    doc = dict(chapters=[dict(lines=[dict(id="A01", say="He sold it in June.", facts=["C1"]), dict(id="A02", say="He wept.", facts=["C1"])])])
    fx = {"C1": dict(id="C1", claim="Sold in June 2025", quote="", date="2025-06", source="reputable")}
    monkeypatch.setattr(audit, "confirm", lambda items, facts: {(x["id"], x["n"]): dict(right=x["id"] == "A02", fix="") for x in items})
    J = W.settle(dict(wrong=["A01: sold in June", "A02: he wept"]), doc, fx)
    assert J["wrong"] == ["A02: he wept"]


def test_the_writer_knows_who_says_so_and_what_nobody_knows():
    assert W.whose(dict(url="https://www.techcrunch.com/x", source="reputable", also=["https://globes.co.il/a"])) == "reported by techcrunch.com, also on 1 other site"
    assert W.whose(dict(url="https://a.com", source="primary", first_person=True)) == "their own claim"
    u = W.unknown(dict(gaps=["money now"], sheets={"growth": dict(phase="growth", gaps=["profit?"], conflicts=[dict(about="users", chosen="10,000", rejected="12,000")])}))
    assert "money now" in u and "profit?" in u and "disagree about users" in u


def test_real_pages_are_marked_where_the_script_rests_on_them():
    pages = [dict(ref="P1", url="https://a.com/", find="", about=""), dict(ref="P2", url="https://b.com/x", find="it made five", about="", fact="C2")]
    doc = dict(chapters=[dict(lines=[dict(id="A01", say="x", facts=["C1"], show=dict(do="desk")), dict(id="A02", say="y", facts=["C2"], show=dict(do="desk"))])])
    assert W.evidence(doc, pages) == 1 and doc["chapters"][0]["lines"][1]["show"] == dict(do="page", url="https://b.com/x", find="it made five")


def test_the_first_draft_is_written_in_one_breath_and_only_bad_chapters_again(monkeypatch, tmp_path):
    from studio import ai, audit
    fx = {"C001": dict(id="C001", claim="He sold his app in June 2025 for 80 million dollars", quote="", date="2025-06", strong=True, url="https://a.com/x", phase="launch", source="reputable")}
    O = dict(title="T", question="Q", home="https://a.com/", chapters=[dict(title=t, turn="x", time="dawn", mood="low", words=60) for t in ("One", "Two")])
    asked = []
    monkeypatch.setattr(W, "gen", lambda p, **k: asked.append(p) or dict(chapters=[]))
    W.whole(dict(subject="Bo", product="App"), "facts", O, [dict(ref="P1", url="https://a.com/x", find="", about="")], dict(text="lesson one"), "")
    assert "exactly 2 chapters" in asked[0] and "lesson one" in asked[0] and "NOT KNOWN" in asked[0]


def test_a_free_model_whose_answers_are_always_cut_off_is_left_alone(monkeypatch):
    """26 Dec 2026: the research asked one model 70 times and threw 70 half answers away: two hours."""
    from studio import ai
    monkeypatch.setattr(ai, "models", lambda k: {"nvidia": ["glm"], "cloudflare": ["good"]}.get(k, []))
    monkeypatch.setattr(ai, "_cf", lambda: ("x", "y"))
    for k in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "LOCAL_LLM_URL"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("NVIDIA_API_KEY", "x")
    used = []

    def answer(url, key, m, *a, **k):
        used.append(m)
        ai.last_finish = "length" if m == "glm" else "stop"
        return '{"a": ' if m == "glm" else '{"a": 1}'
    monkeypatch.setattr(ai, "_openai_style", answer)
    ai._cut.clear(), ai._rest.clear(), ai._spent.clear()
    for _ in range(8):
        assert ai.generate("x", want_json=True, job="bulk") == {"a": 1}
    assert used.count("glm") <= 3
    ai._cut.clear(), ai._rest.clear()


def test_every_kind_of_google_model_gets_its_place(monkeypatch):
    """27 Dec 2026: four full models filled the list, Flash-Lite (the big allowance) was never asked, and small questions used up the writer's few."""
    from studio import ai
    names = ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash", "gemini-2.5-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-4-hydrogen", "gemini-helium", "gemini-4-carbon"]
    monkeypatch.setattr(ai, "_get", lambda *a, **k: {"models": [{"name": "models/" + n, "supportedGenerationMethods": ["generateContent"]} for n in names]})
    monkeypatch.setattr(ai, "_live", {})
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    for k in ("GROQ_API_KEY", "OPENROUTER_API_KEY", "NVIDIA_API_KEY", "LOCAL_LLM_URL"):
        monkeypatch.delenv(k, raising=False)
    got = ai.models("gemini")
    assert "gemini-3.5-flash-lite" in got and "gemini-4-hydrogen" in got and "gemini-4-carbon" not in got
    used = []
    monkeypatch.setattr(ai, "_gemini", lambda m, *a, **k: used.append(m) or '{"a": 1}')
    ai._spent.clear(), ai._rest.clear()
    ai.generate("a small question", want_json=True)
    ai.generate("find his blog", search=True)
    ai.generate("look", images=[b"x"])
    ai.generate("write", want_json=True, strong="best")
    ai.generate("mark", want_json=True, strong=True, job="judge")
    assert used == ["gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-helium", "gemini-4-hydrogen"]
    ai.generate("right?", want_json=True, strong="best", job="facts")
    assert used[-1] == "gemini-3.8-flash"  # the fact checker leaves the best writer his questions
    ai.generate("compare", want_json=True, strong=True, job="check")
    assert used[-1] == "gemini-3.5-flash-lite"  # and so does his assistant
    ai._spent.add(("gemini", "gemini-helium"))
    ai.generate("write", want_json=True, strong="best")
    assert used[-1] == "gemini-3.8-flash"  # the story goes on when the best is used up
    try:
        ai.generate("plan it anew", want_json=True, strong="top")
        raise AssertionError("a lesser writer took the place of the best")
    except ai.AIUnavailable as e:
        assert "used up earlier" in str(e)
    ai._spent.clear()


def test_a_flat_draft_is_planned_anew_once_by_the_best_writer(monkeypatch):
    from studio import ai
    monkeypatch.delenv("LOCAL_LLM_URL", raising=False)
    monkeypatch.setattr(ai, "models", lambda k: ["gemini-3.8-flash", "gemini-4-helium"] if k == "gemini" else [])
    flat = dict(outline={}, chapters={"0": []}, judge=dict(ok=False))
    assert W.renew(flat) and W.renew(dict(flat, pen="gemini:gemini-3.6-flash"))
    assert not W.renew(dict(flat, renewed=True)) and not W.renew(dict(flat, pen="gemini:gemini-4-helium")) and not W.renew(dict(flat, judge=dict(ok=True))) and not W.renew({})
    monkeypatch.setattr(ai, "models", lambda k: ["gemini-3.8-flash"] if k == "gemini" else [])
    assert not W.renew(flat)


def test_a_short_leaves_the_writers_questions_to_a_film(monkeypatch):
    from studio import conductor as C
    st = dict(videos=dict(a=dict(step="waiting_retry", retry_step="doc_write", kind="doc_short"), b=dict(step="waiting_retry", retry_step="doc_write")))
    assert C.film_needs_pen(st)
    monkeypatch.setattr(C, "NOW", "2026-12-28T10:30:00Z")
    st["videos"]["b"] = dict(step="waiting_retry", retry_step="doc_prepare", retry_at="2026-12-29T08:06:00Z")
    assert not C.film_needs_pen(st)  # (the film waits until tomorrow: today's questions are free)
    monkeypatch.setattr(C, "NOW", "2026-12-29T08:07:00Z")
    assert C.film_needs_pen(st)
    st["videos"]["b"] = dict(step="film_review")
    assert not C.film_needs_pen(st)
