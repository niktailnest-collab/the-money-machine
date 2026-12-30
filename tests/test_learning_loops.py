"""The studio's self-learning, end to end (20 Dec 2026: "is it really learning and actually using what it learns?").

Each test feeds realistic fake evidence (YouTube searches, watched videos, viewer numbers, A/B test results) through
the real learning code, then checks that the NEXT film's and its Short's prompts or settings really change.
No network: the AI, YouTube and Gemini are faked; every data file lives in a temporary folder.
"""
import datetime
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
YEAR = str(datetime.date.today().year)


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Every learning file in a temporary folder (the real data/ is never touched)."""
    from studio import (trends, strategist, variety, analytics, short_plan, screenwriter, thumb_plan, abtest, ai,
                        notify)
    from engine import style
    data = tmp_path / "data"
    (data / "study").mkdir(parents=True)
    (data / "timelines").mkdir()
    (data / "thumbs").mkdir()
    (tmp_path / "episodes").mkdir()
    real = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.symlink(os.path.join(real, "assets"), str(tmp_path / "assets"))  # (the engine's sound list, read-only)
    monkeypatch.setattr(trends, "OUT", str(data / "trends.json"))
    monkeypatch.setattr(strategist, "ROOT", str(tmp_path))
    monkeypatch.setattr(strategist, "PLAYBOOK", str(data / "playbook.json"))
    monkeypatch.setattr(strategist, "QUEUE", str(data / "study_queue.json"))
    monkeypatch.setattr(strategist, "STUDY", str(data / "study"))
    monkeypatch.setattr(strategist, "WATCHED", str(data / "study" / "watched.json"))
    monkeypatch.setattr(style, "ROOT", str(tmp_path))  # (style.load reads <ROOT>/data/playbook.json)
    monkeypatch.setattr(variety, "LEDGER", str(data / "videos.json"))
    monkeypatch.setattr(analytics, "ROOT", str(tmp_path))
    monkeypatch.setattr(analytics, "LESSONS_T", str(data / "thumb_lessons.json"))
    monkeypatch.setattr(analytics, "LESSONS_S", str(data / "short_lessons.json"))
    monkeypatch.setattr(short_plan, "ROOT", str(tmp_path))
    monkeypatch.setattr(screenwriter, "ROOT", str(tmp_path))
    monkeypatch.setattr(thumb_plan, "LESSONS", str(data / "thumb_lessons.json"))
    monkeypatch.setattr(abtest, "ROOT", str(tmp_path))
    monkeypatch.setattr(abtest, "TITLE_LESSONS", str(data / "title_lessons.json"))
    monkeypatch.setattr(abtest, "THUMB_LESSONS", str(data / "thumb_lessons.json"))
    monkeypatch.setattr(notify, "telegram", lambda *a, **k: None)
    monkeypatch.setattr(strategist.time, "sleep", lambda s: None)  # (retries of a busy service: no real waiting)
    monkeypatch.setattr(ai, "models", lambda kind: [])

    def no_ai(*a, **k):
        raise AssertionError("an AI call this test didn't expect")
    monkeypatch.setattr(ai, "generate", no_ai)
    variety.save_ledger({"videos": [], "lessons": []})
    return tmp_path


def write(path, obj):
    os.makedirs(os.path.dirname(str(path)), exist_ok=True)
    json.dump(obj, open(path, "w", encoding="utf-8"))


def film_sb(slug="ada", rules=None, knobs=None):
    sb = {"slug": slug, "title": "Ada built a booking bot", "film": slug, "kind": "long", "style": "cartoon",
          "recipe": {"structure": "cold_open"},
          "chars": {"narr": {"name": None}, "ada": {"name": "Ada", "design": {"hair": "bob"}, "desc": "Ada, 30s"}},
          "shots": {"a01": {"set": True, "prompt": "A small bakery kitchen in Lisbon, 2025."}},
          "lines": [{"id": "A01", "spk": "narr", "text": "Ada ran a bakery in Lisbon.", "sub": "Ada ran a bakery."},
                    {"id": "A02", "spk": "ada", "text": "I built a bot for 40 dollars.", "sub": "I built a bot for $40."},
                    {"id": "A03", "spk": "narr", "text": "Bookings doubled in 2025.", "sub": "Bookings doubled."}],
          "beats": [{"shots": ["a01"], "lines": [["A01", 0, 3], ["A02", 3, 6]], "mood": "calm"},
                    {"shots": ["a01"], "lines": [["A03", 6, 9]], "mood": "hype"}],
          "recap": ["Ada built a booking bot for $40"]}
    if rules is not None:
        sb["playbook_rules"] = rules
    if knobs is not None:
        sb["style_knobs"] = knobs
    return sb


# ------------------------------------------------------------------ loop 1: the weekly trend check
def fake_youtube(videos, hidden=()):
    """A fake YouTube Data API: search -> ids, videos -> details, channels -> subscriber counts."""
    calls = []

    def get(tok, path, **p):
        calls.append((path, p))
        if path == "search":
            short = p.get("videoDuration") == "short"
            return {"items": [{"id": {"videoId": v["id"]}} for v in videos if (v["min"] <= 3) == short]}
        if path == "videos":
            ids = p["id"].split(",")
            return {"items": [{"id": v["id"], "snippet": {"channelId": v["ch"], "title": v["title"],
                                                          "channelTitle": v["ch"], "publishedAt": "2026-12-10T00:00:00Z",
                                                          "thumbnails": {}},
                               "statistics": {"viewCount": str(v["views"])},
                               "contentDetails": {"duration": f"PT{int(v['min'])}M{int(v['min'] * 60) % 60}S"}}
                              for v in videos if v["id"] in ids]}
        if path == "channels":
            return {"items": [{"id": c, "statistics": {"subscriberCount": str(s), "hiddenSubscriberCount": c in hidden}}
                              for c, s in {v["ch"]: v["subs"] for v in videos}.items() if c in p["id"].split(",")]}
        raise AssertionError(path)
    return get, calls


NICHE_VIDEOS = [
    {"id": "big1", "title": "She built a $40k MRR booking bot with no code", "ch": "small", "subs": 2000,
     "views": 90000, "min": 18},
    {"id": "big2", "title": "How a solo founder runs a $1M AI company", "ch": "mid", "subs": 50000,
     "views": 200000, "min": 22},
    {"id": "off1", "title": "ARTEX Explained: The AI Hacking Tool", "ch": "sec", "subs": 1000, "views": 400000,
     "min": 20},
    {"id": "hid1", "title": "I built an AI startup in a weekend", "ch": "hidden", "subs": 0, "views": 500000,
     "min": 15},
    {"id": "ok3", "title": "Bootstrapped AI app: revenue breakdown", "ch": "c3", "subs": 9000, "views": 20000,
     "min": 12},
    {"id": "ok4", "title": "The indie hacker who launched 12 AI apps", "ch": "c4", "subs": 4000, "views": 9000,
     "min": 9},
    {"id": "ok5", "title": "From side project to business with AI agents", "ch": "c5", "subs": 30000,
     "views": 40000, "min": 11},
    {"id": "sh1", "title": "He built an AI app in 48 hours #shorts", "ch": "s1", "subs": 1500, "views": 60000,
     "min": 0.7},
    {"id": "sh2", "title": "Funny cat compilation #shorts", "ch": "s2", "subs": 1000, "views": 900000, "min": 0.5},
]


def test_trend_check_follows_its_brief_and_reaches_stories_films_shorts_and_thumbnails(world, monkeypatch):
    from studio import trends, ai, research, search, screenwriter, short_plan, thumb_plan, variety
    write(trends.OUT, {"story_brief": "old brief", "search_terms": ["no-code founders 2024"]})
    get, calls = fake_youtube(NICHE_VIDEOS, hidden={"hidden"})
    monkeypatch.setattr(trends, "get", get)
    monkeypatch.setattr(trends, "token", lambda: "tok")
    monkeypatch.setattr(trends, "audience", lambda tok: "ages: 18-24 40%")
    seen = {}

    def fake_ai(prompt, **k):
        seen["trends"] = prompt
        return {"subjects": [{"name": "Nobody Inventedname", "product": "x"}],
                "title_patterns": ["a number + a timeframe + what they built"],
                "hooks": ["open on the night the bot took its first booking"],
                "short_hooks": ["first 3 seconds: the price tag of the tool, then the result"],
                "thumbnails": "one big real number and a worried face",
                "avoid": ["income guarantees"],
                "story_brief": "Shop owners automating bookings with AI agents are rising; course-sellers fade.",
                "search_terms": ["shop owner AI agent bookings 2024", "small business AI automation story"],
                "summary": "Shop owners using AI agents are rising."}
    monkeypatch.setattr(ai, "generate", fake_ai)
    r = trends.refresh()

    # the YouTube search followed last week's brief (its terms, in this year's words), not only fixed words
    searched = [p["q"] for path, p in calls if path == "search"]
    assert f"no-code founders {YEAR}" in searched
    assert any(p.get("videoDuration") == "short" for path, p in calls if path == "search")
    # outliers only from the niche; a hidden subscriber count can't be ranked; Shorts are studied separately
    assert "off1" not in seen["trends"] and "Hacking" not in seen["trends"]
    assert "I built an AI startup in a weekend" not in seen["trends"]
    assert "He built an AI app in 48 hours" in seen["trends"] and "cat compilation" not in seen["trends"]
    assert [v["id"] for v in r["top"]][0] == "big1"  # 45x its channel beats 4x a bigger one
    assert r["search_terms"][0] == f"shop owner AI agent bookings {YEAR}"  # (never last year's searches)
    assert r["subjects"] == []  # a name that isn't in the evidence is never kept
    assert "old brief" in seen["trends"] and "TODAY" in seen["trends"]

    # -> story search: the brief's terms and the brief itself decide who is looked for
    queries = []
    monkeypatch.setattr(search, "search", lambda q, n=8: (queries.append(q), [
        {"title": "Ada's bakery bot", "url": "https://ada.example/blog", "snippet": "how I built it"}])[1])
    monkeypatch.setattr(search, "hn", lambda q, n=10: (queries.append("hn:" + q), [])[1])
    monkeypatch.setattr(research.time, "sleep", lambda s: None)
    monkeypatch.setattr(research, "ROOT", str(world))
    topic_prompt = {}
    monkeypatch.setattr(ai, "generate", lambda p, **k: (topic_prompt.update(p=p), {"topics": []})[1])
    research.topics()
    assert queries[0] == f"shop owner AI agent bookings {YEAR}"
    assert not set(queries) & set(research.FALLBACK_SEARCHES)
    assert "Shop owners automating bookings" in topic_prompt["p"]
    assert any(q.startswith("hn:shop owner AI agent bookings") for q in queries)

    # -> the film writer (spine), the Short writer and the thumbnail planner
    led = variety.load_ledger()
    assert "a number + a timeframe" in screenwriter.learned_now(led)["spine"]
    assert "price tag of the tool" in short_plan.learned_text()
    assert "one big real number" in thumb_plan.trend_note()


def test_story_search_falls_back_only_without_a_brief(world, monkeypatch):
    from studio import research, search, ai
    queries = []
    monkeypatch.setattr(search, "search", lambda q, n=8: (queries.append(q), [])[1])
    monkeypatch.setattr(search, "hn", lambda q, n=10: [])
    monkeypatch.setattr(research.time, "sleep", lambda s: None)
    monkeypatch.setattr(research, "ROOT", str(world))
    monkeypatch.setattr(ai, "generate", lambda p, **k: {"topics": []})
    research.topics()
    assert queries == research.FALLBACK_SEARCHES + research.NEWS_SEARCHES


# ------------------------------------------------------------------ loop 2: the weekly strategist
def test_scout_picks_niche_outliers_and_shorts(world, monkeypatch):
    from studio import trends, strategist, variety, analytics
    get, _ = fake_youtube(NICHE_VIDEOS, hidden={"hidden"})
    monkeypatch.setattr(trends, "get", get)
    monkeypatch.setattr(analytics, "token", lambda: "tok")
    variety.save_ledger({"videos": [{"slug": "ada", "kind": "long", "youtube_id": "OURS1", "title": "Ada"},
                                    {"slug": "ada-trailer", "kind": "short", "youtube_id": "OURS2"}]})
    q = strategist.scout()
    ids = [v["id"] for v in q["videos"]]
    assert ids[0] == "big1" and "off1" not in ids and "hid1" not in ids and "sh2" not in ids
    assert [v["id"] for v in q["videos"] if v.get("short") and v["channel"] != "ours"] == ["sh1"]
    assert {"OURS1", "OURS2"} <= set(ids)


def test_watching_retries_a_busy_service_later_best_outliers_first(world, monkeypatch):
    from studio import strategist, watcher
    videos = [{"id": "low", "outlier": 1.2, "channel": "x"}, {"id": "top", "outlier": 40, "channel": "y"},
              {"id": "shortie", "outlier": 9, "channel": "z", "short": True},
              {"id": "ours1", "channel": "ours"}, {"id": "gone", "outlier": 5, "channel": "w"},
              {"id": "seen", "outlier": 3, "channel": "v"}]
    write(os.path.join(strategist.STUDY, "2026-12-13.json"),
          [{"id": "seen", "production": {"camera_changes_per_min": 9}}])
    tries, slept = [], []
    busy = {"top": 2, "low": 1}

    def fake_watch(vid, short=False, quick=False):
        assert quick  # (no waiting inside: the strategist spreads the retries over the run)
        tries.append(vid)
        if vid == "gone":
            watcher.last_problem = "unreadable"
            return None
        if busy.get(vid):
            busy[vid] -= 1
            watcher.last_problem = "busy"
            return None
        watcher.last_problem = ""
        return {"camera_changes_per_min": 12.0, "short": short}
    monkeypatch.setattr(watcher, "watch", fake_watch)
    monkeypatch.setattr(watcher, "key", lambda: "k")
    clock = [0.0]

    def sleep(s):
        slept.append(s)
        clock[0] += s
    between = []
    got = strategist.watch_all(videos, sleep=sleep, clock=lambda: clock[0], between=lambda: between.append(1))
    assert tries[0] == "top" and tries[1] == "shortie"  # strongest outliers first, Shorts and ours take turns
    assert set(got) == {"top", "low", "shortie", "ours1", "seen"}  # everything watchable was watched in the end
    assert tries.count("gone") == 1 and "seen" not in tries  # unwatchable not retried; last week's notes reused
    assert slept == list(strategist.RETRY_WAITS[:2]) and between == [1]  # retries spread over the run
    assert got["shortie"]["short"] is True


def test_watching_stops_within_its_time_budget(world, monkeypatch):
    from studio import strategist, watcher

    def busy(vid, short=False, quick=False):
        watcher.last_problem = "busy"
    monkeypatch.setattr(watcher, "watch", busy)
    clock = [0.0]
    monkeypatch.setattr(strategist, "WATCH_BUDGET_S", 200)
    strategist.watch_all([{"id": "a", "outlier": 2}], sleep=lambda s: clock.__setitem__(0, clock[0] + s),
                         clock=lambda: clock[0])
    assert clock[0] <= 200


def test_a_video_without_words_still_teaches_when_watched(world, monkeypatch):
    from studio import strategist, watcher
    write(strategist.QUEUE, {"videos": [{"id": "v1", "title": "T", "channel": "c", "outlier": 8}]})
    monkeypatch.setattr(watcher, "watch", lambda vid, short=False, quick=False: {
        "camera_changes_per_min": 14, "first_10_seconds": "a receipt slams onto a desk", "standout": "sound on cuts"})
    notes = strategist.study({}, sleep=lambda s: None)
    assert notes[0]["id"] == "v1" and notes[0]["production"]["camera_changes_per_min"] == 14
    assert notes[0]["hook"] == "a receipt slams onto a desk"


def decide_answer(new_rules, keep=(), drop=()):
    return {"new_rules": new_rules, "keep": list(keep), "drop": list(drop), "voice": {"narr_ex": 0.7, "char_ex": 0.8},
            "memo": "Shop-owner stories with real numbers are rising; we'll try a faster camera."}


def test_strategist_rules_reach_the_next_film_its_short_and_settings(world, monkeypatch):
    from studio import strategist, ai, screenwriter, short_plan, variety
    from engine import style
    write(strategist.QUEUE, {"videos": [{"id": "big1", "title": "T", "channel": "c", "outlier": 45}]})
    monkeypatch.setattr(strategist.urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(OSError()))
    from studio import watcher
    monkeypatch.setattr(watcher, "watch", lambda vid, short=False, quick=False: {"camera_changes_per_min": 20})
    transcripts = {"big1": {"lines": [{"t": i * 3, "text": f"Sentence number {i} about the bot."} for i in range(8)]}}
    prompts = []

    def fake_ai(prompt, **k):
        prompts.append(prompt)
        if "Break down HOW this video works" in prompt:
            return {"hook": "opens on the first booking", "why_it_works": "stakes in 5 s"}
        if "You are this channel's strategist" in prompt:
            return decide_answer([
                {"area": "hook", "rule": "Open on the first real booking, with its date and price.", "evidence": ["big1"]},
                {"area": "short", "rule": "Short line 1 names the tool and its price.", "evidence": ["sh1", "sh2"]},
                {"area": "style", "rule": "Change camera set-ups more often.", "evidence": ["big1", "big2"],
                 "knobs": {"camera_secs": 2.5}}])
        if "These are new rules for our next films" in prompt:
            return {"rules": [{"id": "R001", "verdict": "fits", "rule": "Open on the first real booking, with its "
                               "date and price.", "uses": ["narration"]},
                              {"id": "R002", "verdict": "fits", "rule": "Short line 1 names the tool and its price.",
                               "uses": ["short"]},
                              {"id": "R003", "verdict": "fits", "rule": "Change camera set-ups more often.",
                               "uses": ["camera"]}]}
        raise AssertionError(prompt[:200])
    monkeypatch.setattr(ai, "generate", fake_ai)
    pb = strategist.decide(transcripts)
    assert "production" in prompts[1] and '"camera_changes_per_min": 20' in prompts[1]  # it watched, then decided
    areas = {r["area"]: r for r in pb["rules"]}
    assert set(areas) == {"hook", "short", "style"} and all(r["status"] == "trial" for r in pb["rules"])
    # a style trial is a small, bounded step: half-way from 4.2 s towards the 2.5 s limit at most
    assert areas["style"]["knobs"] == {"camera_secs": 3.35}
    assert style.load()["camera_secs"] == 3.35 and pb["voice"] == {"narr_ex": 0.7, "char_ex": 0.8}

    # -> the next film's writer (plan), its Short writer, and the frozen settings
    led = variety.load_ledger()
    got = screenwriter.learned_now(led)
    assert "first real booking" in got["spine"] and "Short line 1" not in got["spine"]
    assert "Short line 1 names the tool" in got["short"]
    assert got["style_knobs"]["camera_secs"] == 3.35 and set(got["rules"]) == {"R001", "R002", "R003"}
    assert "Short line 1 names the tool" in short_plan.learned_text()
    assert strategist.voice_energy() == (0.7, 0.8)  # (the writer's voices take this energy)


def test_script_rules_reach_every_chapter(world, monkeypatch):
    from studio import strategist, screenwriter, variety
    strategist.save_playbook({"rules": [
        {"id": "R001", "area": "script", "rule": "Explain each tool with a kitchen analogy first.", "status": "trial"},
        {"id": "R002", "area": "hook", "rule": "Open on the stakes.", "status": "trial"}], "voice": {}})
    variety.save_ledger({"videos": [], "lessons": ["Viewers leave during long narration with no graphic."]})
    got = screenwriter.learned_now(variety.load_ledger())
    assert "kitchen analogy" in got["chapter"] and "long narration" in got["chapter"]
    assert "Open on the stakes" not in got["chapter"] and "Open on the stakes" in got["spine"]
    seen = []
    monkeypatch.setattr(screenwriter, "gen", lambda p, **k: (seen.append(p), "NARRATOR: x [C001]")[1])
    monkeypatch.setattr(screenwriter, "LEARNED_CH", got["chapter"])
    sp = {"title": "T", "characters": [{"name": "Ada", "real": True}], "chapters": [{"n": 2, "title": "Build"}]}
    research = {"claims": [{"id": "C001", "quote": "x", "date": "2025"}], "subject": "Ada", "product": "Bot"}
    try:
        screenwriter.write_chapter(sp, research, sp["chapters"][0], "", set(), "", "", {"NARRATOR": "narr"}, False,
                                   "(end)")
    except Exception:
        pass
    assert seen and "kitchen analogy" in seen[0] and "long narration" in seen[0]


def test_keep_needs_real_results_and_shorts_judge_short_rules(world, monkeypatch):
    from studio import strategist, ai, variety
    strategist.save_playbook({"rules": [
        {"id": "R001", "area": "hook", "rule": "Open on the stakes.", "status": "trial", "tried_in": ["ada"]},
        {"id": "R002", "area": "short", "rule": "Name the tool first.", "status": "trial", "tried_in": ["ada"]}],
        "voice": {"narr_ex": 0.6, "char_ex": 0.75}, "memos": []})
    write(os.path.join(str(world), "episodes", "ada", "storyboard.json"), film_sb(rules=["R001", "R002"],
                                                                                 knobs={"camera_secs": 3.0}))
    # the film's ledger entry gets the rules at approval; the trailer Short's entry appears only at upload, without
    variety.save_ledger({"videos": [
        {"slug": "ada", "kind": "long", "youtube_id": "Y1", "playbook_rules": ["R001", "R002"],
         "results": {"views": 30, "avg_view_pct": 41}},
        {"slug": "ada-trailer", "kind": "short", "youtube_id": "Y2", "results": {"views": 2500, "avg_view_pct": 88}}]})
    write(strategist.QUEUE, {"videos": [{"id": "Y1", "title": "Ada", "channel": "ours"}]})
    from studio import watcher
    monkeypatch.setattr(watcher, "watch", lambda *a, **k: None)
    monkeypatch.setattr(strategist.urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(OSError()))
    seen = []

    def fake_ai(prompt, **k):
        seen.append(prompt)
        if "Break down HOW" in prompt:
            return {"hook": "x"}
        return decide_answer([], keep=["R001", "R002"])
    monkeypatch.setattr(ai, "generate", fake_ai)
    pb = strategist.decide({"Y1": {"lines": [{"t": i, "text": "w w w."} for i in range(6)]}})
    st = {r["id"]: r["status"] for r in pb["rules"]}
    assert st == {"R001": "trial", "R002": "kept"}  # 30 views can't judge a film rule; 2,500 Short views can
    res = strategist.our_results()
    short = next(o for o in res if o["kind"] == "short")
    assert short["rules_tried"] == ["R001", "R002"]  # the trailer Short inherits its film's rules
    film = next(o for o in res if o["kind"] == "long")
    assert film["style"]["camera_secs"] == 3.0  # style trials are judged with the settings each film used
    assert '"min_views_to_judge": 100' in seen[-1]


def test_rules_the_engine_cannot_do_are_set_aside_not_tried(world, monkeypatch):
    from studio import strategist, ai
    strategist.save_playbook({"rules": [
        {"id": "R001", "area": "script", "rule": "Pull the AI out of a drawer.", "status": "trial", "tried_in": []}],
        "voice": {}})
    monkeypatch.setattr(ai, "generate", lambda p, **k: {"rules": [
        {"id": "R001", "verdict": "fits", "rule": "Pull the AI out of a drawer.", "uses": ["drawer"]}]})
    pb = strategist.fit()
    assert pb["rules"][0]["status"] == "needs_build" and pb["needs_build"][0]["id"] == "R001"
    strategist.save_playbook(pb)
    assert strategist.notes("writer") == "" and strategist.shown_ids() == []


def test_record_use_credits_the_film_and_its_short(world):
    from studio import strategist
    strategist.save_playbook({"rules": [{"id": "R001", "area": "short", "rule": "x", "status": "trial"}]})
    write(os.path.join(str(world), "episodes", "ada", "storyboard.json"), film_sb(rules=["R001"]))
    assert strategist.record_use("ada") == ["R001"]
    assert strategist.load_playbook()["rules"][0]["tried_in"] == ["ada"]
    assert strategist.rules_of({"slug": "ada-trailer", "kind": "short"},
                               {"ada": {"playbook_rules": ["R001"]}}) == ["R001"]


def test_style_rules_change_the_camera_and_sound(world, tmp_path):
    """A style trial's knobs, frozen into the storyboard, change how the cartoon is directed and mixed."""
    pytest.importorskip("cairocffi")
    pytest.importorskip("numpy")
    from engine import style
    from engine.cartoon import Director
    base = film_sb()
    beats = [{"t0": 0, "t1": 24, "shots": ["a01"], "lines": [("A01", 0.2, 12.0), ("A02", 12.2, 24.0)],
              "scene": {"who": {"ada": "left"}}}]
    slow = Director(dict(base, style_knobs={"camera_secs": 6.5}), beats, {}, {})
    fast = Director(dict(base, style_knobs={"camera_secs": 2.5, "cut_whoosh": 0.5}), beats, {}, {})
    assert len(fast.scenes[0].shots) > len(slow.scenes[0].shots)
    assert any(k == "whoosh" for _, k in fast.scenes[0].events())
    assert not any(k == "whoosh" for _, k in slow.scenes[0].events())
    # the film's and the Short's sound effects are scaled by the film's own frozen sfx_level
    assert style.of({"style_knobs": {"sfx_level": 0.4}})["sfx_level"] == 0.4
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for f in ("studio/film.py", "studio/trailer.py"):
        assert 'style.of(sb)["sfx_level"]' in open(os.path.join(root, f), encoding="utf-8").read(), f
    # a dropped trial stops applying to new films (its knobs are ignored), a frozen film keeps what it used
    write(os.path.join(str(world), "data", "playbook.json"), {"rules": [
        {"id": "R1", "area": "style", "status": "dropped", "knobs": {"camera_secs": 2.5}}]})
    assert style.load()["camera_secs"] == style.DEFAULTS["camera_secs"]


