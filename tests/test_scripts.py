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
GOOD = dict(who="Ann", what="w", learned="ask less at first", clear=8, complete=9, worth=8, told=8, stop=8, held_back="", sells=False, unexplained=[], fix="")
PACK = dict(titles=["Why nobody finished her sign-up form", "She earned $900,000 in a day"], thumbs=[], open="Hardly anybody got to the end of her form. Then she watched one of them try, and made $900,000 that day.",
            about="Ann had a tool that keeps bills in order, and people left in the middle of the form. " * 2 + "Subscribe for more.", tags=["Paperly", "sign up form", "why people leave", "bills app", "Paperly", "small business"], hashtags=["paperly", "#small business", "#ai", "#x1"])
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
                                             "You scroll through YouTube Shorts": [TEASER, GOOD], "You package films": PACK, "You are the art director": {}}, seen))
    W.main("x")
    d = json.loads((desk / "episodes/x/doc.json").read_text())
    log = json.loads((desk / "episodes/x/doc_log.json").read_text())
    assert D.is_short(d) and d["chapters"] == [] and log["problems"] == [] and d["short"]["stranger"]["ok"] and len([x for x in seen if "art director" not in x]) == 5  # (no usable picture list: the Short is finished all the same)
    assert D.check(d, research(30)) == []
    assert d["tags"] == ["paperly", "sign up form", "why people leave", "bills app", "small business"] and d["hashtags"] == ["#paperly", "#smallbusiness", "#ai"]
    assert d["open"] == "Hardly anybody got to the end of her form." and "Subscribe" not in d["about"]  # (a figure nobody says in the film never gets into the text around it)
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


# ---- 30 Dec 2026: hardly anybody was shown our films. Packaging and Shorts made for one story, not from a mould
def board_doc(lines=("He sold his app for eighty million dollars.", "Six months later nobody could log in any more.", "The bill for the computers had eaten the money.")):
    return dict(slug="x", name="Ann Lee", product="Paperly", title="T", chapters=[], format="short", short=dict(lines=[dict(id=f"S0{k}", say=s) for k, s in enumerate(lines, 1)]))


def picture(on="", **k):
    return dict(on=on, see="A till receipt as wide as a road rolls down a long marble staircase towards the camera, seen from low down in hard morning light", **k)


def test_a_picture_list_is_checked_and_becomes_jobs_and_shots(tmp_path, monkeypatch):
    from studio import board
    d = board_doc()
    b = dict(style="Miniature sets photographed like a film, warm hard light, deep red and brass", thumbs=[], short=dict(
        S01=[picture(big="$80M"), picture("eighty million")], S02=[picture(big="$5M"), picture("not said here"), picture("nobody could")], S03=[picture(turn=True), picture("eaten the")]))
    assert board.check(b, d) == []
    assert [len(b["short"][k]) for k in ("S01", "S02", "S03")] == [2, 2, 2]  # words that don't stand in the line: that picture is left out
    assert b["short"]["S01"][0]["big"] == "$80M" and b["short"]["S02"][0]["big"] == ""  # only a figure that has been spoken
    bad = dict(b, short={k: [dict(p) for p in v] for k, v in b["short"].items()})
    bad["short"]["S03"][0]["see"] = "Ann Lee holds a sign that says CLOSED in front of an empty shop in the rain at night, seen from across the street"
    assert len(board.check(bad, d)) == 2  # the real person, and written words

    monkeypatch.setattr(board, "ROOT", str(tmp_path))
    (tmp_path / "episodes" / "x").mkdir(parents=True)
    board.check(b, d)
    said = D.key([x["say"] for x in d["short"]["lines"]])
    (tmp_path / "episodes/x/board.json").write_text(json.dumps(dict(b, said=said)))
    js = board.jobs("x", d)
    assert js and all(j["type"] == "scene" and j["tall"] and "No text" in j["prompt"] for j in js)
    assert board.short_plan("x", d, str(tmp_path)) is None  # nothing painted: the Short is made the way it was
    (tmp_path / "scenes").mkdir()
    for j in js:
        (tmp_path / "scenes" / f"{j['id']}.png").write_text("")
    p = board.short_plan("x", d, str(tmp_path))
    assert [s.get("on") for s in p["S01"]] == [None, "eighty million"] and p["S03"][0]["a"]["hit"] == 1 and all(s["a"]["pure"] for v in p.values() for s in v)
    d["short"]["lines"][0]["say"] = "Other words."
    assert board.jobs("x", d) == [] and board.short_plan("x", d, str(tmp_path)) is None  # written anew: these pictures belong to other words


