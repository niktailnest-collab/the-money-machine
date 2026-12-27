"""The checking skills handed over on 26 Dec 2026: source check, watching every shot, comparing stories, the exam."""
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai, audit, doc_cut, exam, research, search, watch  # noqa: E402

FX = {"C1": dict(id="C1", claim="They were three friends around one table", quote="we were three friends around one table", date="2025"),
      "C2": dict(id="C2", claim="He put in about $8,000", quote="I invested around $8,000", date="2025")}


def _judge(monkeypatch, marks, fixes=None, forget=()):
    """marks: {line text: [(words, kind)]}; fixes: {words: new line, or None = the second look says the mark is wrong}"""
    asked = []

    def gen(prompt, **k):
        if "THE MARKED LINES" in prompt:
            items = json.loads(prompt.split("THE MARKED LINES:\n")[1].split("\n\nA mark is RIGHT")[0])
            return {"marks": [dict(id=m["id"], n=m["n"], right=(fixes or {}).get(m["marked"]) is not None, fix=(fixes or {}).get(m["marked"]) or "") for m in items]}
        if "not_supported" in prompt:
            return {"lines": []}
        items = json.loads(prompt.split("counts as well):\n")[1].split("\n\nFor every line")[0])
        asked.append([x["id"] for x in items])
        return {"lines": [dict(id=x["id"], extra=[dict(words=w, kind=q) for w, q in marks.get(x["line"], [])]) for x in items if x["id"] not in forget]}
    monkeypatch.setattr(ai, "generate", gen)
    return asked


def test_a_line_that_says_too_much_is_reworded_and_checked_again(monkeypatch):
    lines = [dict(id="A01", say="Three friends at a kitchen table.", facts=["C1"]), dict(id="A02", say="Eight thousand dollars. That was it.", facts=["C2"])]
    asked = _judge(monkeypatch, {"Three friends at a kitchen table.": [("kitchen", "place")], "Eight thousand dollars. That was it.": [("That was it", "comment")]}, {"kitchen": "Three friends around one table."})
    log = audit.clean([lines], FX)
    assert [x["say"] for x in lines] == ["Three friends around one table.", "Eight thousand dollars. That was it."]
    assert asked == [["A01", "A02"], ["A01"]] and log[0]["why"] == ["kitchen"]
    assert audit.clean([lines], FX) == [] and len(asked) == 2  # nothing is asked twice


def test_the_second_look_protects_a_good_line(monkeypatch):
    lines = [dict(id="A01", say="Three friends. One table.", facts=["C1"])]
    _judge(monkeypatch, {"Three friends. One table.": [("One table", "place")]}, {"One table": None})
    assert audit.clean([lines], FX) == [] and lines[0]["say"] == "Three friends. One table."


def test_a_line_that_cannot_be_saved_is_dropped_and_no_new_number_gets_in(monkeypatch):
    lines = [dict(id="A01", say="He put in all his savings.", facts=["C2"])]
    _judge(monkeypatch, {"He put in all his savings.": [("all his savings", "figure")]}, {"all his savings": "He put in ninety thousand dollars."})
    assert audit.clean([lines], FX)[0]["now"] == "" and lines == []


def test_a_forgotten_line_never_counts_as_checked(monkeypatch):
    _judge(monkeypatch, {}, {"y": "z"}, forget=("A02",))
    v = audit.check([dict(id="A01", say="x"), dict(id="A02", say="y")], FX)
    assert v["A01"]["ok"] and not v["A02"]["ok"]  # the senior checker decided about the whole line
    _judge(monkeypatch, {}, forget=("A02",))
    monkeypatch.setattr(audit, "confirm", lambda items, facts: {})
    with pytest.raises(RuntimeError, match="A02"):  # and without his word it stays unchecked
        audit.check([dict(id="A01", say="x"), dict(id="A02", say="y")], FX)


def test_a_check_that_stopped_goes_on_where_it_was(monkeypatch):
    """27 Dec 2026: the free questions ran out at line 94 of 118 and the next run began at line 1 again."""
    lines = [dict(id=f"A{i:02d}", say=f"Line {i} says something.") for i in range(1, 15)]
    saved = []
    asked = _judge(monkeypatch, {lines[0]["say"]: [("something", "place")]}, {"something": None})
    real, n = audit.ai.generate, [0]

    def tired(prompt, **k):
        n[0] += 1
        if n[0] == 2:
            raise ai.AIUnavailable("used up")
        return real(prompt, **k)
    monkeypatch.setattr(ai, "generate", tired)
    with pytest.raises(ai.AIUnavailable):
        audit.clean([lines], FX, keep=lambda: saved.append(1))
    first = [x for a in asked for x in a]
    assert saved and first
    audit.clean([lines], FX, keep=lambda: saved.append(1))
    again = [x for a in asked for x in a][len(first):]
    assert not set(first) & set(again) and all(x["checked"] and "look" not in x for x in lines)