def test_graphics_share_follows_the_frozen_style(world, monkeypatch):
    from studio import short_plan, ai
    seen = []
    monkeypatch.setattr(ai, "generate", lambda p, **k: (seen.append(p), {})[1])
    short_plan.write_story(film_sb(knobs={"graphics_share": 0.85}), tries=1, learned="")
    assert "At least 85% of narration lines show a graphic" in seen[0]


# ------------------------------------------------------------------ loop 3: weekly analytics
def test_analytics_lessons_reach_the_film_short_and_thumbnail_writers(world, monkeypatch):
    from studio import analytics, ai, variety, screenwriter, short_plan, thumb_plan
    slug = "ada"
    write(os.path.join(str(world), "episodes", slug, "storyboard.json"), film_sb())
    write(os.path.join(str(world), "data", "timelines", f"{slug}.json"),
          [{"t0": 0, "t1": 60, "lines": [["A01", 0, 30]], "mood": "calm", "shots": ["a01"],
            "scene": {"who": {"ada": "left"}, "shows": {}}},
           {"t0": 60, "t1": 600, "lines": [["A02", 60, 600]], "mood": "hype", "shots": ["a01"]}])
    curve = [[i / 40, 1 - i / 80 - (0.2 if i >= 4 else 0)] for i in range(40)]
    video = {"slug": slug, "kind": "long", "youtube_id": "Y1", "recipe": {"structure": "cold_open"},
             "title": "Ada"}
    asked = []
    monkeypatch.setattr(ai, "generate", lambda p, **k: (asked.append(p),
                                                         "Show a graphic within 20 seconds of a narrator stretch.")[1])
    res = {"retention": curve}
    lesson = analytics.drop_lessons(video, res)
    assert "no graphics, only people talking" in asked[0] and res["drops"]
    assert analytics.drop_lessons(video, {"retention": curve}, prev=res["drops"]) is None  # same drops: no repeat
    led = variety.load_ledger()
    led["lessons"].append(lesson)
    variety.save_ledger(led)
    got = screenwriter.learned_now(variety.load_ledger())
    assert "Show a graphic within 20 seconds" in got["spine"] and "Show a graphic within 20 seconds" in got["chapter"]

    # Shorts: where Short viewers swiped away -> the next Short's script
    write(os.path.join(str(world), "data", "timelines", f"{slug}-trailer.json"),
          {"hook": "Ada built a bot", "end": "How", "total": 45,
           "lines": [{"t0": 0, "t1": 3, "spk": "narr", "sub": "Ada ran a bakery."},
                     {"t0": 3, "t1": 8, "spk": "ada", "sub": "I built a bot."}]})
    led = {"videos": [{"slug": f"{slug}-trailer", "kind": "short", "title": "Ada #shorts",
                       "results": {"views": 900, "avg_view_pct": 61, "subs_per_1k": 1.1,
                                   "retention": [[0, 1.0], [0.07, 0.62], [0.2, 0.5]]}}]}
    monkeypatch.setattr(ai, "generate", lambda p, **k: (asked.append(p), {"lessons": [
        "Name the person and the tool in the first line: 38% left in the first 3 seconds."]})[1])
    assert analytics.short_lessons(led)
    assert '"still_watching_at_3s": 0.62' in asked[-1]  # (the learner sees where Short viewers swiped away)
    assert "38% left in the first 3 seconds" in short_plan.learned_text()

    # thumbnails: best vs worst by click score -> the thumbnail planner
    from PIL import Image
    vids = []
    for i, ctr in enumerate((9.0, 2.0, 5.0)):
        s = f"f{i}"
        Image.new("RGB", (64, 36)).save(os.path.join(str(world), "data", "thumbs", f"{s}.jpg"))
        vids.append({"slug": s, "title": s, "thumb": {"layout": "number_hero"},
                     "results": {"ctr": ctr, "avg_view_pct": 40, "thumb_score": ctr / 10}})
    monkeypatch.setattr(ai, "generate", lambda p, **k: {"lessons": ["A single big number beats two faces: "
                                                                     "9% vs 2% clicks."]})
    assert analytics.thumb_lessons({"videos": vids})
    seen = []
    monkeypatch.setattr(ai, "generate", lambda p, **k: (seen.append(p), {"concepts": []})[1])
    thumb_plan.concepts_ai(film_sb(), [])
    assert "A single big number beats two faces" in seen[0]


