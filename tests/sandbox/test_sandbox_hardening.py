"""Leftovers and odd cases found by trying to break the studio (20 Dec 2026), through the real conductor."""
import datetime as dt
import json

from fakeworld import Scenario, step_is

from studio import conductor as C

SLUG = "typingmind"


def test_owner_build_command_really_starts_the_builder(world):
    """/build wrote ops/BUILD and only pushed it: a push made with the workflow token starts no workflow, so the
    owner's idea was never built although he was told it was being built."""
    world.inbox.append("/build a ticking countdown timer for deadlines")
    world.round()
    assert world.dispatches.get("builder.yml") == 1
    assert world.file("ops/BUILD").splitlines()[0] == "a ticking countdown timer for deadlines"
    assert any(m.startswith("🛠") for m in world.owner_messages())


def test_no_extra_shorts_message_after_upload(world):
    """Every upload used to tell the owner "📱 <slug>'s extra Shorts are in the Shorts calendar (N in the queue)"
    although extra Shorts cut from a film are off."""
    world.inbox.append("/make Tony Dinh | TypingMind")
    world.simulate(200, until=step_is(SLUG, "done", "stopped"))
    assert world.video(SLUG)["step"] == "done"
    assert not [m for m in world.owner_messages() if "extra Short" in m]


def test_an_upload_waiting_to_retry_does_not_stop_the_next_films(make_world):
    """An approved film whose upload keeps failing (e.g. Zapier's monthly allowance) is retried for ever - and
    used to count as 'being made', so no new film started for as long as that lasted."""
    world = make_world(step=dt.timedelta(hours=1))
    s = json.loads(world.file("data/settings.json"))
    s["films_autopilot"] = True
    world.file("data/settings.json", s)
    world.file("data/state.json", {"videos": {SLUG: {
        "name": "Tony Dinh", "product": "TypingMind", "kind": "long", "title": "The Weekend App",
        "step": "waiting_retry", "retry_step": "upload", "retry_at": "2099-01-01T00:00:00Z", "film_tag": "film-x-1",
        "history": ["2027-01-01T00:00:00Z research", "2027-01-02T00:00:00Z film_review"], "since": "2027-01-03"}},
        "offset": 0, "paused": False, "current": SLUG, "topics": []})
    world.round()
    assert world.runs_of("topics"), "the next story search should start"


def test_unknown_again_button_and_pick_zero_are_harmless(world):
    """/pick 0 took the LAST idea of the list (index -1) and started a film about it."""
    world.file("data/state.json", {"videos": {}, "offset": 0, "paused": False, "current": None,
                                   "topics": [{"name": "Ann Lee", "product": "Lumo", "hook": "x"}]})
    world.inbox.append("/menu_again_bogus")
    world.inbox.append("/pick 0")
    world.round()
    msgs = world.owner_messages()
    assert not [m for m in msgs if "Something went wrong" in m]
    assert any("/pick with a number" in m for m in msgs)
    assert world.state()["videos"] == {}


def test_approve_survives_a_thumbnail_pick_that_does_not_exist(world):
    """/thumb 3 when only one thumbnail could be made, then Approve: the approval crashed (IndexError) and the
    film never went up."""
    world.inbox.append("/make Tony Dinh | TypingMind")
    picked = {"done": False}

    def owner(w, slug, v):
        if not picked["done"]:
            picked["done"] = True
            return [f"/thumb 3 @{slug}", f"/approve @{slug}"]
        return []
    world.simulate(200, Scenario(owner=owner), until=step_is(SLUG, "done", "stopped"))
    assert world.video(SLUG)["step"] == "done", world.steps_of(SLUG)
    assert not [m for m in world.owner_messages() if "Something went wrong" in m]
    assert len(world.youtube_uploads) == 1


def test_a_remake_that_keeps_failing_gives_the_film_back_instead_of_dropping_it(world):
    world.inbox.append("/make Tony Dinh | TypingMind")
    asked = {"n": 0}

    def owner(w, slug, v):
        asked["n"] += 1
        return [f"/change @{slug} [short] make it clearer"] if asked["n"] == 1 else []
    world.simulate(24 * 2 * 8, Scenario(owner=owner, plan={"remake": "fail"}),
                   until=lambda w: asked["n"] >= 2)
    v = world.video(SLUG)
    assert v["step"] == "film_review" and v.get("waiting"), world.steps_of(SLUG)
    assert "stopped" not in world.steps_of(SLUG)
    assert any("back as it was" in m for m in world.owner_messages())
    assert len([m for m in world.owner_messages() if m.startswith("✏️ Redoing")]) == 1  # (retries are quiet)


