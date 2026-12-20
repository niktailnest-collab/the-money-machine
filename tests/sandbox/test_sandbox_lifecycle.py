"""Whole video lifecycles through the real conductor, with single and permanent failures injected."""
import datetime as dt

import pytest
from fakeworld import LIFECYCLE, Scenario, step_is

from studio import conductor as C

SLUG = "typingmind"
START_CMD = "/make Tony Dinh | TypingMind"
DAY = dt.timedelta(days=1)


def start(world):
    world.inbox.append(START_CMD)


def test_happy_path_long_film_goes_research_to_done(world):
    start(world)
    n = world.simulate(200, until=step_is(SLUG, "done", "stopped"))
    assert world.video(SLUG)["step"] == "done", world.steps_of(SLUG)
    assert world.steps_of(SLUG) == LIFECYCLE
    assert len(world.runs_of("upload")) == 1 and len(world.youtube_uploads) == 1
    assert [m for m in world.owner_messages() if m.startswith("🎬")] and \
        len([m for m in world.owner_messages() if "ready to watch" in m]) == 1
    assert any(m.startswith("📺") for m in world.owner_messages())
    assert n < 60  # about a day of simulated time
    # nothing more happens for the finished film (the autopilot may start the NEXT film: owner, 20 Dec 2026)
    before = len(world.runs)
    world.simulate(48)
    assert world.video(SLUG)["step"] == "done"
    assert not any(SLUG in str(getattr(r, "inputs", "")) or r.step in ("film_upload.yml", "film_cut.yml")
                   and SLUG in str(r.__dict__) for r in list(world.runs.values())[before:])


# every step of the pipeline, failing once (Kaggle ERROR = a failed kaggle_run.yml run)
SINGLE = [(s, "fail") for s in ("research", "draft", "judge", "paint", "pick", "cut", "thumb_plan", "thumb_paint",
                                "thumb_make", "upload")] + \
         [("draft", "partial"), ("research", "quota"), ("judge", "quota"), ("draft", "quota"),
          ("judge", "crash"), ("thumb_make", "crash"), ("research", "crash"), ("draft", "crash"),
          ("upload", "fail_after_upload")]


@pytest.mark.parametrize("step,outcome", SINGLE, ids=[f"{s}-{o}" for s, o in SINGLE])
def test_single_failure_is_retried_and_film_finishes(world, step, outcome):
    start(world)
    world.simulate(400, Scenario(plan={step: [outcome]}), until=step_is(SLUG, "done", "stopped"))
    v = world.video(SLUG)
    assert v["step"] == "done", world.steps_of(SLUG)
    assert len(world.runs_of(step, SLUG)) >= 2  # it really ran again
    assert len(world.youtube_uploads) == 1


@pytest.mark.parametrize("step", ["research", "draft", "paint", "pick", "thumb_make"])
def test_always_failing_step_is_dropped_after_about_3_days(world, step):
    start(world)
    world.simulate(24 * 2 * 10, Scenario(plan={step: "fail"}), until=step_is(SLUG, "stopped"))
    v = world.video(SLUG)
    assert v["step"] == "stopped"
    first = world.runs_of(step, SLUG)[0].created
    took = world.now - first
    assert 3 * DAY <= took <= 5 * DAY, took  # count_failure: 4 tries a day, given up after 3 daily retries
    assert len(world.runs_of(step, SLUG)) <= 16
    assert any(m.startswith("❌") for m in world.owner_messages())
    # and it never loops: nothing is started for it any more
    n = len(world.runs)
    world.simulate(100)
    assert not [r for r in list(world.runs.values())[n:] if r.slug == SLUG]


def test_always_failing_upload_is_never_dropped_and_retries_daily(world):
    start(world)
    world.simulate(24 * 2 * 12, Scenario(plan={"upload": "fail"}))
    v = world.video(SLUG)
    assert v["step"] in ("waiting_retry", "upload"), v["step"]
    ups = [r.created for r in world.runs_of("upload", SLUG)]
    assert len(ups) >= 12
    # after the first days it keeps trying at least once a day (24 h wait + the run + a round)
    gaps = [b - a for a, b in zip(ups, ups[1:])]
    assert max(gaps) <= dt.timedelta(hours=26), max(gaps)
    assert ups[-1] > world.now - 2 * DAY
    assert not world.youtube_uploads


