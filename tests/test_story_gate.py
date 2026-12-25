"""The story gate must judge what a fact says. On 21-24 Dec 2026 it stopped four stories in a row, because their best
facts used words that weren't on its list ("acquired", "earned") or carried another label ("event")."""
import json, os, sys
import pytest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "studio"))
import research  # noqa: E402


def gaps(slug):
    return research.coverage(json.load(open(os.path.join(ROOT, "episodes", slug, "research.json"))))


@pytest.mark.parametrize("slug", ["base44", "datafast-ai-powered-micro-apps"])
def test_well_documented_stories_pass(slug):
    assert gaps(slug) == []


@pytest.mark.parametrize("slug", ["clairvo", "saas-scaling-playbook-exit"])
def test_thin_stories_still_stop(slug):
    assert gaps(slug)


@pytest.mark.parametrize("slug", ["typingmind", "polsia"])
def test_stories_already_told_still_pass(slug):
    assert gaps(slug) == []


@pytest.mark.parametrize("text,money", [
    ("Wix acquired Base44 in June 2025 for about $80 million.", True), ("He hit $1 million ARR three weeks after launch.", True),
    ("Marc earned $105,143 in November 2026.", True), ("Roadmap for 2027", False), ("It took 124 days", False)])
def test_money_facts(text, money):
    assert bool(research.MONEY.search(text)) is money


def test_titles_are_not_a_status():
    assert not research.STATUS.search("Nick Saraev's roadmap for 2027")
    assert research.STATUS.search("Wix acquired Base44")
