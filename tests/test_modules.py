"""Guard: core studio modules are present and complete (an emptied file once 'succeeded' silently)."""
import importlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

NEEDED = {
    "studio.research": ["topics", "gather", "extract", "ledger", "sheets", "coverage", "dossier"],
    "studio.ai": ["generate", "parse_json"],
    "studio.search": ["search", "read", "hn_by", "links"],
    "studio.conductor": ["advance", "cmd", "say"],
    "studio.shorts_plan": ["plan", "peak", "reframe"],
}


def test_modules_complete():
    for mod, fns in NEEDED.items():
        m = importlib.import_module(mod)
        missing = [f for f in fns if not hasattr(m, f)]
        assert not missing, f"{mod} is missing {missing}"


def test_number_gate_reads_money_with_multipliers():
    from studio import screenwriter as W
    assert W.numbers_of("$4.5 million") == W.numbers_of("4,500,000 dollars") == {"4.5e+06"}
    assert W.numbers_of("$2M ARR") == {"2e+06"}
    assert W.numbers_of("3 apps in 2023") == set()


def test_json_with_chatter_after_it():
    from studio import ai
    assert ai.parse_json('{"a": 1}\nHope this helps!') == {"a": 1}


def test_quote_must_be_their_words_entirely():
    from studio import screenwriter as W
    facts = {"C001": {"id": "C001", "first_person": True, "quote": "I built it in a weekend and shipped it."}}
    ok = {"spk": "tony", "mode": "quote", "line": "I built it in a weekend and shipped it.", "src": ["C001"]}
    bad = dict(ok, line="I built it in a weekend and shipped it, and every developer should quit their job.")
    norm = W.norm
    assert norm(ok["line"].rstrip(".")) in norm(facts["C001"]["quote"])
    assert norm(bad["line"].rstrip(".")) not in norm(facts["C001"]["quote"])


def test_trend_notes_survive_a_bad_file(tmp_path, monkeypatch):
    from studio import trends
    p = tmp_path / "t.json"
    p.write_text('{"title_patterns": [{"x": 1}, "number + outcome"], "hooks": null, "subjects": ["bad"]}')
    monkeypatch.setattr(trends, "OUT", str(p))
    assert "number + outcome" in trends.notes("writer")
    assert trends.notes("topics") == ""
    p.write_text("{broken")
    assert trends.notes("writer") == ""


def test_currency_words_match_symbols():
    from studio import screenwriter as W
    assert W.numbers_of("$5/month") == W.numbers_of("5 dollars a month")


def test_strategist_guard_and_notes(tmp_path, monkeypatch):
    from studio import strategist as S
    assert S.guard("Copy their title format exactly")
    assert not S.guard("Open on the highest-stakes moment with a date and a number")
    monkeypatch.setattr(S, "PLAYBOOK", str(tmp_path / "pb.json"))
    assert S.notes("writer") == ""
    S.save_playbook({"rules": [{"id": "R001", "area": "hook", "rule": "Open on the stakes.", "status": "trial"}],
                     "voice": {"narr_ex": 0.7, "char_ex": 0.8}})
    assert "R001" in S.notes("writer") and S.notes("thumbnail") == ""
    assert S.voice_energy() == (0.7, 0.8)


def test_doctor_only_makes_small_allowed_edits(tmp_path, monkeypatch):
    from studio import doctor as D
    (tmp_path / "studio").mkdir()
    f = tmp_path / "studio" / "x.py"
    f.write_text("a = 1\nb = 2\n")
    monkeypatch.setattr(D, "ROOT", str(tmp_path))
    assert D.apply([{"path": "studio/x.py", "search": "b = 2", "replace": "b = 3  # doctor: test"}]) == ["studio/x.py"]
    import pytest
    for bad in ([{"path": "data/state.json", "search": "x", "replace": "y"}],
                [{"path": "studio/x.py", "search": "zzz", "replace": "y"}],
                [{"path": "studio/doctor.py", "search": "x", "replace": "y"}]):
        with pytest.raises(ValueError):
            D.apply(bad)
    log1 = "Traceback\nKeyError: 'judge' at 12:01\nError: Process completed with exit code 1."
    log2 = "Traceback\nKeyError: 'judge' at 13:45\nError: Process completed with exit code 1."
    assert D.signature(log1) == D.signature(log2)


def test_thumbnail_plan_reads_screenwriter_storyboards(monkeypatch):
    """Long films' lines carry 'spk' (screenwriter v2), not 'who': the thumbnail planner must read both."""
    import json as _j
    from studio import ai, thumb_plan
    seen = {}

    def fake(prompt, **k):
        seen["prompt"] = prompt
        return {"concepts": []}
    monkeypatch.setattr(ai, "generate", fake)
    sb = _j.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                   "episodes", "typingmind", "storyboard.json")))
    try:
        thumb_plan.concepts_ai(sb, [])
    except Exception as e:
        assert "spk" not in str(e) and "who" not in str(e), e
    assert "Tony" in seen["prompt"]


