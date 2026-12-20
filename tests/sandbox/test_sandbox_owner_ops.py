"""Owner commands, ops requests, messages to the owner and the films autopilot."""
import collections
import datetime as dt
import json
import os

from fakeworld import STORYBOARD, Scenario, step_is

from studio import conductor as C


def nobody(world, slug, v):
    return []  # the owner doesn't answer by himself; the test sends commands


def waiting_film(world, slug, title):
    world.file(f"episodes/{slug}/storyboard.json", {**STORYBOARD, "title": title})
    return {"slug": slug, "name": title, "product": title, "title": title, "kind": "long", "step": "film_review",
            "waiting": "your OK on the film", "film_tag": f"film-{slug}-r1", "thumbs_tag": f"thumbs-{slug}-1"}


# ------------------------------------------------------------------ ops/ADD_VIDEOS.json
def test_add_videos_applied_exactly_once_even_with_a_bad_entry(world):
    world.scenario = Scenario(owner=nobody)
    alpha = {**waiting_film(world, "alpha", "Alpha"), "say": "🎬 Alpha is back for your OK"}
    world.file("ops/ADD_VIDEOS.json", [alpha, {"name": "no slug here"}, waiting_film(world, "beta", "Beta")])
    world.simulate(1)
    st = world.state()
    assert set(st["videos"]) == {"alpha", "beta"}
    first = json.dumps(st["videos"])
    world.simulate(6)
    assert json.dumps(world.state()["videos"]) == first  # nothing re-applied
    msgs = world.owner_messages()
    assert sum("An ops request failed" in m for m in msgs) == 1
    assert sum(m.startswith("🎬 Alpha is back") for m in msgs) == 1
    assert not os.path.exists(os.path.join(world.root, "ops", "ADD_VIDEOS.json"))


def test_unreadable_add_videos_is_dropped_with_one_warning(world):
    world.file("ops/ADD_VIDEOS.json", "[{not json")
    world.simulate(4)
    assert sum("couldn't be read" in m for m in world.owner_messages()) == 1
    assert world.state()["videos"] == {}


def test_add_videos_retry_now_revives_a_waiting_retry(world):
    world.inbox.append("/make Tony Dinh | TypingMind")
    world.simulate(400, Scenario(plan={"pick": ["fail", "fail", "fail", "fail"]}),
                   until=lambda w: (w.video("typingmind") or {}).get("stuck_days") == 1)
    v = world.video("typingmind")
    assert v["step"] == "waiting_retry"  # waiting a day
    world.file("ops/ADD_VIDEOS.json", [{"retry_now": "typingmind"}])
    n = len(world.runs_of("pick"))
    world.simulate(2)
    assert len(world.runs_of("pick")) == n + 1  # ran at once, not tomorrow


# ------------------------------------------------------------------ owner commands
def test_approve_with_at_slug_targets_the_right_video_when_two_wait(world):
    world.scenario = Scenario(owner=nobody)
    world.file("ops/ADD_VIDEOS.json", [waiting_film(world, "alpha", "Alpha"), waiting_film(world, "beta", "Beta")])
    world.simulate(1)
    world.inbox.append("/approve @beta")
    world.simulate(1)
    assert world.video("beta")["step"] == "upload"
    assert world.video("alpha")["step"] == "film_review"
    assert [r.slug for r in world.runs_of("upload")] == ["beta"]
    world.inbox.append("/change @alpha [film] make the ending shorter")
    world.simulate(1)
    assert world.video("alpha")["step"] == "paint"
    assert world.video("alpha")["kaggle_args"] == ["film", "A01", "none"]
    world.inbox.append("/stop @alpha")
    world.simulate(1)
    assert world.video("alpha")["step"] == "stopped"
    assert world.video("beta")["step"] in ("upload", "done")


def test_approve_by_name_prefers_exact_slug(world):
    world.scenario = Scenario(owner=nobody)
    world.file("ops/ADD_VIDEOS.json", [waiting_film(world, "typingmind-remake", "Remake"),
                                       waiting_film(world, "typingmind", "Original")])
    world.simulate(1)
    world.inbox.append("/approve typingmind")
    world.simulate(1)
    assert world.video("typingmind")["step"] == "upload"
    assert world.video("typingmind-remake")["step"] == "film_review"


def test_website_button_command_is_decoded():
    import base64
    b = base64.urlsafe_b64encode(b"/approve @alpha").decode().rstrip("=")
    assert C.from_site(f"/start {b}") == "/approve @alpha"
    assert C.from_site("/start not*base64") == "/start not*base64"


# ------------------------------------------------------------------ what reaches the owner
def test_daily_report_at_most_once_a_day(world):
    world.inbox.append("/make Tony Dinh | TypingMind")
    world.simulate(24 * 2 * 5, Scenario(plan={"upload": "fail"}))  # keeps something going all week
    per_day = collections.Counter((t + dt.timedelta(hours=5, minutes=30)).date()
                                  for t, m, _ in world.sent if m.startswith("🗓️"))
    assert per_day and max(per_day.values()) == 1
    assert len(per_day) >= 5  # and it does come every day


def test_owner_only_hears_important_messages(world):
    world.inbox.append("/make Tony Dinh | TypingMind")
    sc = Scenario(plan={"judge": ["fail", "fail"], "research": ["quota"], "pick": ["crash"]})
    world.simulate(400, sc, until=step_is("typingmind", "done"))
    unasked = world.owner_messages(answering=False)
    assert unasked and all(m.lstrip().startswith(C.IMPORTANT) for m in unasked), unasked
    assert not any(m.startswith("⏳") for m in unasked)
    # each milestone exactly once
    assert sum("is ready to watch" in m for m in unasked) == 1
    assert sum(m.startswith("📺") for m in unasked) == 1


def test_say_filter(world):
    C.say("progress chatter")
    C.say("🛑 stopped")
    C.ANSWERING["on"] = True
    try:
        C.say("reply to the owner")
    finally:
        C.ANSWERING["on"] = False
    assert world.owner_messages() == ["🛑 stopped", "reply to the owner"]
    world.file("data/settings.json", {**world.settings(), "owner_reviews": "all"})
    C.say("progress chatter")
    assert world.owner_messages()[-1] == "progress chatter"


# ------------------------------------------------------------------ films autopilot
def test_films_autopilot_keeps_films_coming(make_world):
    world = make_world(step=dt.timedelta(hours=1))
    world.simulate(24 * 20)
    assert world.state()["videos"] == {}  # never starts on its own before the first approved film
    world.inbox.append("/make Tony Dinh | TypingMind")
    world.simulate(24 * 80)
    assert world.settings()["films_autopilot"] is True
    films = sorted((dt.datetime.fromisoformat(v["history"][0].split()[0].rstrip("Z")), s)
                   for s, v in world.state()["videos"].items() if v.get("kind") == "long")
    starts = [t for t, _ in films]
    assert len(starts) >= 5, films
    # (owner, 20 Dec 2026: no monthly cap - at least FILMS_PER_MONTH a month, one film made after another)
    per_month = collections.Counter(t.strftime("%Y-%m") for t in starts)
    full = [m for m in sorted(per_month)[1:-1]]  # whole months only
    assert all(per_month[m] >= C.FILMS_PER_MONTH for m in full), per_month
    st = world.state()["videos"]
    assert all(st[s]["step"] == "done" for _, s in films[:-1])
    assert len(world.youtube_uploads) == len(world.runs_of("upload")) >= len(films) - 1