def _cut():
    s = lambda i, line, t, ai_: dict(line=line, t0=t, t1=t + 3.0, show=dict(do="scene", who="founder", what="w") if ai_ else dict(do="page"), kind="ai" if ai_ else "3d", do="x", job=f"j{i}")  # noqa: E731
    return dict(shots=[s(1, "A01", 0, True), s(2, "A02", 3, False)], notes=[dict(s="Source: X", t0=0, t1=2.9), dict(s="page.com", t0=3.0, t1=6.0)], words=[])


def test_only_faults_that_both_looks_see_count(monkeypatch):
    import io
    import numpy as np
    from PIL import Image

    def pic(seed):
        b = io.BytesIO()
        Image.fromarray(np.random.default_rng(seed).integers(0, 255, (90, 160, 3), dtype="uint8")).save(b, "JPEG")
        return b.getvalue()
    sh = watch.shots(_cut(), {"A01": "one", "A02": "two"})
    assert sh[1]["source_note"] == ["page.com"]

    def gen(prompt, **k):
        assert len(k["images"]) <= 3
        if "colleague" in prompt:
            return {"checked": [dict(shot=1, kind="body", real=True, sure=9, what="no head"), dict(shot=2, kind="odd", real=False, sure=9)]}
        return {"shots": [dict(shot=1, seen="a man", faults=[dict(kind="body", what="no head", sure=8)]) if '"shot": 1,' in prompt else dict(shot=2, seen="a page", faults=[dict(kind="odd", what="?", sure=6)])]}
    monkeypatch.setattr(ai, "generate", gen)
    r = watch.inspect(sh, {1: [pic(1), pic(2)], 2: [pic(3), pic(4)]})
    assert [(f["shot"], f["kind"]) for f in r["real"]] == [(1, "body")] and len(r["seen"]) == 2
    late = watch.inspect(sh, {1: [pic(1), pic(2)], 2: [pic(3), pic(4)]}, minutes=1e-9)
    assert not late["seen"] and "used up" in late["notes"][0]
    still = watch.inspect(sh, {1: [pic(1), pic(1)], 2: [pic(3), pic(3)]}, second=False)
    assert (1, "still") in [(f["shot"], f["kind"]) for f in still["real"]] and (2, "still") not in [(f["shot"], f["kind"]) for f in still["real"]]


def test_what_faults_mean_for_the_cut():
    base = dict(sure=9, t=3.0, what="w")
    redo, hide, told = watch.meaning(dict(which="film", shots=2, looked_at=1, faults=[dict(base, line="A01", kind="body", job="j1", ai=True), dict(base, line="A02", kind="clash", job="j2", ai=False)]))
    assert redo == {"j1"} and hide == [dict(which="film", line="A02", kind="clash")] and "could not be looked at" in told[-1]
    c = _cut()
    assert doc_cut.take_off(c, hide) == 1 and [x["s"] for x in c["notes"]] == ["Source: X"]
    assert doc_cut.take_off(c, [dict(line="A01", kind="unreadable")]) == 1 and c["notes"][0]["shade"] == 1
    assert doc_cut.take_off(c, [dict(line="A01", kind="unreadable")]) == 0


def test_one_softer_gap_is_fine_only_when_the_rest_is_rich():
    cl = [dict(strong=True)] * 70
    assert research.good_enough(dict(gaps=["who they were before (job)"], claims=cl))
    assert not research.good_enough(dict(gaps=["who they were before (job)"], claims=cl[:40]))
    assert not research.good_enough(dict(gaps=["a dated money series (x)"], claims=cl))


def test_stories_are_compared_and_the_best_comes_first(monkeypatch):
    monkeypatch.setattr(search, "search", lambda q, n: [dict(title=f"{q.split()[0]} Lee talks", url=f"https://{s}.com/a", snippet="") for s in (("one",) if q.startswith("Ann") else ("one", "two", "three"))])
    monkeypatch.setattr(research.time, "sleep", lambda s: None)
    m = lambda n, v: dict(name=n, evidence=9, how=v, arc=v, money=v, fresh=v, curiosity=v, why="w", worry="o")  # noqa: E731
    monkeypatch.setattr(ai, "generate", lambda p, **k: {"stories": [m("Ann Lee", 6), m("Bob Lee", 8)]})
    t = research.compare([dict(name="Ann Lee", product="A", hook="", urls=["https://x.com/1"]), dict(name="Bob Lee", product="B", hook="", urls=[])], [])
    assert [x["name"] for x in t] == ["Bob Lee", "Ann Lee"] and t[1]["marks"]["evidence"] == 4 and len(t[0]["urls"]) == 3


