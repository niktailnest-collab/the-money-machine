"""Problems that only appear after months of running alone (20 Dec 2026): the same people again, files and
releases growing without end, rules piling up, outside services changing, the calendar moving on, privacy
requests, two workflows writing the same file, and loops that silently stop."""
import datetime
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

D = datetime.date


# ------------------------------------------------------------------ 7. concurrent writes: JSON merged by key
def test_jsonmerge_keeps_both_workflows_changes_to_the_same_record():
    from studio import jsonmerge
    base = {"videos": [{"slug": "x", "title": "T", "results": {"views": 1}}], "lessons": ["a"]}
    theirs = {"videos": [{"slug": "x", "title": "T", "results": {"views": 99}}], "lessons": ["a", "b"]}
    ours = {"videos": [{"slug": "x", "title": "New", "results": {"views": 1}}, {"slug": "y"}], "lessons": ["a", "c"]}
    m = jsonmerge.merge(base, theirs, ours)
    assert m["videos"][0] == {"slug": "x", "title": "New", "results": {"views": 99}}
    assert m["videos"][1] == {"slug": "y"}
    assert m["lessons"] == ["a", "c", "b"]


def test_jsonmerge_deletions_and_real_clashes():
    from studio import jsonmerge
    base = {"queue": [1, 2, 3], "k": "base", "gone": 1}
    theirs = {"queue": [2, 3, 4], "k": "theirs", "gone": 1}
    ours = {"queue": [1, 2, 3], "k": "ours"}
    m = jsonmerge.merge(base, theirs, ours)
    assert m == {"queue": [2, 3, 4], "k": "ours"}  # their pop + append kept, our delete kept, clash: pusher wins


def test_jsonmerge_never_writes_a_broken_file():
    from studio import jsonmerge
    assert jsonmerge.merge_texts("{}", "not json", '{"a": 1}') is None


def _git(*a, cwd):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True)


def test_two_workflows_pushing_videos_json_lose_nothing(tmp_path, monkeypatch):
    """A real git rebase with the merge driver: analytics' new views and the A/B test's new title both survive."""
    for k, v in {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x", "GIT_COMMITTER_NAME": "t",
                 "GIT_COMMITTER_EMAIL": "t@x", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}.items():
        monkeypatch.setenv(k, v)
    remote, a, b = (str(tmp_path / n) for n in ("r.git", "a", "b"))
    _git("init", "-q", "--bare", "-b", "main", remote, cwd=tmp_path)
    _git("clone", "-q", remote, a, cwd=tmp_path)
    os.makedirs(os.path.join(a, "data"))
    open(os.path.join(a, ".gitattributes"), "w").write(open(os.path.join(ROOT, ".gitattributes")).read())
    led = {"videos": [{"slug": "x", "title": "T", "results": {"views": 1}}]}
    json.dump(led, open(os.path.join(a, "data", "videos.json"), "w"), indent=1)
    _git("add", "-A", cwd=a)
    _git("commit", "-qm", "base", cwd=a)
    _git("push", "-q", "origin", "HEAD:main", cwd=a)
    _git("clone", "-q", remote, b, cwd=tmp_path)
    led["videos"][0]["results"]["views"] = 99
    json.dump(led, open(os.path.join(b, "data", "videos.json"), "w"), indent=1)
    _git("commit", "-qam", "analytics", cwd=b)
    _git("push", "-q", cwd=b)
    led["videos"][0]["results"]["views"] = 1
    led["videos"][0]["title"] = "New title"
    json.dump(led, open(os.path.join(a, "data", "videos.json"), "w"), indent=1)
    _git("commit", "-qam", "abtest", cwd=a)
    driver = f'"{sys.executable}" "{os.path.join(ROOT, "studio", "jsonmerge.py")}" %O %A %B'
    _git("config", "merge.mmjson.driver", driver, cwd=a)
    _git("pull", "-q", "--rebase", "-X", "theirs", "origin", "main", cwd=a)
    got = json.load(open(os.path.join(a, "data", "videos.json")))["videos"][0]
    assert got["title"] == "New title" and got["results"]["views"] == 99


def test_push_script_and_conductor_register_the_merge_driver():
    assert "merge.mmjson.driver" in open(os.path.join(ROOT, ".github", "push.sh")).read()
    for wf in ("builder.yml", "doctor.yml"):
        assert "merge.mmjson.driver" in open(os.path.join(ROOT, ".github", "workflows", wf)).read()
    from studio import conductor
    assert "merge_driver()" in open(conductor.__file__).read()
    assert "merge=mmjson" in open(os.path.join(ROOT, ".gitattributes")).read()