def test_description_and_tags_belong_to_the_film():
    from studio import describe, upload
    sb = D.storyboard(dict(film(300, 3), open="Why did it break?", about="What happened.", tags=["paperly", "bills"], hashtags=["#paperly", "#ai"]))
    t = describe.default_template(sb)
    assert t.index("Why did it break?") < t.index("What happened.") < t.index("{chapters}") and "#paperly #ai" in t and "Chapter" not in t.replace("CHAPTERS", "")
    title, body = upload.short_text(sb, "The app nobody could log in to", "abc")
    assert title == "The app nobody could log in to" and "youtu.be/abc" in body and "#shorts" in body


def test_words_come_two_or_three_at_a_time():
    sys.path.insert(0, os.path.join(ROOT, "reel"))
    import film as F
    w = [["He", 0.0], ["sold", .3], ["his", .5], ["app.", .8], ["Extraordinarily", 1.4], ["fast", 2.2]]
    c = F.pops([dict(words=w)], 3.0, .2)
    assert [x["s"] for x in c] == ["He sold his", "app.", "Extraordinarily", "fast"] and all(a["t1"] <= b["t0"] + .001 for a, b in zip(c, c[1:])) and all(len(x["at"]) == len(x["s"].split()) for x in c)


def test_the_film_gets_its_own_pictures_and_the_director_leaves_those_lines_alone(tmp_path, monkeypatch):
    from studio import board
    sys.path.insert(0, os.path.join(ROOT, "reel"))
    import direct
    d = film(600, 3)
    ids = [x["id"] for x in D.lines(d)]
    f = {i: [picture(move="paper slides")] for i in ids[1:]}
    assert any("too alike" in x for x in board.check_film(f, d)[1])  # (one picture shown thirty times: 'brass' stood in 33 of 34 on the first try-out)
    word = lambda k: "".join(chr(97 + (k * 7 + j * 5) % 26) for j in range(7))  # noqa: E731
    f = {i: [dict(on="", see=f"A woman {word(k + 9)} {word(k)} {word(k + 60)} from the {word(k + 120)} beside a {word(k + 180)}, seen from above in the last light of the day", move="paper slides")] for k, i in enumerate(ids[1:])}
    out, bad = board.check_film(f, d)
    assert not {c["lines"][0]["id"] for c in d["chapters"]} & set(out)  # a real page stays a real page
    assert bad == [] and sum(bool(p["move"]) for v in out.values() for p in v) == board.MOVES_FILM and sum(map(len, out.values())) <= board.FILM
    assert board.check_film({ids[1]: [picture()]}, d)[1]  # far too few
    monkeypatch.setattr(board, "ROOT", str(tmp_path))
    monkeypatch.setattr(board.D, "save", lambda *a: None)
    monkeypatch.setattr(board.D, "load", lambda s: d)
    monkeypatch.setattr(board, "styles", lambda *a: [])
    (tmp_path / "episodes" / "x").mkdir(parents=True)
    ends = [1]

    def gen(q, **k):
        if "You are the art director of a documentary" in q:
            if ends:
                ends.pop()
                raise board.ai.AIUnavailable("used up")
            return dict(film=f)
        n.append(1)
        return dict(style="Paper theatre in warm evening light, cut edges visible, deep green and brass", short={x["id"]: [picture(), picture("he said")] for x in d["short"]["lines"]},
                    thumbs=[dict(picture(), words=w, side="left", face="slab") for w in ("HE SAID NO", "AGAIN?", "ONE|CALL")])
    n = []
    monkeypatch.setattr(board.ai, "generate", gen)
    board.make("x", parts=("film", "short", "thumb"))  # (the second-best free AI takes over within the same go)
    b = board.load("x")
    assert len(n) == 1 and b["film"] and "half" not in b and [t["words"] for t in d["thumbs"]] == ["HE SAID NO", "AGAIN?", "ONE|CALL"]
    js = board.jobs("x", d)
    assert {bool(j["tall"]) for j in js} == {True, False} and sum("thumb" in j for j in js) == 3 and sorted(j["animate"] for j in js if j.get("animate")) == [1, 2, 3, 4, 5]
    assert all(j["still"] is False if "still" in j else True for j in js)
    assert board.film_plan("x", d, str(tmp_path)) == {}
    (tmp_path / "scenes").mkdir()
    for j in js:
        (tmp_path / "scenes" / f"{j['id']}.png").write_text("")
    own = board.film_plan("x", d, str(tmp_path))
    assert set(own) == set(b["film"]) and all(s["do"] == "clip" for v in own.values() for s in v)
    q = direct.prompt(d, "One", D.lines(d)[:4], {x["id"]: ([], 4.0) for x in D.lines(d)}, dict(idea="x"), [], {}, {}, set(), False, own=own)
    assert q.count("A PAINTED PICTURE IS SHOWN HERE") == len([i for i in ids[:4] if i in own])