def test_analytics_workflow_commits_what_it_writes():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    wf = open(os.path.join(root, ".github", "workflows", "analytics.yml")).read()
    for f in ("data/videos.json", "data/thumb_lessons.json", "data/short_lessons.json"):
        assert f in wf, f
    wf = open(os.path.join(root, ".github", "workflows", "strategist.yml")).read()
    assert "data/playbook.json data/study" in wf and "strategist.py watch" in wf
    wf = open(os.path.join(root, ".github", "workflows", "abtest.yml")).read()
    assert "data/title_lessons.json data/thumb_lessons.json" in wf
    assert "git add data/trends.json" in open(os.path.join(root, ".github", "workflows", "trends.yml")).read()
    # the Short's script timings reach data/timelines (the Shorts learner reads <slug>-trailer.json)
    assert "short_timeline.json" in open(os.path.join(root, ".github", "workflows", "film_cut.yml")).read()
    assert '"*timeline.json"' in open(os.path.join(root, ".github", "workflows", "film_upload.yml")).read()


# ------------------------------------------------------------------ loop 4: title and thumbnail tests
def test_ab_tests_write_lessons_the_next_titles_and_thumbnails_follow(world, monkeypatch):
    from studio import abtest, screenwriter, thumb_plan, variety, ai
    slug = "ada"
    write(os.path.join(str(world), "episodes", slug, "storyboard.json"), film_sb())
    write(os.path.join(str(world), "episodes", slug, "thumb_choice.json"), {"chosen": 1, "options": [
        {"n": 1, "layout": "two_characters", "emotion": "doubtful", "text": "short", "light": "night_glow",
         "accent": "orange", "words": "ADA"},
        {"n": 2, "layout": "number_hero", "emotion": "quiet_shock", "text": "hook", "light": "golden",
         "accent": "lime", "words": "$40 BOT"}]})
    v = {"slug": slug, "kind": "long", "youtube_id": "Y1", "title": "Ada built a booking bot",
         "published": "2026-11-01", "thumb": {"layout": "two_characters"}}
    monkeypatch.setattr(abtest, "other_thumb", lambda v, sb, st: ("https://x/thumbnail_2.jpg", "2"))
    nums = {"A": (1000, 3.0, 40), "B": (1000, 4.2, 41)}

    def reach(tok, vid, start, end):
        return nums["B" if start >= datetime.date(2026, 12, 5) else "A"]
    monkeypatch.setattr(abtest, "reach", reach)
    day = datetime.date
    assert "testing thumbnail option 2" in abtest.step(v, "tok", {}, day(2026, 12, 5), act=False)
    assert "the new one won" in abtest.step(v, "tok", {}, day(2026, 12, 12), act=False)
    les = json.load(open(abtest.THUMB_LESSONS))[-1]
    assert "number hero" in les and "$40 BOT" in les and "two characters" in les  # says WHAT won, not a number
    assert v["thumb"]["layout"] == "number_hero"  # its clicks now teach the planner about the winning recipe
    seen = []
    monkeypatch.setattr(ai, "generate", lambda p, **k: (seen.append(p), {"concepts": []})[1])
    thumb_plan.concepts_ai(film_sb(), [])
    assert "$40 BOT" in seen[0]

    # title test: an honest second title, judged a week later -> the next film's title writer
    monkeypatch.setattr(ai, "generate", lambda p, **k: {"title": "The $40 bot that filled a bakery"})
    assert "testing title" in abtest.step(v, "tok", {}, day(2026, 12, 16), act=False)
    nums.update(A=(900, 4.0, 40), B=(950, 3.1, 44))
    assert "the original won" in abtest.step(v, "tok", {}, day(2026, 12, 23), act=False)
    tl = json.load(open(abtest.TITLE_LESSONS))[-1]
    assert "The $40 bot that filled a bakery" in tl and "the original won" in tl
    assert "The $40 bot that filled a bakery" in screenwriter.learned_now(variety.load_ledger())["spine"]