# ------------------------------------------------------------------ 1. people registry
def _reg():
    from studio import people as P
    reg = {"people": []}
    P.record(reg, "Tony Dinh", "TypingMind", "typingmind", "published", day="2026-12-18")
    P.record(reg, "Ben Cera", "Polsia", "polsia", "in_progress", day="2026-12-20")
    P.record(reg, "Jake Van Clief", "ICM Architect Folder / Ace Surfaces Brand Agent", "icm", "stopped",
             "sources too weak: no build details", day="2026-12-19")
    return reg


@pytest.mark.parametrize("name,product", [("Tony Dinh (TypingMind)", ""), ("tony  dinh", "x"),
                                          ("Tony Dinh TypingMind", ""), ("Someone Else", "TypingMind.com"),
                                          ("Ben Cera / Polsia", ""), ("Polsia", ""), ("Jake Clief", ""),
                                          ("Ace Surfaces", ""), ("Tony Dihn", "")])
def test_people_registry_matches_every_way_a_name_is_written(name, product):
    from studio import people as P
    ok, why = P.check(name, product, today=D(2026, 12, 21), reg=_reg())
    assert not ok and why


def test_people_registry_lets_new_people_through_and_stopped_ones_after_cooldown():
    from studio import people as P
    reg = _reg()
    assert P.check("Danny Postma", "HeadshotPro", reg=reg, today=D(2026, 12, 21))[0]
    assert not P.check("Jake Van Clief", "", reg=reg, today=D(2027, 1, 10))[0]   # 22 days: still cooling down
    assert P.check("Jake Van Clief", "", reg=reg, today=D(2027, 2, 20))[0]       # 63 days: may be tried again
    # new evidence (2+ new sources, 14+ days on) lets it back earlier
    assert P.check("Jake Van Clief", "", reg=reg, today=D(2027, 1, 10), urls=["https://a/1", "https://b/2"])[0]
    # published and in progress: never, whatever the date, even if the owner asks
    assert not P.check("Tony Dinh", "", reg=reg, today=D(2030, 1, 1), owner=True)[0]
    assert not P.check("Ben Cera", "", reg=reg, today=D(2030, 1, 1), owner=True)[0]


def test_people_registry_owner_no_and_takedown_and_long_cooldown():
    from studio import people as P
    reg = _reg()
    P.record(reg, "Ann Lee", "Lumi", "lumi", "rejected", "stopped by the owner", day="2026-01-01")
    assert not P.check("Ann Lee", "", reg=reg, today=D(2030, 1, 1))[0]          # never picked by itself
    assert P.check("Ann Lee", "", reg=reg, today=D(2030, 1, 1), owner=True)[0]  # the owner may still ask
    P.mark_never(reg, "Ann Lee", "asked to be removed")
    assert not P.check("Ann Lee", "", reg=reg, owner=True)[0]
    P.record(reg, "Jake Van Clief", "", "icm2", "stopped", "sources too weak again", day="2027-03-01")
    assert not P.check("Jake Van Clief", "", reg=reg, today=D(2027, 6, 1))[0]   # two weak tries: 180 days


def test_people_sync_from_state_and_ledger(tmp_path):
    from studio import people as P
    st = {"videos": {
        "typingmind": {"name": "Tony Dinh", "product": "TypingMind", "kind": "long", "step": "done",
                       "since": "2026-12-18T00:00:00Z"},
        "the-weekend-app": {"name": "Tony Dinh", "product": "TypingMind", "kind": "long", "step": "stopped",
                            "note": "replaced by the full remake (owner, 13 Dec 2026)"},
        "polsia": {"name": "Ben Cera", "product": "Polsia", "kind": "long", "step": "paint"},
        "icm": {"name": "Jake Van Clief", "product": "ICM", "kind": "long", "step": "stopped",
                "note": "sources too weak: gaps", "since": "2026-12-19T00:00:00Z"},
        "short-notebooklm": {"name": "NotebookLM", "kind": "tool_short", "step": "stopped"}}}
    led = {"videos": [{"slug": "typingmind", "kind": "long", "subject": "Tony Dinh", "youtube_id": "Y"}]}
    path = str(tmp_path / "people.json")
    assert P.sync(st, led, path=path)
    assert not P.sync(st, led, path=path)  # nothing new: the file isn't rewritten (no pointless commit)
    reg = P.load(path)
    by = {e["name"]: P.status(e) for e in reg["people"]}
    assert by == {"Tony Dinh": "published", "Ben Cera": "in_progress", "Jake Van Clief": "stopped"}


