"""The documentary route through the real conductor (owner, 25 Dec 2026), the hour between uploads, and no more lost days."""
import datetime as dt
import json

import pytest
from fakeworld import Scenario, step_is

from studio import conductor as C

SLUG = "typingmind"


@pytest.fixture
def docs(world):
    s = world.settings()
    world.file("data/settings.json", {**s, "look": "documentary"})
    world.hour_gap = True
    world.inbox.append("/make Tony Dinh | TypingMind")
    return world


def finished(w, rounds=400, scenario=None):
    w.simulate(rounds, scenario, until=step_is(SLUG, "done", "stopped"))
    return w.video(SLUG)


def test_a_documentary_goes_all_the_way_and_its_short_follows_an_hour_later(docs):
    v = finished(docs)
    assert docs.steps_of(SLUG) == ["research", "doc_write", "doc_prepare", "doc_paint", "doc_cut", "film_review", "upload", "short_wait", "short_upload", "done"]
    assert len(docs.youtube_uploads) == 1 and len(docs.short_uploads) == 1
    assert docs.short_uploads[0][0] - docs.youtube_uploads[0][0] >= dt.timedelta(hours=1)
    assert v["film_tag"].startswith("film-typingmind-") and v["thumbs_tag"].startswith("thumbs-typingmind-")
    assert len([m for m in docs.owner_messages() if "ready to watch" in m]) == 1


STEPS = ["doc_write", "doc_prepare", "doc_paint", "doc_cut", "upload"]


@pytest.mark.parametrize("step", STEPS)
@pytest.mark.parametrize("how", ["fail", "hang"])
def test_every_step_survives_one_failure(docs, step, how):
    assert finished(docs, 600, Scenario(plan={step: [how]}))["step"] == "done"
    assert len(docs.youtube_uploads) == 1 and len(docs.short_uploads) == 1


@pytest.mark.parametrize("step", ["doc_write", "doc_prepare"])
def test_the_free_allowance_running_out_is_a_wait_not_a_failure(docs, step):
    v = finished(docs, 600, Scenario(plan={step: ["quota", "quota"]}))
    assert v["step"] == "done" and not any(m.startswith("❌") for m in docs.owner_messages())


@pytest.mark.parametrize("step", ["doc_write", "doc_cut"])
def test_unreadable_output_runs_the_step_again(docs, step):
    assert finished(docs, 600, Scenario(plan={step: ["crash"]}))["step"] == "done"
    assert len(docs.runs_of(step, SLUG)) == 2


def test_scenes_the_reviewer_rejects_are_painted_again_once(docs):
    docs.reports = [{"gate": [], "notes": [], "redo": ["s1"]}, {"gate": [], "notes": ["0:42 odd hand"], "redo": ["s1"]}]
    finished(docs)
    assert len(docs.runs_of("doc_paint", SLUG)) == 2 and len(docs.runs_of("doc_cut", SLUG)) == 2
    jobs = json.loads(docs.file(f"episodes/{SLUG}/jobs.json"))["jobs"]
    cut = json.loads(docs.file(f"episodes/{SLUG}/cut.json"))
    assert jobs[0]["id"] != "s1" and cut["film"]["shots"][0]["job"] == jobs[0]["id"]  # another version, named everywhere
    assert any("odd hand" in m for m in docs.owner_messages())  # what is left is told honestly


def test_a_film_where_nothing_moves_gets_one_more_try_before_the_owner_sees_it(docs):
    """25 Dec 2026: the picture job's disk was full, no scene moved, and nothing said so."""
    still = {"gate": [], "notes": ["Only 0 of the 8 scenes meant to move really move"], "redo": [], "moving": 0, "meant_to_move": 8}
    docs.reports = [still, dict(still)]
    finished(docs)
    assert len(docs.runs_of("doc_paint", SLUG)) == 2 and len(docs.runs_of("doc_cut", SLUG)) == 2  # once, never forever
    assert any("really move" in m for m in docs.owner_messages())