@pytest.mark.parametrize("step", ["paint", "research", "upload"])
def test_hanging_step_is_cancelled_after_its_timeout_and_retried(world, step):
    start(world)
    world.simulate(400, Scenario(plan={step: ["hang"]}), until=step_is(SLUG, "done", "stopped"))
    assert world.video(SLUG)["step"] == "done"
    hung = world.runs_of(step, SLUG)[0]
    assert hung.conclusion == "cancelled"
    at = next(t for t, r in world.cancelled if r is hung)
    limit = dt.timedelta(hours=C.STEP_TIMEOUT_H[step] + 1)
    assert limit < at - hung.created <= limit + world.step, at - hung.created
    assert len(world.youtube_uploads) == 1


def test_output_that_crashes_the_handler_every_round_is_retried(world):
    """pick_report.md missing: advance() raises every round until the step is run again."""
    start(world)
    world.simulate(400, Scenario(plan={"pick": ["crash"]}), until=step_is(SLUG, "done", "stopped"))
    assert world.video(SLUG)["step"] == "done"
    assert len(world.runs_of("pick", SLUG)) == 2


def test_output_that_always_crashes_ends_stopped_not_stuck(world):
    start(world)
    world.simulate(24 * 2 * 10, Scenario(plan={"pick": "crash"}), until=step_is(SLUG, "stopped"))
    assert world.video(SLUG)["step"] == "stopped"
    assert world.now - world.runs_of("pick", SLUG)[0].created <= 6 * DAY  # (3 crash rounds per try add a bit)


def test_quota_waits_are_capped(world):
    """A 429 every time: waits for the allowance at most 6 times in a row, then counts failures and gives up."""
    start(world)
    world.simulate(24 * 2 * 14, Scenario(plan={"judge": "quota"}), until=step_is(SLUG, "stopped"))
    v = world.video(SLUG)
    assert v["step"] == "stopped"
    first = world.runs_of("judge", SLUG)[0].created
    assert world.now - first <= 7 * DAY, world.now - first
    assert v["quota_waits"] > 6
    # each quota wait lasts at most 6 hours (or until 00:20 UTC)
    runs = [r.created for r in world.runs_of("judge", SLUG)]
    assert max(b - a for a, b in zip(runs[:7], runs[1:7])) <= dt.timedelta(hours=7, minutes=30)


def test_quota_wait_resumes_after_reset(world):
    start(world)
    world.simulate(400, Scenario(plan={"research": ["quota", "quota"]}), until=step_is(SLUG, "done", "stopped"))
    v = world.video(SLUG)
    assert v["step"] == "done" and "quota_waits" not in v
    assert not any(m.startswith("⏳") for m in world.owner_messages(answering=False))  # chatter stays in the log


def test_partial_kaggle_draft_continues_then_counts_as_failure(world):
    start(world)
    world.simulate(400, Scenario(plan={"draft": ["partial"] * 3}), until=step_is(SLUG, "done", "stopped"))
    assert world.video(SLUG)["step"] == "done"
    assert len(world.runs_of("draft", SLUG)) == 4  # continued twice, then a counted failure and its retry


def test_retry_whose_restart_raises_recovers(world):
    """The pick fails; its restarts can't find their run (dispatch raises) twice; the studio still finishes."""
    start(world)
    sc = Scenario(plan={"pick": ["fail"]}, hide={"film_pick.yml": [2, 3]})
    world.simulate(400, sc, until=step_is(SLUG, "done", "stopped"))
    assert world.video(SLUG)["step"] == "done"
    assert world.dispatches["film_pick.yml"] >= 4


def test_retry_whose_restart_never_appears_is_dropped_within_a_week(world):
    """dispatch() can't see the restarted run: it is followed as 'pending' (never started twice) and, when it never
    shows up, counts as a failed try after the step's time limit - so the video is still dropped in the end."""
    start(world)
    sc = Scenario(plan={"pick": ["fail"]}, hide={"film_pick.yml": range(2, 10_000)})
    world.simulate(24 * 7 * 4, sc, until=step_is(SLUG, "stopped"))
    assert world.video(SLUG)["step"] == "stopped"