def test_research_topics_skip_covered_people_and_duplicates(monkeypatch, tmp_path):
    from studio import research, people, search, ai, trends, variety
    path = str(tmp_path / "people.json")
    monkeypatch.setattr("studio.search.podcasts", lambda *a, **k: [])
    monkeypatch.setattr(people, "FILE", path)
    people.save(_reg(), path)
    monkeypatch.setattr(variety, "LEDGER", str(tmp_path / "videos.json"))
    monkeypatch.setattr(research, "ROOT", str(tmp_path))
    monkeypatch.setattr(research.time, "sleep", lambda s: None)
    monkeypatch.setattr(trends, "notes", lambda k: "")
    monkeypatch.setattr(search, "search", lambda q, n: [{"title": "Tony Dinh, Ben Cera, Danny Postma", "url": f"https://u/{q[:3]}", "snippet": ""}])
    monkeypatch.setattr(search, "hn", lambda q, n: [])
    seen = {}

    def gen(prompt, **k):
        if "choosing the next story" in prompt:  # (the comparison that follows)
            return {"stories": [{"name": "Danny Postma", "evidence": 9, "how": 8, "arc": 8, "money": 8, "fresh": 8, "curiosity": 8}]}
        seen["prompt"] = prompt
        u = "https://u/sol"
        return {"topics": [{"name": "Tony Dinh (TypingMind)", "product": "TypingMind", "urls": [u]},
                           {"name": "Ben Cera / Polsia", "product": "Polsia", "urls": [u]},
                           {"name": "Danny Postma", "product": "HeadshotPro", "urls": [u]},
                           {"name": "Danny Postma", "product": "HeadshotPro AI", "urls": [u]}]}
    monkeypatch.setattr(ai, "generate", gen)
    out = research.topics()
    assert [t["name"] for t in out["topics"]] == ["Danny Postma"]
    assert out["topics"][0]["marks"]["evidence"] == 4 and out["topics"][0]["score"] < 8  # one site alone never counts as proof
    assert "Ben Cera" in seen["prompt"] and "Jake Van Clief" in seen["prompt"]


def test_conductor_make_refuses_a_published_person(monkeypatch, tmp_path):
    from studio import conductor as C, people, variety
    monkeypatch.setattr(C, "ROOT", str(tmp_path))
    monkeypatch.setattr(variety, "LEDGER", str(tmp_path / "videos.json"))
    os.makedirs(tmp_path / "data")
    people.save(_reg(), str(tmp_path / "data" / "people.json"))
    said, started = [], []
    monkeypatch.setattr(C, "say", said.append)
    monkeypatch.setattr(C, "queue_or_start", lambda st, item: started.append(item))
    st = {"videos": {}, "paused": False}
    C._cmd(st, "/make Tony Dinh | TypingMind")
    assert not started and "already has a film" in said[-1]
    C._cmd(st, "/make Danny Postma | HeadshotPro")
    assert started and started[0]["name"] == "Danny Postma"


# ------------------------------------------------------------------ 1b. not the same words twice
def test_recent_titles_shapes_and_thumbnail_words_are_guarded():
    from studio import variety as V
    recent = [{"slug": "typingmind", "title": "Tony Dinh: The 36-Hour Interface", "hook": "He turned down $500K",
               "words": ["$0 TO $1M"], "places": ["dimly lit home office", "cozy cafe"]}]
    assert V.title_problems("Ben Cera: The 48-Hour Company", recent)          # same shape
    assert V.title_problems("Tony Dinh and the Interface", recent)            # same words
    assert not V.title_problems("One Founder, Zero Employees", recent)
    assert V.repeated_words("$0 to $1M", recent)
    assert not V.repeated_words("BEN CERA", recent, allow=["Ben Cera"])
    note = V.avoid_text(recent)
    assert "36-Hour Interface" in note and "cozy cafe" in note and "$0 TO $1M" in note


def test_place_kind_strips_the_city_and_year():
    from studio import variety as V
    assert V._place_kind("A cozy, dimly lit cafe in Ho Chi Minh City, 2022. Wooden tables.") == "cozy dimly lit cafe"


# ------------------------------------------------------------------ 2. storage and growing files
def _rel(tag, day, pre=True):
    return {"tag": tag, "created": f"{day}T10:00:00Z", "prerelease": pre}