def test_stop_never_cuts_off_an_approved_upload(world):
    """A plain /stop while the approved film was uploading cancelled the upload run halfway and dropped the film."""
    world.inbox.append("/make Tony Dinh | TypingMind")
    world.simulate(200, until=step_is(SLUG, "upload"))
    world.inbox.append("/stop")
    world.simulate(20, until=step_is(SLUG, "done", "stopped"))
    assert world.video(SLUG)["step"] == "done" and len(world.youtube_uploads) == 1
    assert not world.cancelled


def test_a_shorts_new_line_that_wasnt_recorded_is_recorded_again(world):
    """"Make it again: Short" voices only the Short's new lines; one that failed to record was never asked for
    again (only full jobs were checked), so the cut used the OLD recording of that line id."""
    from fakeworld import Run, iso
    world.file(f"episodes/{SLUG}/storyboard.json", json.dumps({"film": "weekend_app", "lines": [], "shots": {}}))
    world.file(f"episodes/{SLUG}/pick_report.md",
               "Redo: none\nRevoice: none\nMissing shots: none\nMissing voices: A01, A02, S02\nMusic: present\n")
    world.runs[1] = Run(id=1, workflow="film_pick.yml", step="pick", slug=SLUG, created=world.now,
                        end=world.now, outcome="success", visible=True, status="completed", conclusion="success")
    world.file("data/state.json", {"videos": {SLUG: {
        "name": "Tony Dinh", "product": "TypingMind", "kind": "long", "title": "The Weekend App", "step": "pick",
        "run": 1, "since": iso(world.now), "kaggle_args": ["film", "S01,S02,S03", "none"], "kaggle_tag": "k",
        "kaggle_tags": ["k0", "k"], "film_tag": "film-typingmind-1", "history": []}},
        "offset": 0, "paused": False, "current": SLUG, "topics": []})
    world.round()
    assert world.file("kaggle/RUN").splitlines()[:3] == ["film", SLUG, "S02"]
    assert world.video(SLUG)["step"] == "paint"


def test_a_remake_that_hits_the_free_ai_limit_waits_for_it_instead_of_failing(world):
    world.inbox.append("/make Tony Dinh | TypingMind")
    asked = {"n": 0}

    def owner(w, slug, v):
        asked["n"] += 1
        return [f"/change @{slug} [title] punchier"] if asked["n"] == 1 else [f"/approve @{slug}"]
    world.simulate(800, Scenario(owner=owner, plan={"remake": ["quota"] * 5}),
                   until=step_is(SLUG, "done", "stopped"))
    v = world.video(SLUG)
    assert v["step"] == "done", world.steps_of(SLUG)
    assert "waiting_retry" in world.steps_of(SLUG) and world.video(SLUG).get("fails", 0) == 0
    assert not any("failed again" in m or "failed 4 times" in m for m in world.owner_messages())


def test_a_film_redo_that_keeps_failing_gives_the_film_back(world):
    """/change on a finished film whose repaint then failed for 3 days dropped the whole finished film."""
    world.inbox.append("/make Tony Dinh | TypingMind")
    asked = {"n": 0}

    def owner(w, slug, v):
        asked["n"] += 1
        return [f"/change @{slug} [film] make Tony look more tired"] if asked["n"] == 1 else []
    world.simulate(24 * 2 * 9, Scenario(owner=owner, plan={"paint": ["success"] + ["fail"] * 40}),
                   until=lambda w: asked["n"] >= 2)
    v = world.video(SLUG)
    assert v["step"] == "film_review" and v.get("thumbs_tag"), world.steps_of(SLUG)
    assert "stopped" not in world.steps_of(SLUG) and "paint" in world.steps_of(SLUG)[-4:]
    assert any("back as it was" in m for m in world.owner_messages())