def test_films_go_public_when_approved_and_shorts_a_day_later():
    import datetime
    from studio import upload
    now = datetime.datetime(2026, 12, 20, 9, 0)
    film_at, short_at = upload.publish_plan({"videos": []}, now=now)
    assert film_at is None and short_at == "2026-12-21T09:00:00Z"  # first film: now; its Short tomorrow
    led = {"videos": [{"slug": "a", "kind": "film", "publish_at": "2026-12-19T14:00:00Z"},
                      {"slug": "a-trailer", "kind": "short", "published": "2026-12-20"}]}
    film_at, short_at = upload.publish_plan(led, now=now)
    assert film_at == "2026-12-21T14:00:00Z" and short_at == "2026-12-22T14:00:00Z"  # 2 days after the last film
    led["videos"].append({"slug": "b", "kind": "film", "publish_at": film_at})  # two approved together
    assert upload.publish_plan(led, now=now)[0] == "2026-12-23T14:00:00Z"
    later = datetime.datetime(2026, 12, 24, 9, 0)
    assert upload.publish_plan(led, now=later)[0] is None  # nothing recent: straight away


def test_remake_parts_title_and_trailer(monkeypatch, tmp_path):
    from studio import remake as R
    assert R.parse("[thumb, title] bigger words") == (["thumb", "title"], "bigger words")
    assert R.parse("[film,all] x")[0] == ["all"] and R.parse("just a note") == ([], "just a note")
    sb = {"title": "Tony Dinh", "recap": ["He made $22,000."], "label": "Dramatised", "disclaimer": "",
          "chars": {"narr": {"name": None}, "tony": {"name": "Tony"}},
          "lines": [{"id": f"A0{i}", "spk": "narr", "text": t} for i, t in
                    enumerate(["He quit.", "He built it in 7 days.", "It made $22,000.", "Then a buyer came."])]}
    monkeypatch.setattr(R, "ROOT", str(tmp_path))
    (tmp_path / "episodes" / "x").mkdir(parents=True)
    answers = iter([{"title": "He made $99,000 overnight", "description": "A story."},
                    {"title": "Seven days to $22,000", "description": "How Tony built it in 7 days."},
                    {"hook": "Tony made $22,000 in 7 days", "end": "How he did it",
                     "parts": [{"lines": ["A01", "A02"], "label": "Day one"}, {"lines": ["ZZ"]},
                               {"lines": ["A03"], "label": "$99 sale"}]},
                    {"who": "Tony", "what": "built an app", "confusing": [], "clarity": 9, "pull": 8}])
    monkeypatch.setattr(R.ai, "generate", lambda *a, **k: next(answers))
    t, d = R.title_desc("x", sb, ["title", "desc"], "punchier")
    assert t == "Tony Dinh" and d == "A story."  # a number the film never says is refused
    t, d = R.title_desc("x", sb, ["title"], "punchier")
    assert t == "Seven days to $22,000"
    tr = R.trailer("x", sb, "more drama")
    assert tr["segments"] == [[["A01", "A02"], "crop", 0.5, "Day one"], [["A03"], "crop", 0.5, None]]
    assert tr["hook"] == "Tony made $22,000 in 7 days" and tr["end"] == "How he did it"


def test_short_plan_is_made_again_when_a_cold_viewer_is_confused(monkeypatch):
    from studio import ai, short_plan as SP
    sb = {"title": "Tony", "chars": {"narr": {"name": None}, "tony": {"name": "Tony"}},
          "lines": [{"id": f"A0{i}", "spk": "narr", "text": t} for i, t in
                    enumerate(["Tony was an engineer in Singapore.", "He quit to build apps.", "It worked.",
                               "Then a buyer came."])]}
    seen = []
    answers = iter([{"hook": "He quit his job for apps", "parts": [{"lines": ["A02", "A03"]}]},
                    {"clarity": 3, "pull": 5, "confusing": ["who is 'he'?"]},
                    {"hook": "Tony quit his job for apps", "parts": [{"lines": ["A00", "A01", "A02"]}]},
                    {"clarity": 9, "pull": 8, "confusing": []}])
    monkeypatch.setattr(ai, "generate", lambda p, **k: (seen.append(p), next(answers))[1])
    tr = SP.plan(sb)
    assert tr["segments"][0][0] == ["A00", "A01", "A02"] and tr["clarity"] == 9
    assert "who is 'he'?" in seen[2]  # the viewer's confusion went into the second try


def test_doctor_may_fix_the_conductor_only_in_small_steps(monkeypatch, tmp_path):
    import pytest
    from studio import doctor
    big = {"path": "studio/conductor.py", "search": "\n".join(["x"] * 20), "replace": "\n".join(["y"] * 20)}
    with pytest.raises(ValueError, match="small"):
        doctor.apply([big])
    for p in ("studio/upload.py", "studio/doctor.py", "tests/test_modules.py"):
        with pytest.raises(ValueError, match="not allowed"):
            doctor.apply([{"path": p, "search": "a", "replace": "b"}])


def test_unfixable_problem_is_handed_to_a_person_once(monkeypatch, tmp_path):
    import json as _j
    from studio import conductor as C
    (tmp_path / "data").mkdir()
    _j.dump({"visits": [{"at": "2026-12-20T10:00:00", "sig": "s1", "needs_human": True, "run": "9",
                         "diagnosis": "the voice library changed its API"}]},
            open(tmp_path / "data" / "doctor_log.json", "w"))
    monkeypatch.setattr(C, "ROOT", str(tmp_path))
    monkeypatch.setattr(C, "commit_push", lambda *a, **k: None)
    sent = []
    monkeypatch.setattr(C.notify, "telegram", lambda text, **k: sent.append(text))
    st = {}
    C.help_needed(st)
    C.help_needed(st)
    assert len(sent) == 1 and "voice library" in sent[0] and "HELP_NEEDED.md" in sent[0]
    assert "voice library" in open(tmp_path / "data" / "HELP_NEEDED.md").read()