def test_a_script_corrected_while_the_pictures_are_made_is_recorded_again(docs):
    docs.simulate(400, None, until=step_is(SLUG, "doc_paint"))
    docs.file(f"episodes/{SLUG}/doc.json", {"chapters": [{"lines": [{"id": "A01", "say": "Only what he said."}]}], "short": {}})
    finished(docs)
    steps = docs.steps_of(SLUG)
    assert steps[steps.index("doc_paint"):steps.index("film_review")] == ["doc_paint", "doc_prepare", "doc_paint", "doc_cut"]


def test_a_weak_script_is_rewritten_then_dropped_and_the_next_story_starts(docs):
    docs.script_problems = [["weak"]] * 3
    docs.file("data/settings.json", {**docs.settings(), "films_autopilot": True})
    docs.simulate(200, until=step_is(SLUG, "stopped"))
    assert docs.video(SLUG)["step"] == "stopped" and len(docs.runs_of("doc_write", SLUG)) == 3
    docs.simulate(30)
    assert len([v for v in docs.state()["videos"].values() if v["step"] != "stopped"]) >= 1


def test_make_it_again_keeps_the_route(docs):
    asked = []

    def owner(world, slug, v):
        if not asked:
            asked.append(1)
            return [f"/change @{slug} [film] slower ending"] if False else ["/change [film] slower ending"]
        return [f"/approve @{slug}"]
    v = finished(docs, 600, Scenario(owner=owner))
    assert v["step"] == "done" and len(docs.runs_of("doc_write", SLUG)) == 2 and len(docs.runs_of("doc_cut", SLUG)) == 2


def test_only_a_new_title_needs_no_new_film(docs):
    asked = []

    def owner(world, slug, v):
        if not asked:
            asked.append(1)
            return ["/change [title] shorter"]
        return [f"/approve @{slug}"]
    finished(docs, 600, Scenario(owner=owner))
    assert len(docs.runs_of("doc_write", SLUG)) == 2 and len(docs.runs_of("doc_cut", SLUG)) == 1


def test_a_story_without_enough_evidence_is_followed_by_another_the_same_day(world):
    """20-25 Dec 2026: one rejected story ended the day, five days in a row, and no film was made."""
    world.file("data/settings.json", {**world.settings(), "films_autopilot": True, "look": "documentary"})
    world.gaps = {"app-b": ["no dated money"], "app-c": ["no dated money"]}
    world.simulate(20)
    st = world.state()["videos"]
    assert st["app-b"]["step"] == "stopped" and st["app-c"]["step"] == "stopped"
    alive = [s for s, v in st.items() if v["step"] != "stopped"]
    assert alive, st
    assert st[alive[0]]["history"][0][:10] == st["app-b"]["history"][0][:10]  # the same day


def test_thin_stories_never_eat_the_whole_allowance(world):
    world.file("data/settings.json", {**world.settings(), "films_autopilot": True, "look": "documentary"})
    world.gaps = {f"app-{a}{b}": ["x"] for a in " abcdefghij" for b in "abcdefghij"}
    world.gaps = {k.replace(" ", ""): v for k, v in world.gaps.items()}
    world.simulate(40)
    day = world.now.date().isoformat()
    first = [v for v in world.state()["videos"].values() if v["history"][0][:10] <= day]
    per_day = {}
    for v in first:
        per_day[v["history"][0][:10]] = per_day.get(v["history"][0][:10], 0) + 1
    assert max(per_day.values()) <= C.STORIES_PER_DAY


def test_films_made_in_the_earlier_look_keep_it(world):
    world.inbox.append("/make Tony Dinh | TypingMind")
    world.simulate(200, until=step_is(SLUG, "film_review"))
    world.file("data/settings.json", {**world.settings(), "look": "documentary"})
    st = world.state()
    st["videos"][SLUG].pop("look", None)
    assert not C.documentary(st["videos"][SLUG])