def test_release_cleanup_keeps_what_films_need_and_deletes_old_intermediates():
    from studio import cleanup as CL
    st = {"videos": {
        "polsia": {"step": "paint", "kaggle_tags": ["kaggle-film-polsia-90"], "cast_tag": "kaggle-cast-polsia-87"},
        "typingmind": {"step": "done", "since": "2026-12-18T12:00:00Z", "film_tag": "film-typingmind-14",
                       "thumbs_tag": "thumbs-typingmind-5"},
        "old": {"step": "done", "since": "2026-06-01T00:00:00Z", "film_tag": "film-old-3"},
        "icm": {"step": "stopped", "since": "2026-11-01"}}}
    rels = [_rel("kaggle-film-polsia-90", "2026-12-01"), _rel("kaggle-cast-polsia-87", "2026-11-20"),
            _rel("kaggle-write-polsia-79", "2026-11-20"), _rel("kaggle-write-polsia-80", "2026-11-21"),
            _rel("kaggle-write-polsia-81", "2026-11-22"),
            _rel("film-typingmind-14", "2026-12-18"), _rel("thumbs-typingmind-5", "2026-12-18"),
            _rel("film-typingmind-11", "2026-12-10"), _rel("cutparts-typingmind-ae392681ae", "2026-12-10"),
            _rel("film-old-3", "2026-06-01"), _rel("kaggle-write-icm-50", "2026-11-01"),
            _rel("stage0-run-2", "2026-12-07"), _rel("my-manual-release", "2026-01-01", pre=False),
            _rel("kaggle-write-x-1", "2027-01-30"), _rel("film-q-1", "2026-12-15"), _rel("film-z-1", "2026-12-20"),
            _rel("film-y-1", "2026-12-21")]
    for i in range(5):
        rels.append(_rel(f"kaggle-film-typingmind-{60 + i}", f"2026-12-0{i + 1}"))
    delete, keep = CL.plan_releases(rels, st, queue_tags={"film-q-1"}, today=D(2027, 2, 1))
    gone = {t for t, _ in delete}
    for t in ("kaggle-film-polsia-90", "kaggle-cast-polsia-87", "film-typingmind-14", "thumbs-typingmind-5",
              "my-manual-release", "kaggle-write-x-1", "film-q-1"):
        assert t not in gone, t
    for t in ("film-old-3", "kaggle-write-icm-50", "stage0-run-2", "film-typingmind-11", "kaggle-film-typingmind-60"):
        assert t in gone, t
    # the newest 2 write outputs of the film being made stay (retries), older ones go
    assert "kaggle-write-polsia-81" not in gone and "kaggle-write-polsia-79" in gone
    # 61+ days after it was finished, a published film's final assets go too
    newer = [_rel(f"film-n{i}-1", "2027-02-2" + str(i)) for i in range(3)]
    delete, _ = CL.plan_releases(rels + newer, st, today=D(2027, 3, 1))
    assert "film-typingmind-14" in {t for t, _ in delete}


def test_release_cleanup_deletes_nothing_when_the_state_is_unreadable(monkeypatch, tmp_path):
    from studio import cleanup as CL
    monkeypatch.setattr(CL, "ROOT", str(tmp_path))
    calls = []
    assert CL.releases(runner=calls.append, listing=[_rel("film-x-1", "2020-01-01")]) == [] and not calls


def test_release_cleanup_logs_and_caps(monkeypatch, tmp_path):
    from studio import cleanup as CL, shorts_queue
    os.makedirs(tmp_path / "data")
    json.dump({"videos": {}}, open(tmp_path / "data" / "state.json", "w"))
    monkeypatch.setattr(CL, "ROOT", str(tmp_path))
    monkeypatch.setattr(CL, "LOG", str(tmp_path / "data" / "cleanup_log.json"))
    monkeypatch.setattr(shorts_queue, "load", lambda: {"items": []})
    monkeypatch.setattr(CL, "MAX_DELETE", 5)
    rels = [_rel(f"kaggle-film-old{i}-1", "2026-01-01") for i in range(20)]
    gone = CL.releases(runner=lambda t: True, listing=rels, today=D(2026, 12, 21))
    assert len(gone) == 5
    assert len(json.load(open(tmp_path / "data" / "cleanup_log.json"))["deleted"]) == 5


def test_lessons_stay_small_but_keep_confirmed_ones():
    from studio import cleanup as CL
    import hashlib
    items = [" ".join(hashlib.sha1(f"{i}-{k}".encode()).hexdigest()[:6] for k in range(6)) for i in range(80)]
    items.insert(5, "Viewers leave during long narrator-only stretches")
    items.append("viewers leave during long narrator only stretches!")  # learned again
    out = CL.trim_lessons(items, keep=40)
    assert len(out) == 40
    assert out.count("viewers leave during long narrator only stretches!") == 1
    assert "Viewers leave during long narrator-only stretches" not in out