def test_upload_restart_that_cannot_find_its_run_never_uploads_twice(make_world):
    world = make_world(step=dt.timedelta(minutes=10))  # the conductor runs every 10 minutes
    start(world)
    sc = Scenario(plan={"upload": ["fail"]}, hide={"film_upload.yml": [2]})
    world.simulate(800, sc, until=step_is(SLUG, "done", "stopped"))
    assert world.video(SLUG)["step"] == "done"
    assert len(world.youtube_uploads) == 1, world.youtube_uploads


def test_push_rejected_a_few_times_still_finishes(world):
    """Another workflow pushed first: the push is retried (fake git); the round still completes."""
    start(world)
    world.push_rejects = 4
    world.pull_conflicts = 2
    world.simulate(200, until=step_is(SLUG, "done", "stopped"))
    assert world.video(SLUG)["step"] == "done"
    assert world.push_rejects == 0 and world.pull_conflicts == 0


def test_cartoon_film_builds_thumbnails_from_its_own_sets(world, monkeypatch):
    """Drawn films (18 Dec 2026) skip the Kaggle thumbnail painting: thumbnails come from the film's sets."""
    import fakeworld
    monkeypatch.setitem(fakeworld.STORYBOARD, "style", "cartoon")
    start(world)
    world.simulate(200, until=step_is(SLUG, "done", "stopped"))
    assert world.steps_of(SLUG) == [s for s in LIFECYCLE if s != "thumb_paint"]
    thumb = world.file("episodes/THUMB").splitlines()
    assert thumb[0] == SLUG and thumb[2] == "cartoon" and thumb[1].startswith("kaggle-film-")


def test_final_check_repaints_a_bad_set_once_then_tells_the_owner(world):
    """The final inspector (18 Dec 2026) finds a person painted into a set: repaint it, redo the film, check
    again; if it still finds something, the owner gets the film with a plain note instead of a loop."""
    world.inspection = {"problems": [{"where": "film", "kind": "people", "set": "a01", "severity": 3,
                                      "what": "a man is painted into the office"}],
                        "actions": {"repaint": ["a01"], "recut": False, "rethumb": False}, "missed": []}
    start(world)
    world.simulate(300, until=step_is(SLUG, "done", "stopped"))
    steps = world.steps_of(SLUG)
    assert steps.count("inspect") == 2 and steps.count("paint") == 2 and steps[-1] == "done", (" ".join(steps), [m[:80] for m in world.owner_messages() if "check" in m or "🔧" in m])
    assert any("couldn't fix" in m and "painted into the office" in m for m in world.owner_messages())


def test_final_check_that_cannot_run_never_holds_the_film_back(make_world):
    from fakeworld import Scenario
    world = make_world(scenario=Scenario(plan={"inspect": "fail"}))
    start(world)
    world.simulate(300, until=step_is(SLUG, "done", "stopped"))
    assert world.video(SLUG)["step"] == "done", world.steps_of(SLUG)
    assert any("couldn't run" in m for m in world.owner_messages())


def test_make_it_again_asks_which_part_then_redoes_only_that(make_world):
    """Owner, 18 Dec 2026: Make it again asks what he doesn't like; a thumbnail note redoes only the thumbnails."""
    from fakeworld import Scenario
    said = []

    def owner(world, slug, v):
        said.append(1)
        return [f"/change @{slug} the words are too small"] if len(said) == 1 else [f"/approve @{slug}"]
    world = make_world(scenario=Scenario(owner=owner))
    start(world)
    world.simulate(300, until=lambda w: "again" in w.state())
    assert any("What don't you like" in m for m in world.owner_messages())
    world.inbox.append("/menu_again_thumb")
    world.simulate(300, until=lambda w: w.steps_of(SLUG).count("film_review") >= 2)
    steps = world.steps_of(SLUG)
    after = steps[steps.index("film_review") + 1:]
    assert after[:4] == ["remake", "thumb_plan", "thumb_paint", "thumb_make"], steps
    assert "paint" not in after and "cut" not in after  # only the thumbnails were redone
