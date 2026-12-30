"""30 Dec 2026: four films were shown 2 to 38 times each. The subjects were people nobody searches for."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from studio import demand as M, research, search, ai  # noqa: E402


def _v(title, views, channel="X", subs=1000, minutes=9.0):
    return dict(title=title, channel=channel, views=views, subscribers=subs, minutes=minutes, published="2026-12-01", url="u" + title + channel)


def test_only_videos_by_strangers_about_the_subject_count(monkeypatch):
    vids = [_v("The Rise of Anthropic Explained", 1_500_000), _v("Anthropic's IPO: a bubble?", 11_000), _v("Why Dario Amodei left OpenAI", 90_000), _v("How I built my app with Claude", 900_000),
            _v("Anthropic keynote", 5_000_000, channel="Anthropic"), _v("Cats", 9_000_000), _v("Anthropic in 20 seconds", 800_000, minutes=.4)]
    got = M.strangers(vids, "Dario Amodei", "Anthropic")
    assert [v["views"] for v in got] == [1_500_000, 90_000, 11_000]
    monkeypatch.setattr(M, "_videos", lambda q, days, **k: vids)
    d = M.measure("Dario Amodei", "Anthropic")
    assert d["third"] == 11_000 and d["small"] == 1_500_000 and d["wanted"] >= M.LEAST
    assert M.measure("Claire Vo", "ChatPRD")["wanted"] == 0
    monkeypatch.setattr(M, "_videos", lambda q, days, **k: None)
    assert M.measure("Dario Amodei", "Anthropic") is None  # no keys: no judgement


def test_a_short_product_name_is_only_found_as_a_word():
    assert M.about("Why n8n won", "Jan Oberhauser", "n8n") and not M.about("Bandwagon", "A B", "Wag")
    assert not M.about("The long road home", "Tony Long", "") and M.about("Jensen Huang resigns", "Jensen Huang", "Nvidia")


def test_a_story_nobody_watches_is_never_started_as_a_film(monkeypatch):
    monkeypatch.setattr(search, "search", lambda q, n: [dict(title=f"{q.split()[0]} Lee talks", url=f"https://{s}.com/a", snippet="") for s in ("one", "two", "three")])
    monkeypatch.setattr(research.time, "sleep", lambda s: None)
    m = lambda n: dict(name=n, evidence=9, how=9, arc=9, money=9, fresh=9, curiosity=9, format="film", why="w", worry="o")  # noqa: E731
    monkeypatch.setattr(ai, "generate", lambda p, **k: {"stories": [m("Ann Lee"), m("Bob Lee")]})
    monkeypatch.setattr(M, "measure", lambda n, p: dict(wanted=1.0, third=700, small=0, videos=[]) if n == "Ann Lee" else dict(wanted=7.5, third=130_000, small=40_000, videos=[]))
    t = research.compare([dict(name="Ann Lee", product="A", hook="", urls=[]), dict(name="Bob Lee", product="B", hook="", urls=[])], [])
    assert [x["name"] for x in t] == ["Bob Lee", "Ann Lee"] and t[1]["score"] < research.PASS_MARK <= t[0]["score"] and "hardly anybody" in t[1]["worry"]


def test_a_story_the_press_tells_needs_no_founders_blog():
    c = [dict(strong=True, source="reputable", url=f"https://{s}.com/x", claim="c") for s in ("a", "b", "c", "d") for _ in range(12)]
    assert research.good_enough(dict(claims=c, gaps=["who they were before", "at least 5 quotes in their own words", "too few facts from their own words"]))
    assert not research.good_enough(dict(claims=c, gaps=["a dated money series (revenue)"])) and not research.good_enough(dict(claims=c[:20], gaps=["who they were before", "x"]))


def test_the_chooser_no_longer_skips_what_people_know():
    src = open(research.__file__, encoding="utf-8").read()
    assert "Skip big companies" not in src and research.WEIGHTS["wanted"] == max(research.WEIGHTS.values())


def test_a_product_named_like_an_everyday_thing_needs_its_context():
    assert not M.about("Indian Schools & Ghost Stories", "Zain Javaid", "Ghost", "Indian Schools & Ghost Stories funny animation about a company of friends")
    assert M.about("What happened to Ghost?", "Zain Javaid", "Ghost", "What happened to Ghost? The AI start-up of Zain Javaid explained")


# ---- 30 Dec 2026: the first research on a well-known company brought podcasts and forum posts, no money and wrong years
def test_a_year_is_never_guessed():
    from studio import research as R
    assert R.said_when("2024-12-11", "OpenAI released it on December 11.") == ""
    assert R.said_when("2026-12-11", "On December 11, 2026 it was released.") == "2026-12-11"
    assert R.said_when("2025", "Last year it lost money.", "2026-03-02") == "2025" and R.said_when("2019", "Last year it lost money.", "2026-03-02") == ""


def test_a_known_company_is_researched_in_the_press(monkeypatch):
    from studio import research as R, search
    text = "OpenAI said its revenue was $13 billion in 2026. " * 40
    hits = [dict(title="t", url=f"https://www.{s}/a{k}", date=f"2026-{k + 1:02d}-03", snippet="", text=text) for s in ("cnbc.com", "bbc.com", "fortune.com") for k in range(8)]
    monkeypatch.setattr(search, "news", lambda q, n=8, days=540: hits)
    monkeypatch.setattr(search, "read", lambda u: "")
    monkeypatch.setattr(R.time, "sleep", lambda s: None)
    monkeypatch.setattr(R.ai, "generate", lambda *a, **k: dict(searches=["OpenAI losses 2026", "somebody else"]))
    pages = {}
    assert R.press("Sam Altman", "OpenAI", "Why does it lose money?", pages) == 12  # four of each house, the newest first
    assert all(p["tier"] == "reputable" and p["date"] >= "2026-05" for p in pages.values())


def test_a_known_company_needs_dated_money_not_a_childhood():
    import datetime
    from studio import research as R
    now = datetime.date.today().isoformat()[:7]
    c = lambda k, **m: dict(id=f"C{k:03d}", claim=f"Revenue was ${k + 20} billion", quote="q", strong=True, source="reputable", date=now, url=f"https://{'abcd'[k % 4]}.com/x", phase="growth", kind="number", **m)  # noqa: E731
    r = dict(question="Why?", claims=[c(k) for k in range(70)], sheets={})
    assert R.coverage(r) == ["at least one real setback and what it cost"] and R.good_enough(dict(r, gaps=R.coverage(r)))
    thin = dict(question="Why?", claims=[dict(c(k), claim="He liked computers", kind="background") for k in range(66)], sheets={})
    assert not R.good_enough(dict(thin, gaps=R.coverage(thin)))