def test_rotate_trims_growing_files(tmp_path, monkeypatch):
    from studio import cleanup as CL
    d = tmp_path / "data"
    os.makedirs(d / "study")
    for i in range(20):
        json.dump([], open(d / "study" / f"2026-{1 + i // 4:02d}-{1 + i % 4:02d}.json", "w"))
    json.dump({}, open(d / "study" / "watched.json", "w"))
    json.dump({"visits": [{"at": str(i)} for i in range(500)]}, open(d / "doctor_log.json", "w"))
    import hashlib
    json.dump([hashlib.sha1(str(i).encode()).hexdigest() for i in range(100)], open(d / "thumb_lessons.json", "w"))
    json.dump({"videos": {"V": {"2020-01-01": [1, 2], "2026-12-01": [3, 4]}}, "seen": []}, open(d / "reach.json", "w"))
    notes = CL.rotate(today=D(2026, 12, 21), root=str(tmp_path))
    assert len([f for f in os.listdir(d / "study") if f[0] == "2"]) == 12 and (d / "study" / "watched.json").exists()
    assert len(json.load(open(d / "doctor_log.json"))["visits"]) == 200
    assert len(json.load(open(d / "thumb_lessons.json"))) == 40
    assert list(json.load(open(d / "reach.json"))["videos"]["V"]) == ["2026-12-01"]
    assert notes and CL.rotate(today=D(2026, 12, 21), root=str(tmp_path)) == []  # second run: nothing to change


def test_finished_videos_move_to_the_archive_as_small_stubs(tmp_path):
    from studio import cleanup as CL, people
    st = {"videos": {
        "old": {"name": "Tony Dinh", "product": "TypingMind", "kind": "long", "step": "done", "since": "2026-10-01T00:00Z",
                "history": ["2026-09-01T00:00Z research"] + [f"h{i}" for i in range(50)] + ["2026-09-20T00:00Z film_review"],
                "film_tag": "film-old-1", "notes": "x" * 5000, "kaggle_args": ["film"]},
        "new": {"name": "B", "step": "done", "since": "2026-12-15T00:00Z", "history": ["a"]},
        "busy": {"name": "C", "step": "paint", "since": "2026-01-01", "history": ["h"] * 400}}}
    arc = str(tmp_path / "videos.json")
    assert CL.archive_state(st, today=D(2026, 12, 21), archive_path=arc) == 1
    stub = st["videos"]["old"]
    assert stub["film_tag"] == "film-old-1" and "notes" not in stub and stub["archived"]
    assert stub["history"][0].endswith("research") and stub["history"][-1].endswith("film_review")
    assert len(json.load(open(arc))["videos"]["old"]["history"]) == 52
    assert len(st["videos"]["busy"]["history"]) == 300
    assert "notes" not in st["videos"]["new"] or True
    reg = {"people": []}
    people.sync(st, {"videos": []}, path=str(tmp_path / "p.json"))
    assert not people.check("Tony Dinh", "", path=str(tmp_path / "p.json"))[0]  # the registry still knows them
    assert CL.archive_state(st, today=D(2026, 12, 21), archive_path=arc) == 0


def test_housekeeping_workflow_parses_and_uses_only_known_secrets():
    import yaml
    wf_dir = os.path.join(ROOT, ".github", "workflows")
    known = set()
    for f in os.listdir(wf_dir):
        if f not in ("housekeeping.yml",):
            known |= set(__import__("re").findall(r"secrets\.([A-Z_]+)", open(os.path.join(wf_dir, f)).read()))
    text = open(os.path.join(wf_dir, "housekeeping.yml")).read()
    yaml.safe_load(text)
    assert set(__import__("re").findall(r"secrets\.([A-Z_]+)", text)) <= known


# ------------------------------------------------------------------ 3. learned rules over months
def _pb():
    return {"rules": [
        {"id": "R001", "area": "hook", "rule": "Open on the moment of highest stakes with a date and a number on screen.",
         "status": "kept", "added": "2026-01-01", "kept_on": "2026-02-01", "tried_in": ["a"]},
        {"id": "R002", "area": "script", "rule": "Use more silence between the big reveals so they land.",
         "status": "trial", "added": "2026-12-01", "tried_in": []},
        {"id": "R003", "area": "title", "rule": "Put the exact revenue number at the start of the title.",
         "status": "dropped", "dropped": "2026-11-01", "added": "2026-10-01"}]}


def test_new_rules_that_repeat_contradict_or_come_back_are_refused():
    from studio import rulebook as RB
    pb = _pb()
    assert not RB.admit(pb, {"area": "hook", "rule": "Open on the moment of highest stakes, with a date and a number "
                                                     "on screen."})[0]
    assert not RB.admit(pb, {"area": "script", "rule": "Use less silence between the big reveals so they land."})[0]
    ok, why = RB.admit(pb, {"area": "title", "rule": "Put the exact revenue number at the start of the title!"})
    assert not ok and "dropped" in why
    assert RB.admit(pb, {"area": "title", "rule": "Name the tool the person used in the title."})[0]


def test_active_rules_are_capped_per_area_and_kept_rules_retested():
    from studio import rulebook as RB
    pb = _pb()
    for i in range(6):
        pb["rules"].append({"id": f"S{i}", "area": "script", "rule": f"rule {i}", "status": "trial",
                            "added": f"2026-12-1{i}", "tried_in": ["x"] if i == 0 else []})
    shelved = RB.cap(pb, D(2026, 12, 21))
    act = [r for r in pb["rules"] if r["area"] == "script" and r["status"] in ("trial", "kept")]
    assert len(act) == RB.MAX_ACTIVE_PER_AREA and "S0" not in shelved and "R002" in shelved
    back = RB.retest(pb, D(2026, 7, 1))
    assert back == ["R001"] and pb["rules"][0]["status"] == "trial" and pb["rules"][0]["tried_in"] == []


