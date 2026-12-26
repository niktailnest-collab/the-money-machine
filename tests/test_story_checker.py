"""The story checker: a page belongs to a story by its real names, and a figure is only backed by the same figure about the same thing."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from studio import research as R, search  # noqa: E402

TEXT = "An interview about running nine AI agents. " + "The revenue grew month after month and the agents did the work. " * 30


def claim(text, source="reputable", url="a", **k):
    return dict(claim=text, quote=text, source=source, url=url, phase="now", kind="event", date="2026-05", **k)


def test_loose_labels_name_the_real_product():
    assert R.labels("DataFast & AI-Powered Micro-Apps") == ["DataFast"]
    assert R.labels("AI-Agent Driven Org (Slack AI Workforce)") == []
    assert R.labels("ICM Architect Folder / Ace Surfaces Brand Agent")[0] == "ICM Architect Folder"
    for real in ("Base44", "Photo AI", "TypingMind", "Polsia", "AiFA Labs"):
        assert R.labels(real) == [real]


def test_pages_about_the_story_are_kept_whatever_the_label():
    assert R.is_about("Kenshi Arasaki. " + TEXT, "Kenshi Arasaki", "AI-Agent Driven Org (Slack AI Workforce)")
    assert R.is_about("How DataFast grew. " + TEXT, "Marc Lou", "DataFast & AI-Powered Micro-Apps")
    assert R.is_about("Today on Henry SaaS. " + TEXT, "Henry (Henry SaaS)", "SaaS Scaling Playbook & Exit")


def test_a_namesake_or_a_stranger_is_still_refused():
    assert not R.is_about("Tony Dinh helps families with home loans. " * 30, "Tony Dinh", "TypingMind")
    assert not R.is_about("Kenshi Arasaki won the judo final. " * 30, "Kenshi Arasaki", "AI-Agent Driven Org (Slack AI Workforce)")
    assert not R.is_about(TEXT, "Henry (Henry SaaS)", "SaaS Scaling Playbook & Exit")


def test_different_figures_are_never_merged():
    out = R.ledger([claim("Revenue was $1 million in 2025", "primary"), claim("Revenue was $5 million in 2025", "reputable", "b")])
    assert len(out) == 2


def test_the_same_figure_in_other_words_is_merged():
    out = R.ledger([claim("Base44 was sold to Wix for $80 million in cash"), claim("Wix paid 80 million dollars to buy Base44 in cash", url="b")])
    assert len(out) == 1 and out[0]["also"] == ["b"]


def test_a_shared_number_alone_backs_nothing():
    for good, weak in (("He got 15 users on launch day", "The company employs 15 people in Tel Aviv"),
                       ("Base44 has 400,000 customers", "The Base44 video had 400,000 views"),
                       ("Revenue was $80 million", "He turned down an $80 million offer")):
        out = R.ledger([claim(good, "primary"), claim(weak, "other", "b")], "Maor Shlomo Base44")
        assert [c["strong"] for c in out if c["url"] == "b"] == [False], weak
    out = R.ledger([claim("Monthly revenue reached $30,000 in May", "primary"), claim("By May the app had monthly revenue of $30K, says a blog", "other", "b")])
    assert all(c["strong"] for c in out)


def test_the_story_s_own_pages_are_read(monkeypatch):
    monkeypatch.setattr(R, "discover", lambda n, p: {"own": [], "hn": "", "interviews": []})
    monkeypatch.setattr(R.time, "sleep", lambda s: None)
    for f in ("search", "hn_by", "hn_authors"):
        monkeypatch.setattr(search, f, lambda *a, **k: [])
    monkeypatch.setattr(search, "wiki", lambda *a: "")
    monkeypatch.setattr(search, "read", lambda u, *a: "Kenshi Arasaki. " + TEXT)
    out = R.gather("Kenshi Arasaki", "AI-Agent Driven Org (Slack AI Workforce)", given=["https://example.com/interview"])
    assert list(out) == ["https://example.com/interview"]


def fake_web(monkeypatch, pages, own=(), found=(), authors=()):
    monkeypatch.setattr(R, "discover", lambda n, p: {"own": list(own), "hn": "", "interviews": []})
    monkeypatch.setattr(R.time, "sleep", lambda s: None)
    monkeypatch.setattr(search, "search", lambda *a, **k: [dict(title="", url=u, snippet="") for u in found])
    monkeypatch.setattr(search, "hn_by", lambda *a, **k: [dict(url="https://hn/1", date="2026-01-01", text="DataFast " * 200)])
    monkeypatch.setattr(search, "hn_authors", lambda *a, **k: list(authors))
    monkeypatch.setattr(search, "wiki", lambda *a: "")
    monkeypatch.setattr(search, "links", lambda u: [])
    monkeypatch.setattr(search, "sitemap", lambda u: [])
    monkeypatch.setattr(search, "read", lambda u, *a: pages.get(u, ""))


def test_another_company_with_the_same_name_stays_out(monkeypatch):
    repair = "DataFast offers cloud services, backup and computer repair in Ohio. " * 30
    real = "DataFast is web analytics made by Marc Lou. " * 30
    pages = {"https://datafast.net": repair, "https://datafast.net/about": repair, "https://datafast.net/blogs": repair,
             "https://datafa.st": real, "https://smallblog.com/x": repair}
    fake_web(monkeypatch, pages, own=["https://datafast.net/blogs", "https://datafa.st"], found=["https://datafast.net/about", "https://smallblog.com/x"])
    out = R.gather("Marc Lou", "DataFast & AI-Powered Micro-Apps")
    assert list(out) == ["https://datafa.st"] and out["https://datafa.st"]["tier"] == "primary"


def test_a_frequent_poster_is_not_the_founder(monkeypatch):
    fake_web(monkeypatch, {}, authors=["ingve"] * 5)
    assert not R.gather("Marc Lou", "DataFast")
    fake_web(monkeypatch, {}, authors=["marclou"] * 3)
    assert len(R.gather("Marc Lou", "DataFast")) == 1


def test_a_name_in_no_result_is_dropped_and_real_pages_come_first(monkeypatch, tmp_path):
    from studio import ai, people, trends, variety
    monkeypatch.setattr(R, "ROOT", str(tmp_path))
    monkeypatch.setattr(R.time, "sleep", lambda s: None)
    monkeypatch.setattr(variety, "load_ledger", lambda *a: {"videos": []})
    monkeypatch.setattr(people, "names_to_skip", lambda *a: [])
    monkeypatch.setattr(people, "load", lambda *a: {"people": []})
    monkeypatch.setattr(people, "check", lambda *a, **k: (True, ""))
    monkeypatch.setattr(trends, "notes", lambda k: "")
    monkeypatch.setattr(search, "hn", lambda *a: [])
    monkeypatch.setattr(search, "search", lambda *a: [dict(title="Allie Miller on agents", url="https://a.com/1", snippet=""),
                                                     dict(title="How Liam Dunne built ListMint", url="https://b.com/2", snippet="")])
    monkeypatch.setattr(ai, "generate", lambda *a, **k: {"topics": [
        {"name": "Liam Dunne", "product": "ListMint", "hook": "", "urls": ["https://a.com/1"]},
        {"name": "Made Up", "product": "Nothing", "hook": "", "urls": ["https://a.com/1"]}]})
    got = R.topics()["topics"]
    assert [t["name"] for t in got] == ["Liam Dunne"] and got[0]["urls"][0] == "https://b.com/2"


def test_only_talks_about_this_person_and_this_business_are_heard(monkeypatch):
    from studio import research as R, search
    ep = lambda t, a, m=60: dict(title=t, show="Founders", about=a, date="2026-08-01", minutes=m, url="https://podcasts.apple.com/" + R.squash(t), audio="https://x/a.mp3")  # noqa: E731
    monkeypatch.setattr(search, "podcasts", lambda q, n=10: [ep("Liam Dunne on hurling", "The Wexford manager looks back"), ep("Liam Dunne: zero to $100k", "How he built ListMint", 50), ep("ListMint review", "A tool")])
    monkeypatch.setattr(R.time, "sleep", lambda s: None)
    assert [e["title"] for e in R.spoken_interviews("Liam Dunne", "ListMint", "ListMint")] == ["Liam Dunne: zero to $100k"]


def test_a_podcast_that_can_not_be_had_is_followed_by_the_next(monkeypatch):
    from studio import research as R, search
    eps = [dict(title=f"E{i}", show="S", about="", date="2026-01-01", minutes=50, url=f"https://p/{i}", audio=f"https://x/{i}.mp3") for i in range(6)]
    monkeypatch.setattr(R, "spoken_interviews", lambda *a: eps)
    monkeypatch.setattr(search, "listen", lambda a, m=1: "word " * 900 if a[-5] in "345" else "")
    pages = {}
    assert R.hear("Bo Li", "App", pages) == 2 and set(pages) == {"https://p/3", "https://p/4"}