def test_a_number_of_people_never_becomes_a_sum_of_money():
    said = ["Over fifty thousand people used it.", "It cost her eighty thousand dollars in a year.", "He raised $11 million."]
    assert D.false_money("$50,000|DRAIN", said) == ["$50,000"] and D.false_money("$50K LOST", said) == ["$50K"]
    assert D.false_money("$80K GONE", said) == [] and D.false_money("$11M", said) == [] and D.false_money("50,000 USERS", said) == []


def test_figures_in_captions_and_a_camera_that_moves_through_a_picture(tmp_path):
    sys.path.insert(0, os.path.join(ROOT, "reel"))
    import film as F
    say = lambda s: [w for w, _ in F.figured([(w, i * .3) for i, w in enumerate(s.split())])]  # noqa: E731
    assert say("So in twenty twenty-six, she killed it.") == ["So", "in", "2026,", "she", "killed", "it."]
    assert say("Over fifty thousand people, thirty-eight billion dollars") == ["Over", "50,000", "people,", "38 billion", "dollars"]
    assert say("Two of three, tens of thousands, one point five million") == [*"Two of three, tens of thousands,".split(), "1.5 million"]
    cv2, np = pytest.importorskip("cv2"), pytest.importorskip("numpy")
    import camera
    im = np.zeros((1280, 704, 3), "u1") + 90
    im[400:900, 200:500] = (40, 40, 220)
    im[::40] = 160
    im[:60] = 255  # a white bar the painter left
    d = np.zeros((1280, 704), "u1")
    d[400:900, 200:500] = 255
    cv2.imwrite(str(tmp_path / "a.png"), im), cv2.imwrite(str(tmp_path / "a_depth.png"), d)
    assert F.bars(str(tmp_path / "a.png")).startswith("crop=704:12")
    f = camera.shot(str(tmp_path / "a.png"), str(tmp_path / "a_depth.png"), str(tmp_path / "o"), .4, tall=True)
    a, b = cv2.imread(f[0]), cv2.imread(f[-1])
    assert a.shape == (2036, 1144, 3) and np.abs(a.astype(int) - b).mean() > 1
    assert camera.shot(str(tmp_path / "a.png"), str(tmp_path / "none.png"), str(tmp_path / "p"), .4) is None  # no depth: zoomed as before