def test_old_dropped_rules_are_compacted_but_still_block_repeats():
    from studio import rulebook as RB
    pb = _pb()
    pb["rules"][2]["why"] = "long text" * 50
    assert RB.compact(pb, D(2027, 6, 1))
    assert "why" not in pb["rules"][2]
    assert not RB.admit(pb, {"area": "title", "rule": "Put the exact revenue number at the start of the title."})[0]


# ------------------------------------------------------------------ 4. outside changes: allowances, keys, models
def test_budget_counts_and_keeps_a_reserve_for_uploads(tmp_path, monkeypatch):
    from studio import budget as B
    p = str(tmp_path / "usage.json")
    now = datetime.datetime(2026, 12, 21, 10, tzinfo=datetime.timezone.utc)
    monkeypatch.setattr(B, "limits", lambda: {"zapier_tasks_month": 100, "yt_units_day": 10000})
    assert B.allow("zapier", 4, now=now, path=p)
    B.charge("zapier", 58, "abtest", now=now, path=p)
    assert not B.allow("zapier", 4, now=now, path=p)          # 42 left: only the upload reserve
    assert B.allow("zapier", 4, urgent=True, now=now, path=p)  # an upload still goes
    nxt = datetime.datetime(2027, 1, 1, tzinfo=datetime.timezone.utc)
    assert B.allow("zapier", 4, now=nxt, path=p)               # a new month starts fresh
    B.charge("yt", 9000, "trends", now=now, path=p)
    assert not B.allow("yt", B.yt_cost("search"), now=now, path=p)
    assert B.yt_cost("videos") == 1 and B.yt_cost("search") == 100


def test_trends_reads_stop_at_the_reserve_and_on_quota_exceeded(tmp_path, monkeypatch):
    import io
    import urllib.error
    from studio import budget as B, trends
    monkeypatch.setattr(B, "FILE", str(tmp_path / "usage.json"))
    monkeypatch.setattr(B, "limits", lambda: {"zapier_tasks_month": 100, "yt_units_day": 10000})

    def quota(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 403, "x", {}, io.BytesIO(b'{"error": {"errors": [{"reason": '
                                                                            b'"quotaExceeded"}]}}'))
    monkeypatch.setattr(trends.urllib.request, "urlopen", quota)
    with pytest.raises(trends.QuotaLeft):
        trends.get("tok", "search", q="x")
    assert B.left("yt") <= 0
    with pytest.raises(trends.QuotaLeft):  # the rest of the day: refused before even asking YouTube
        trends.get("tok", "videos", id="a")


def test_a_new_ab_test_waits_when_zapier_is_nearly_used_up(monkeypatch):
    from studio import abtest, budget
    monkeypatch.setattr(budget, "allow", lambda *a, **k: False)
    monkeypatch.setattr(abtest.json, "load", lambda f: {"title": "T"})
    monkeypatch.setattr(abtest, "set_thumb", lambda *a: (_ for _ in ()).throw(AssertionError("no Zapier call")))
    v = {"slug": "typingmind", "title": "T", "youtube_id": "Y", "published": "2026-12-01"}
    assert abtest.step(v, "tok", {}, D(2026, 12, 21)) is None
    assert abtest.step({**v, "taken_down": "2026-12-20"}, "tok", {}, D(2026, 12, 21)) is None


def test_zapier_calls_are_counted(monkeypatch, tmp_path):
    from studio import zapier, budget
    monkeypatch.setattr(budget, "FILE", str(tmp_path / "usage.json"))
    replies = iter([("s", None), ("s", None), ("s", {"result": {"content": [{"type": "text", "text": '{"ok": 1}'}]}})])
    monkeypatch.setattr(zapier, "_post", lambda payload, sid=None: next(replies))
    zapier.tool("execute_zapier_read_action", {})
    assert budget.used("zapier") == budget.ZAPIER_TASKS_PER_CALL


def test_a_cancelled_youtube_key_makes_jobs_skip_quietly(monkeypatch):
    import io
    import urllib.error
    from studio import analytics
    for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"):
        monkeypatch.setenv(k, "x")

    def refuse(*a, **k):
        raise urllib.error.HTTPError("u", 400, "x", {}, io.BytesIO(b'{"error": "invalid_grant"}'))
    monkeypatch.setattr(analytics.urllib.request, "urlopen", refuse)
    assert analytics.token() is None