def _watched(faults=()):
    f = [dict(shot=1, line="A01", kind=k, what="w", sure=9, job="s1", ai=True, t=1.0) for k in faults]
    return {"film": dict(which="film", shots=1, looked_at=1, by=["local:q"], faults=f, notes=[]), "short": dict(which="short", shots=1, looked_at=1, by=[], faults=[], notes=[])}


@pytest.fixture
def eyes(docs, monkeypatch):
    docs.file("data/settings.json", {**docs.settings(), "own_eyes": True})
    docs.seen = []
    monkeypatch.setattr(C, "read_release_json", lambda tag, name: docs.seen.pop(0) if docs.seen else _watched())
    return docs


def test_every_film_is_watched_by_our_own_eyes_before_the_owner_sees_it(eyes):
    finished(eyes)
    s = eyes.steps_of(SLUG)
    assert s[s.index("doc_cut"):s.index("film_review") + 1] == ["doc_cut", "doc_watch", "film_review"]


def test_what_our_eyes_find_is_repaired_and_watched_again(eyes):
    eyes.seen = [_watched(["body"]), _watched(["clash"]), _watched()]
    finished(eyes)
    s = eyes.steps_of(SLUG)
    assert s[s.index("doc_paint"):s.index("film_review")] == ["doc_paint", "doc_cut", "doc_watch", "doc_paint", "doc_cut", "doc_watch", "doc_cut", "doc_watch"]
    assert json.loads(eyes.file(f"episodes/{SLUG}/hide.json"))[0]["kind"] == "clash"


def test_a_film_is_not_held_back_when_nobody_can_watch_it(eyes):
    v = finished(eyes, 600, Scenario(plan={"doc_watch": ["fail", "fail"]}))
    assert v["step"] == "done" and any("shot by shot" in m for m in eyes.owner_messages())


# ---- 26 Dec 2026: Shorts of their own; approving uploads, as the owner wants it
@pytest.fixture
def mine(docs):
    docs.file("data/settings.json", {**docs.settings(), "look": "story"})
    return docs


def test_nothing_goes_up_without_an_ok_and_approving_uploads(mine):
    mine.simulate(400, Scenario(owner=lambda *a: []), until=step_is(SLUG, "film_review"))
    mine.simulate(60)
    assert mine.video(SLUG)["step"] == "film_review" and not mine.runs_of("upload")
    mine.inbox.append(f"/approve {SLUG}")
    mine.simulate(200, until=step_is(SLUG, "done"))
    assert mine.video(SLUG)["step"] == "done" and len(mine.youtube_uploads) == 1 and len(mine.short_uploads) == 1


def claims(n):
    return [dict(id=f"C{i}", strong=True, claim=f"It made ${i + 1},000 in May 2026", phase="growth", source="primary", date="2026-05") for i in range(n)]


def test_a_story_too_thin_for_a_film_becomes_a_short(world):
    world.file("data/settings.json", {**world.settings(), "films_autopilot": True, "own_shorts": True, "look": "story"})
    world.gaps, world.claims = {"app-b": ["no dated money", "x"]}, {"app-b": claims(25)}
    world.simulate(300, None, until=step_is("app-b", "done", "stopped"))
    v = world.video("app-b")
    assert v["step"] == "done" and v["kind"] == "doc_short", v
    s = world.steps_of("app-b")
    assert s[s.index("doc_write"):] == ["doc_write", "doc_prepare", "doc_cut", "film_review", "done"]  # (no graphics card needed)
    assert len(world.state()["videos"]) > 1  # the search for a film went on
    q = json.loads(world.file("data/shorts_queue.json"))["items"]
    assert [i["id"] for i in q] == ["app-b"] and q[0]["asset"].endswith("_trailer_short.mp4")  # approved: it goes up on the next Shorts day
    assert any("Short of its own is ready" in m for m in world.owner_messages())


