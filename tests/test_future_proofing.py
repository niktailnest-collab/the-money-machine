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
    monkeypatch.setattr(people, "FILE", path)
    people.save(_reg(), path)
    monkeypatch.setattr(variety, "LEDGER", str(tmp_path / "videos.json"))
    monkeypatch.setattr(research, "ROOT", str(tmp_path))
    monkeypatch.setattr(research.time, "sleep", lambda s: None)
    monkeypatch.setattr(trends, "notes", lambda k: "")
    monkeypatch.setattr(search, "search", lambda q, n: [{"title": "t", "url": f"https://u/{q[:3]}", "snippet": ""}])
    monkeypatch.setattr(search, "hn", lambda q, n: [])
    seen = {}

    def gen(prompt, **k):
        seen["prompt"] = prompt
        u = "https://u/sol"
        return {"topics": [{"name": "Tony Dinh (TypingMind)", "product": "TypingMind", "urls": [u]},
                           {"name": "Ben Cera / Polsia", "product": "Polsia", "urls": [u]},
                           {"name": "Danny Postma", "product": "HeadshotPro", "urls": [u]},
                           {"name": "Danny Postma", "product": "HeadshotPro AI", "urls": [u]}]}
    monkeypatch.setattr(ai, "generate", gen)
    out = research.topics()
    assert [t["name"] for t in out["topics"]] == ["Danny Postma"]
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