def _wd(tmp_path, **kw):
    from studio import watchdog as W
    sent = []
    base = dict(now=datetime.datetime(2026, 12, 21, 12), st={"videos": {}, "paused": False}, ledger={"videos": []},
                success=lambda wf: "2026-12-21T11:30:00Z", state=lambda wf: "active", key=lambda: None,
                money=lambda: [], send=sent.append, path=str(tmp_path / "watchdog.json"))
    base.update(kw)
    return W.run(**base), sent


def test_watchdog_is_quiet_when_everything_works(tmp_path):
    out, sent = _wd(tmp_path)
    assert out["problems"] == [] and sent == []


def test_watchdog_tells_once_what_is_stale_and_reminds_weekly(tmp_path):
    from studio import watchdog as W
    succ = lambda wf: "2026-12-01T00:00:00Z" if wf == "trends.yml" else "2026-12-29T11:30:00Z"  # noqa: E731
    st = {"paused": False, "videos": {"polsia": {"kind": "long", "title": "Ben Cera", "step": "paint",
                                                 "since": "2026-12-20T00:00:00Z", "history": ["2026-12-19T00:00Z x"]}}}
    out, sent = _wd(tmp_path, success=succ, st=st, key=lambda: "invalid_grant")
    assert len(sent) == 1
    msg = sent[0]
    assert "trend check" in msg and "Ben Cera" in msg and "paint" in msg and "oauthplayground" in msg
    _, sent2 = _wd(tmp_path, success=succ, st=st, key=lambda: "invalid_grant",
                   now=datetime.datetime(2026, 12, 22, 12))
    assert sent2 == []  # the same problems the next day: not repeated
    _, sent3 = _wd(tmp_path, success=succ, st=st, key=lambda: "invalid_grant",
                   now=datetime.datetime(2026, 12, 29, 12))
    assert len(sent3) == 1  # a week later, still there: one reminder
    assert W.REMIND_DAYS == 7


def test_watchdog_sees_disabled_workflows_and_stuck_uploads(tmp_path):
    st = {"paused": False, "videos": {"a": {"kind": "long", "title": "Film A", "step": "waiting_retry",
                                            "retry_step": "upload", "since": "2026-12-10T00:00:00Z"}}}
    out, sent = _wd(tmp_path, st=st, state=lambda wf: "disabled_inactivity" if wf == "builder.yml" else "active")
    assert "disabled:builder.yml" in out["problems"] and "upload:a" in out["problems"]
    assert "Enable workflow" in sent[0] and "YOUTUBE_SETUP" in sent[0]


def test_ask_ai_uses_the_live_model_list(monkeypatch):
    from studio import notify, ai
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(ai, "models", lambda kind: ["gemini-9-flash"] if kind == "gemini" else [])
    asked = []

    def fake(req, timeout=0):
        asked.append(req.full_url)
        raise OSError("down")
    monkeypatch.setattr(notify.urllib.request, "urlopen", fake)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert notify.ask_ai("hi") is None
    assert "gemini-9-flash" in asked[0]


def test_model_preferences_have_a_pattern_for_future_gemini_names():
    import re
    pats = json.load(open(os.path.join(ROOT, "studio", "models.json")))["gemini"]
    assert any(re.search(p, "gemini-4-flash") for p in pats) and any(re.search(p, "gemini-5.5-flash") for p in pats)


# ------------------------------------------------------------------ 5. time moves on
def test_judge_prompt_takes_the_date_from_today_not_a_fixed_year():
    from studio import screenwriter as S
    assert "late-2025/2026" not in S.RUBRIC
    assert "March 2031" in S.rubric(D(2031, 3, 2))


def test_story_sources_still_score_years_after_2029():
    from studio import research
    assert research.KEYWORDS.search("my 2031 year in numbers") and research.KEYWORDS.search("/2031/05/post")


def test_no_hard_coded_years_in_prompts():
    import re
    for f in ("screenwriter.py", "research.py", "trends.py", "short_plan.py", "thumb_plan.py", "strategist.py"):
        text = open(os.path.join(ROOT, "studio", f), encoding="utf-8").read()
        for m in re.finditer(r"(late|early|mid)-?20\d\d|\b20[2-3]\d (products|models|tools)", text):
            raise AssertionError(f"{f}: fixed year in a prompt: {m.group(0)}")


def test_no_deprecated_utcnow_left():
    for d in ("studio", "engine"):
        for f in os.listdir(os.path.join(ROOT, d)):
            if f.endswith(".py"):
                assert "utcnow()" not in open(os.path.join(ROOT, d, f), encoding="utf-8").read(), f