def test_drawn_shots_stand_before_the_films_own_pictures(tmp_path):
    sys.path.insert(0, os.path.join(ROOT, "reel"))
    import film as F
    Image = pytest.importorskip("PIL.Image")
    (tmp_path / "scenes").mkdir()
    for i in ("a", "b"):
        Image.new("RGB", (128, 70), (200, 180, 90)).save(tmp_path / "scenes" / f"{i}.png")
    S = [dict(do="clip", a=dict(still="a", pure=1), t0=0, t1=3, mode="dark"), dict(do="bars", a={}, t0=3, t1=6, mode="light"), dict(do="page", a={}, t0=9, t1=12, mode="light"),
         dict(do="clip", a=dict(still="b", pure=1), t0=12, t1=15, mode="dark")]
    F.behind(S, str(tmp_path), str(tmp_path))
    assert S[1]["back"].endswith("back_a.jpg") and S[2]["back"].endswith("back_b.jpg") and S[1]["mode"] == "dark" and "back" not in S[0]
    assert sum(Image.open(S[1]["back"][7:]).convert("L").resize((1, 1)).getdata()) < 60  # dark enough for white words


# ---- 31 Dec 2026: the first script about a company the papers write about
def test_decimals_halves_and_trillions_are_read():
    n = D.numbers
    assert n("it rose to seven and a half billion") == {7.5e9} and n("six point six billion dollars") == {6.6e9} == n("$6.6 billion")
    assert n("one point four trillion dollars") == {1.4e12} == n("$1.4 trillion") and n("one hundred fifty-seven billion") == {157e9} and n("nineteen point one eight billion") == {19.18e9}
    assert n("a billion and a half") == {1.5e9} and n("half a trillion") == {5e11} and n("In twenty twenty-six, at that point, six people left") == set()
    assert D.ADVICE.search("Nvidia would guarantee the lease") is None and D.ADVICE.search("guaranteed income")
    assert D.false_money("$1.4T", ["He named one point four trillion dollars."]) == [] and D.false_money("$1T", ["He named one point four trillion dollars."]) == ["$1T"]


def test_the_day_of_a_report_is_not_the_day_of_the_event():
    from studio import audit
    c = dict(id="C1", claim="He named a sum.", page_date="2026-07-22", date="", url="https://ideas@qz.com/x", source="reputable")
    p = audit.pool([dict(facts=["C1"])], dict(C1=c))[0]
    assert "not known" in p["date"] and p["published_by"] == "qz.com" and audit.day(dict(c, date="2026-02")) == "2026-02"
    assert "day not known" in W.facts(dict(claims=[dict(c, strong=True, phase="now")]))


# ---- 1 Jan 2027: half of the day's free questions went into lines that were true
def test_honest_rounding_ranges_and_differences_may_stand():
    ok = lambda s, *h, years=(): all(D.figure_ok(v, s, set(h), years) for v in D.numbers(s))  # noqa: E731
    assert ok("Nearly four billion dollars.", 3.7e9) and ok("Over ten billion went to Microsoft.", 10.59e9) and ok("fifty to sixty billion dollars", 50e9, 60e9)
    assert ok("Fifty billion coming in, forty-five burning out.", 50e9, 45e9) and ok("That left six hundred fifty billion open.", 750e9, 100e9) and ok("Fourteen years later.", years={2012, 2026})
    assert not ok("Four billion dollars.", 3.7e9) and not ok("Over ten billion.", 7.5e9) and not ok("Nearly nine billion.", 6e9) and not ok("Fifty percent of them left.", 50e9)
    assert not ok("$50,000 a month", 7000)


def test_the_editor_may_take_a_whole_chapter_out():
    ch = {str(i): [dict(id=f"{W.LETTERS[i]}{k:02d}", say=f"line {i} {k}") for k in (1, 2)] for i in range(7)}
    P = dict(outline=dict(chapters=[dict(title=f"T{i}") for i in range(7)]), chapters=ch)
    J = dict(drop=[3, 6])
    assert W.drop(P, J, W.LETTERS) == {0: 0, 1: 1, 3: 2, 4: 3, 6: 4}
    assert [c["title"] for c in P["outline"]["chapters"]] == ["T0", "T1", "T3", "T4", "T6"] and P["chapters"]["4"][1] == dict(id="E02", say="line 6 2")
    assert W.drop(P, dict(drop=[2]), W.LETTERS) == {i: i for i in range(5)}  # five stay
