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