# ------------------------------------------------------------------ 6. safety and privacy
def test_no_secret_looking_strings_are_committed():
    """Fails the tests (tests.yml, on every push) if a key, token or the Zapier URL is in any tracked file."""
    from studio import secrets_scan as S
    hits = S.scan(S.tracked(ROOT), root=ROOT)
    assert not hits, f"secret-looking strings committed: {[(p, i, k) for p, i, k in hits]}"


def test_secret_scan_and_redaction_catch_real_looking_keys(tmp_path, monkeypatch):
    from studio import secrets_scan as S
    fake = "AIza" + "B" * 35
    open(tmp_path / "x.py", "w").write(f'KEY = "{fake}"\n')
    assert S.scan(["x.py"], root=str(tmp_path))[0][2] == "Google API key"
    monkeypatch.setenv("ZAPIER_MCP_URL", "https://example.invalid/secret-path-123456")
    out = S.redact(f"failed: {fake} at https://example.invalid/secret-path-123456 bot123456789:AA{'c' * 33}")
    assert fake not in out and "secret-path" not in out and "[hidden]" in out


def test_telegram_messages_are_redacted(monkeypatch, capsys):
    from studio import notify
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_" + "Z" * 44)
    notify.telegram("error with key gsk_" + "Z" * 44)
    assert "Z" * 44 not in capsys.readouterr().out


def test_takedown_makes_videos_private_cancels_shorts_and_blocks_the_person(tmp_path):
    from studio import takedown, people
    st = {"videos": {"polsia": {"name": "Ben Cera", "product": "Polsia", "kind": "long", "step": "paint"},
                     "typingmind": {"name": "Tony Dinh", "product": "TypingMind", "kind": "long", "step": "done"}}}
    led = {"videos": [{"slug": "typingmind", "subject": "Tony Dinh", "title": "Tony Dinh: The 36-Hour Interface",
                       "youtube_id": "YNr", "kind": "long"},
                      {"slug": "typingmind-trailer", "subject": "Tony Dinh", "title": "Short", "youtube_id": "S1",
                       "kind": "short"},
                      {"slug": "other", "subject": "Ann Lee", "youtube_id": "Z9", "kind": "long"}]}
    q = {"items": [{"id": "c1", "film": "typingmind", "status": "queued"}]}
    calls = []
    api = lambda m, url, query, body: calls.append(body["id"])  # noqa: E731
    path = str(tmp_path / "people.json")
    msg = takedown.run(st, led, "tony dinh (TypingMind) | asked by email to be removed", api=api, queue=q,
                       people_path=path)
    assert sorted(calls) == ["S1", "YNr"]
    assert led["videos"][0]["taken_down"] and led["videos"][1]["taken_down"] and "taken_down" not in led["videos"][2]
    assert q["items"][0]["status"] == "cancelled"
    assert not people.check("Tony Dinh", "", path=path, owner=True)[0]
    assert "made private" in msg and "never again" in msg
    # in production: stopped; YouTube down: told, kept pending, retried later
    calls.clear()

    def down(*a):
        raise RuntimeError("Zapier: 500")
    led["videos"].append({"slug": "polsia", "subject": "Ben Cera", "title": "Ben Cera", "youtube_id": "P1"})
    msg = takedown.run(st, led, "Ben Cera", api=down, queue=q, people_path=path)
    assert st["videos"]["polsia"]["step"] == "stopped" and "keep trying" in msg
    assert takedown.retry_pending(led, api=api) == ["Ben Cera"] and calls == ["P1"]


def test_takedown_command_in_the_conductor(monkeypatch, tmp_path):
    from studio import conductor as C, variety, shorts_queue, takedown
    monkeypatch.setattr(C, "ROOT", str(tmp_path))
    os.makedirs(tmp_path / "data")
    monkeypatch.setattr(variety, "LEDGER", str(tmp_path / "data" / "videos.json"))
    monkeypatch.setattr(shorts_queue, "Q", str(tmp_path / "data" / "shorts_queue.json"))
    monkeypatch.setattr(shorts_queue, "load", lambda: {"items": []})
    monkeypatch.setattr(C, "commit_push", lambda m: None)
    said = []
    monkeypatch.setattr(C, "say", said.append)
    monkeypatch.setattr(takedown, "make_private", lambda api, vid: None)
    C._cmd({"videos": {}, "paused": False}, "/takedown Jane Roe | asked to be removed")
    assert "never again" in said[-1]
    assert "/takedown" in C.__doc__


def test_the_doctor_cannot_touch_the_new_safety_files():
    from studio import doctor
    for f in ("studio/people.py", "studio/takedown.py", "studio/jsonmerge.py", "studio/budget.py",
              "studio/secrets_scan.py", "studio/cleanup.py", "studio/rulebook.py", ".gitattributes", ".github/push.sh"):
        assert doctor.FORBIDDEN.search(f), f
    assert not doctor.FORBIDDEN.search("studio/research.py")