def test_a_clickbait_win_loses(world, monkeypatch):
    """More clicks but people left sooner: the original stays (no clickbait can win)."""
    from studio import abtest
    write(os.path.join(str(world), "episodes", "ada", "storyboard.json"), film_sb())
    v = {"slug": "ada", "youtube_id": "Y1", "title": "Ada", "published": "2026-11-01",
         "test": {"stage": "title", "phase": "B", "since": "2026-12-01", "a_window": ["2026-11-20", "2026-11-30"],
                  "b": {"title": "SHE GOT RICH"}, "a_title": "Ada"}}
    monkeypatch.setattr(abtest, "reach", lambda tok, vid, s, e: (1000, 6.0, 20) if s.day == 1 else (1000, 3.0, 40))
    assert "the original won" in abtest.step(v, "tok", {}, datetime.date(2026, 12, 9), act=False)
    assert v["title"] == "Ada"


# ------------------------------------------------------------------ loop 5: everything reaches the Short writer
def test_the_short_writer_gets_trends_playbook_and_its_own_lessons(world, monkeypatch):
    from studio import short_plan, strategist, trends, ai
    write(trends.OUT, {"short_hooks": ["the tool's price in the first second"], "avoid": ["income claims"]})
    strategist.save_playbook({"rules": [{"id": "R009", "area": "short", "rule": "End on the open question.",
                                         "status": "trial"}]})
    write(os.path.join(str(world), "data", "short_lessons.json"), ["Hooks with a name keep 20% more viewers."])
    seen = []
    monkeypatch.setattr(ai, "generate", lambda p, **k: (seen.append(p), {})[1])
    short_plan.write_story(film_sb(), tries=1)
    for x in ("the tool's price in the first second", "End on the open question", "Hooks with a name keep",
              "Avoid: income claims"):
        assert x in seen[0], x