def test_the_exam_papers_are_complete():
    e = json.load(open(os.path.join(exam.EX, "source_base44.json"), encoding="utf-8"))
    have = {f["id"] for f in e["facts"]}
    assert set(e["wrong"]) <= {x["id"] for x in e["lines"]} and all(set(x.get("facts") or []) <= have for x in e["lines"])
    y = json.load(open(os.path.join(exam.EX, "eyes_base44.json"), encoding="utf-8"))
    assert all(os.path.exists(os.path.join(exam.EX, "eyes", f"{s['shot']:03d}{k}.jpg")) for s in y["shots"] for k in "ab")
    guide = open(audit.GUIDE, encoding="utf-8").read().lower()  # the rule book must not give the exam's answers away
    assert not [w for w in e["wrong"].values() if w in guide]


def test_the_wait_for_free_allowances_ends_when_they_really_come_back():
    import datetime as dt
    from studio import conductor as C
    t = lambda *a: dt.datetime(2026, *a)  # noqa: E731
    assert C.next_free(["voice gemini-3.8-flash-tts: free allowance used up"], t(12, 26, 1, 27)) == t(12, 26, 8, 6)
    assert C.next_free(["voice x"], t(12, 26, 8, 30)) == t(12, 27, 8, 6)
    assert C.next_free(["voice x"], t(7, 2, 1, 0)) == t(7, 2, 7, 6)  # summer time
    assert C.next_free(["gemini:a HTTP 429", "groq:b HTTP 429"], t(12, 26, 7, 0)) == t(12, 26, 8, 6)
    assert C.next_free(["gemini:a HTTP 429"], t(12, 26, 23, 0)) == t(12, 27, 0, 20)
    assert C.next_free([], t(12, 26, 10, 0)) == t(12, 26, 16, 0)


def test_every_film_gets_its_own_look_and_the_first_one_keeps_its_pictures(tmp_path):
    from studio import doc as D, looks
    base = dict(founder="a man", slug="x")
    m = dict(do="money", n=3, each="$1")
    s = dict(do="scene", who="founder", what="he reads", where="desk")
    assert "look" not in D.job(m, "dawn", 3, base)["params"] and D.plate_job(base) is None
    assert D.job(m, "dawn", 3, dict(base, look="oak"))["id"] == D.job(m, "dawn", 3, base)["id"]
    n = dict(base, look="night")
    assert D.job(m, "dawn", 3, n)["params"]["look"]["name"] == "night" and "black stained wood" in D.job(s, "dawn", 3, n)["prompt"]
    assert D.plate_job(n)["plate"] and "No people" in D.plate_job(n)["prompt"]
    for k, look, day in (("a", "oak", "2026-12-25"), ("b", "night", "2026-12-28"), ("c", "clay", "2026-12-01")):
        os.makedirs(tmp_path / "episodes" / k)
        json.dump(dict(slug=k, look=look, written=day), open(tmp_path / "episodes" / k / "doc.json", "w"))
    assert looks.recent(str(tmp_path)) == ["night", "oak"] and set(looks.choice(str(tmp_path))) == set(looks.LOOKS) - {"night", "oak"}


def test_broken_sentences_are_never_taken():
    ok = lambda t: audit.usable(t, "Suddenly every user was showing it to everyone.", dict(facts=[]), {})  # noqa: E731
    assert not ok("Suddenly.") and not ok("So he stopped buying ads, and .") and not ok("But they were using it. . They showed it.") and not ok("On LinkedIn, . What he built.")
    assert ok("Now the users were the ones showing it around.")


def test_the_studios_own_brain_sees_thinks_and_falls_back(monkeypatch):
    got = []

    def post(url, body, headers, timeout=0):
        got.append(body)
        return {"message": {"content": "" if body["think"] else '{"a": 1}'}, "done_reason": "stop"}
    monkeypatch.setattr(ai, "_post", post)
    for k, v in dict(LOCAL_LLM_URL="http://x", LOCAL_LLM_MODEL="q", LOCAL_LLM_EYES="q", LOCAL_LLM_JUDGE="g", LOCAL_LLM_THINK="1").items():
        monkeypatch.setenv(k, v)
    assert ai.generate("look", want_json=True, images=[b"x"]) == {"a": 1} and got[-1]["messages"][0]["images"] and not got[-1]["think"]
    assert ai.generate("decide", want_json=True, strong="best") == {"a": 1} and [b["think"] for b in got[-2:]] == [True, False]  # only thoughts came back
    ai.generate("judge this", want_json=True, job="judge")
    assert got[-1]["model"] == "g"