def test_research_that_is_there_already_is_used_for_shorts_and_never_too_many(world):
    world.file("data/settings.json", {**world.settings(), "own_shorts": True, "shorts_per_week": 2, "look": "story"})
    st = {"videos": {f"old{i}": dict(name=f"P{i}", product=f"X{i}", kind="long", step="stopped", note="sources too weak: y", history=["2026-12-20T00:00:00Z research"], waiting=None, wanted=7.0) for i in range(4)}
          | {"nobody": dict(name="N", product="N", kind="long", step="stopped", note="sources too weak: y", history=["2026-12-20T00:00:00Z research"], waiting=None)}
          | {"refused": dict(name="R", product="R", kind="long", step="stopped", note="sources too weak: y", history=["2026-12-20T00:00:00Z film_review", "2026-12-20T00:00:00Z stopped"], waiting=None)},
          "offset": 0, "paused": False, "current": None, "topics": [], "queue": []}
    for i in range(4):
        world.file(f"episodes/old{i}/research.json", dict(version=2, gaps=["y"], claims=claims(25 if i else 3)))
    world.file("episodes/nobody/research.json", dict(version=2, gaps=["y"], claims=claims(40)))
    world.file("episodes/refused/research.json", dict(version=2, gaps=["y"], claims=claims(40)))
    world.file("data/state.json", st)
    world.simulate(100, Scenario(owner=lambda *a: []))
    v = world.state()["videos"]
    assert v["nobody"]["kind"] == "long"  # (30 Dec 2026: nobody looks for it, or it was never measured)
    assert v["refused"]["kind"] == "long"  # what he said no to never comes back in another shape
    assert v["old0"]["step"] == "stopped" and sum(x["kind"] == "doc_short" for x in v.values()) == 2  # old0 is too thin; two a week
    assert sum(x["step"] == "film_review" and x["kind"] == "doc_short" for x in v.values()) == 2


def test_a_short_that_is_spoken_too_slowly_is_written_shorter(mine):
    mine.short_s = [66.0, 48.0]
    mine.simulate(400, None, until=step_is(SLUG, "film_review"))
    s = mine.steps_of(SLUG)
    assert s[:6] == ["research", "doc_write", "doc_prepare", "doc_write", "doc_prepare", "doc_paint"], s


def test_our_own_ai_drafts_only_after_two_fresh_days_and_the_better_ones_finish(docs):
    """27 Dec 2026: Google's writer is clearly better than our own model on Kaggle, so it gets two fresh days first; and it finishes and checks what ours drafted."""
    v = finished(docs, 2400, Scenario(plan={"doc_write": ["quota"]}))
    assert v["step"] == "done" and "doc_draft" not in docs.steps_of(SLUG)


def test_a_script_that_never_gets_its_google_day_is_drafted_on_the_graphics_card(docs):
    v = finished(docs, 4000, Scenario(plan={"doc_write": ["quota"] * 11, "doc_draft": ["fail", "partial"]}))
    s = docs.steps_of(SLUG)
    assert v["step"] == "done" and "doc_draft" in s and s[s.index("doc_prepare") - 1] == "doc_write", s
    assert not any(m.startswith("❌") for m in docs.owner_messages())


def test_a_short_never_keeps_a_film_waiting(world):
    """26 Dec 2026: a Short waiting for the free AI held up the best story the studio had ever found."""
    world.file("data/settings.json", {**world.settings(), "films_autopilot": True, "own_shorts": True, "look": "story"})
    world.gaps, world.claims = {"app-b": ["no dated money", "x"]}, {"app-b": claims(25)}
    world.simulate(300, Scenario(plan={"doc_write": ["quota"], "doc_draft": ["fail"]}), until=lambda w: any(v.get("kind", "long") == "long" and v["step"] not in ("stopped", "research") for v in w.state()["videos"].values()))
    v = world.state()["videos"]
    assert v["app-b"]["kind"] == "doc_short" and any(x.get("kind", "long") == "long" and x["step"].startswith("doc_") for x in v.values()), {k: x["step"] for k, x in v.items()}