def test_watcher_says_why_it_failed(monkeypatch):
    """busy -> tried again later; unreadable -> not again; it never waits inside a quick watch."""
    import urllib.error
    from studio import watcher, ai
    monkeypatch.setenv("GEMINI_WATCH_KEY", "k")
    monkeypatch.setattr(ai, "models", lambda kind: ["gemini-x-flash", "gemini-y-flash-lite"])
    codes = []

    def opener(code):
        def f(req, timeout=0):
            codes.append(req.full_url)
            raise urllib.error.HTTPError(req.full_url, code, "x", {}, None)
        return f
    import time as _t
    monkeypatch.setattr(_t, "sleep", lambda s: (_ for _ in ()).throw(AssertionError("waited")))
    monkeypatch.setattr(watcher.urllib.request, "urlopen", opener(503))
    assert watcher.watch("v", quick=True) is None and watcher.last_problem == "busy" and len(codes) == 2
    codes.clear()
    monkeypatch.setattr(watcher.urllib.request, "urlopen", opener(404))
    assert watcher.watch("v", quick=True) is None and watcher.last_problem == "unreadable" and len(codes) == 1

    class R:
        def read(self):
            return json.dumps({"candidates": [{"content": {"parts": [{"text": json.dumps(
                {"camera_changes_per_min": 99, "sfx_per_min": 3, "shot_sizes": {"wide": 1, "close": 1}})}]}}]}).encode()
    monkeypatch.setattr(watcher.urllib.request, "urlopen", lambda req, timeout=0: R())
    got = watcher.watch("v", quick=True)
    assert got["camera_changes_per_min"] == 60 and got["shot_sizes"]["wide"] == 0.5 and watcher.last_problem == ""
