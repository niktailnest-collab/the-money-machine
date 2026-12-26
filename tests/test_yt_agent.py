"""tools/yt_agent: the six tools and the templates run without Claude, and only what proved itself has a say in our films."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import doc_write as W  # noqa: E402
from tools.yt_agent import pipeline as Y  # noqa: E402


def test_all_six_tools_and_the_templates_run_alone():
    assert Y.check() == dict.fromkeys(Y.TOOLS) and Y.main(["test"]) == 0


def test_a_template_goes_to_any_service_or_to_the_free_chain(monkeypatch):
    from studio import ai
    got = []
    monkeypatch.setattr(ai, "_openai_style", lambda url, key, model, q, *a, **k: got.append((url, key, model, q)) or "{\"a\": 1}")
    monkeypatch.setattr(ai, "generate", lambda q, **k: "free")
    for k in ("YT_AGENT_API_KEY", "YT_AGENT_MODEL"):
        monkeypatch.delenv(k, raising=False)
    assert Y.ask("package", "a film {x}") == "free"
    for k, v in dict(YT_AGENT_API_KEY="k", YT_AGENT_MODEL="m", YT_AGENT_BASE_URL="https://x/v1/").items():
        monkeypatch.setenv(k, v)
    assert Y.ask("package", "a film {x}", want_json=True) == {"a": 1}
    url, key, model, q = got[0]
    assert (url, key, model) == ("https://x/v1/chat/completions", "k", "m") and "a film {x}" in q and "{voice}" not in q and "One narrator" in q


def test_a_title_and_its_thumbnail_never_say_the_same_twice():
    d = dict(title="15 Signups, Then $80 Million", other_titles=["15 Signups, Then $80 Million", "The App Nobody Wanted Until June"],
             thumbs=[dict(words="15 SIGNUPS|$80 MILLION"), dict(words="HE BUILT IT|ALONE"), dict(words="NO INVESTORS")])
    W.paired(d)
    assert d["title"] == "15 Signups, Then $80 Million" and [t["words"] for t in d["thumbs"]] == ["HE BUILT IT|ALONE", "NO INVESTORS"]
    d = dict(title="An Amazing Incredible Founder", other_titles=["Fifteen Users, Then $80 Million"], thumbs=[dict(words="AMAZING FOUNDER"), dict(words="INCREDIBLE")])
    W.paired(d)
    assert d["title"] == "Fifteen Users, Then $80 Million"


def test_chapters_follow_youtubes_rules():
    from studio import describe
    tl = lambda *ts: [dict(lines=[[f"{'ABCD'[i]}01", t, t + 1]], t0=t) for i, t in enumerate(ts)]  # noqa: E731
    sb = lambda n: dict(style="documentary", beats=[dict(chapter=[i + 1, f"Part {i}"], lines=[f"{'ABCD'[i]}01"]) for i in range(n)])  # noqa: E731
    assert describe.chapters(sb(4), tl(0, 40, 45, 90)).count("\n") == 2  # the one 5 seconds long is left out
    assert describe.chapters(sb(2), tl(0, 40)) == ""  # two chapters are none for YouTube
