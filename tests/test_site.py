"""The owner's review page keeps to docs/skills/REVIEW_PAGE.md."""
import os
import re

from studio import conductor as C

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = open(os.path.join(ROOT, "site", "index.html"), encoding="utf-8").read()


def test_every_step_of_the_studio_has_plain_words_on_the_page():
    """26 Dec 2026: the documentary steps were missing, the owner saw "doc_paint"."""
    known = set(re.findall(r"(\w+): \[", S[S.index("const STEP"):S.index("const esc")]))
    assert not set(C.STEP_WORDS) - known


def test_unknown_is_never_shown_as_nothing_to_do():
    assert "couldn’t be loaded" in S and "ST = s ? JSON.parse(s) : {videos: {}}" not in S


def test_nothing_is_dropped_on_one_tap():
    assert not re.search(r"onclick=\"send\('/stop", S) and "confirm(" in S


def test_everything_tappable_is_a_button_with_a_name_and_keeps_its_shape():
    assert not re.findall(r"<(?:div|span|img)[^>]*onclick", S)
    assert all("aria-label" in b for b in re.findall(r"<button[^>]*>↻", S))
    assert all("width=" in i and "height=" in i and "alt=" in i for i in re.findall(r"<img[^>]*>", S))
    assert "min-height:44px" in S and "maximum-scale" not in S and "user-scalable" not in S and ":focus-visible" in S


def test_film_captions_break_where_a_reader_would():
    from studio.doc_plan import captions
    say = lambda t: [c["s"] for c in captions([dict(words=[(w, i * .3) for i, w in enumerate(t.split())], t0=0, t1=9.)], 10)]  # noqa: E731
    assert say("Eighty million dollars, in cash.")[0] in ("Eighty million|dollars,", "Eighty|million dollars,")
    assert not any(re.search(r"\b(the|a|he)\|", c) for c in say("That's how many signed up when he launched the app he'd built alone."))
