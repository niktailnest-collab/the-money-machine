"""Six small YouTube tools and their instructions, usable by the studio alone: no Claude, no installation, no key for the tools themselves.

python -m tools.yt_agent.pipeline test                      all six tools on built-in examples: do they still run?
python -m tools.yt_agent.pipeline title "A title" "THUMB"   one tool by hand (also: hook "first line")
python -m tools.yt_agent.pipeline ask package input.txt     one of the prompt templates, answered by an AI

The tools (skills/, unchanged) are Jake Schincariol's youtube-agent-skill, MIT licence, revision a2feb2104981; the templates in prompts/ are
his instructions with everything about Claude, a waiting person and command lines taken out.
Which AI answers: with YT_AGENT_API_KEY and YT_AGENT_MODEL set, any OpenAI-compatible service at YT_AGENT_BASE_URL (e.g. a paid one, only
if the owner wants that); otherwise the studio's own free chain (studio/ai.py).

What the studio uses (tried on our own scripts, 26 Dec 2026): title() for every title with its thumbnail (studio/doc_write.py).
What it does NOT use for decisions: hook(). It gave our strongest opening and a weak one the same 34 points and plain clickbait 75; it was made
for people who talk to the viewer about the viewer. deadair, retention and swipe are here for when there is something to measure.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
TOOLS = dict(hook="yt-script/hookscore.py", title="yt-package/title.py", deadair="yt-edit/deadair.py", chapters="yt-chapters/chapters.py",
             retention="yt-retention/retention.py", swipe="yt-viral/swipe.py")


class ToolError(RuntimeError):
    pass


def run(tool, *args):
    """One tool as its own process; its answer as Python data."""
    r = subprocess.run([sys.executable, os.path.join(HERE, "skills", TOOLS[tool]), *map(str, args), "--json"], capture_output=True, text=True, timeout=60)
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise ToolError(f"{tool}: {(r.stderr or r.stdout).strip()[-300:] or 'no answer'}") from None


def _file(text, end):
    f = tempfile.NamedTemporaryFile("w", suffix=end, delete=False, encoding="utf-8")
    with f:
        f.write(text)
    return f.name


def _with(tool, text, end, *more):
    p = _file(text, end)
    try:
        return run(tool, p, *more)
    finally:
        os.remove(p)


def cues(lines):
    """[(start, end, words)] or the studio's voice.json lines -> the transcript the tools read."""
    segs = [dict(start=x["t0"], end=x["t1"], text=x.get("say") or " ".join(w[0] for w in x.get("words") or [])) if isinstance(x, dict) else dict(start=x[0], end=x[1], text=x[2]) for x in lines]
    return json.dumps(dict(segments=segs))


def hook(line):
    return run("hook", "--hook", line)[0]


def title(text, thumb=None):
    """{"score", "issues": [[kind, why]], "good": [...]}"""
    return run("title", "--title", text, *(["--thumb", str(thumb).replace("|", " ")] if thumb else []))[0]


def deadair(lines, floor=.45):
    return _with("deadair", cues(lines), ".json", "--floor", floor)


def chapters(lines, target=7):
    return _with("chapters", cues(lines), ".json", "--target", target)


def retention(points, duration=None, lines=None):
    """points: [[part of the video 0-1, share still watching]] as YouTube's Analytics gives them, or percent already."""
    k = 100 if max(p[0] for p in points) <= 1.01 else 1
    p, t = _file("\n".join(f"{a * k:.3f},{b * k:.3f}" for a, b in points), ".csv"), _file(cues(lines), ".json") if lines else None
    try:
        return run("retention", p, *(["--duration", duration] if duration else []), *(["--transcript", t] if t else []))
    finally:
        for f in filter(None, (p, t)):
            os.remove(f)


def swipe(videos, least=1.5):
    """videos: [{"channel", "title", "views", "url"}]; at least four of a channel, or it says that it can't tell."""
    return _with("swipe", json.dumps(videos), ".json", "--min", least)


# ---- the instructions, for any AI
def templates():
    return sorted(f[:-3] for f in os.listdir(os.path.join(HERE, "prompts")) if f.endswith(".md"))


def voice():
    """How this channel sounds (what voice.md was for): the house rules the studio's own writer follows."""
    sys.path.insert(0, ROOT) if ROOT not in sys.path else None
    from studio.doc_write import HOUSE
    return HOUSE


def learned():
    """What the studio's own work has taught it since (studio/craft.py, the weekly strategist): the instructions grow, they are no fixed template."""
    sys.path.insert(0, ROOT) if ROOT not in sys.path else None
    from studio import craft, strategist
    return " ".join(x for x in (craft.notes(), strategist.notes("writer"), strategist.notes("title")) if x)


def prompt(name, given, form="Plain text."):
    t = open(os.path.join(HERE, "prompts", name + ".md"), encoding="utf-8").read()
    t = t.replace("{voice}", "{voice}\n\n" + learned())
    for k, v in (("voice", voice()), ("form", form), ("input", given)):  # (the input last: braces in it are left alone)
        t = t.replace("{" + k + "}", v)
    return t


def ask(name, given, form="Plain text.", want_json=False, max_tokens=4000):
    q = prompt(name, given, form)
    key, model = os.environ.get("YT_AGENT_API_KEY"), os.environ.get("YT_AGENT_MODEL")
    sys.path.insert(0, ROOT) if ROOT not in sys.path else None
    from studio import ai
    if key and model:
        url = os.environ.get("YT_AGENT_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        a = ai._openai_style(url + "/chat/completions", key, model, q, want_json, max_tokens)
        return ai.parse_json(a) if want_json else a
    return ai.generate(q, want_json=want_json, max_tokens=max_tokens)


# ---- does everything run?
def check():
    """{tool: None or what is wrong}. Known inputs with known answers; no internet and no AI."""
    talk = [(i * 6.0, i * 6.0 + 5, f"{w} sentence number {i} about {w} and what happened with {w}") for i, w in enumerate(["money", "money", "money", "users", "users", "users", "costs", "costs", "costs", "ending", "ending", "ending"])]
    tests = dict(
        hook=lambda: 0 <= hook("The first customer paid nine dollars.")["verdict"] <= 100,
        title=lambda: title("15 Signups, Then $80 Million", "HE BUILT IT|ALONE")["score"] > title("The Amazing Secret Journey", "AMAZING JOURNEY")["score"],
        deadair=lambda: any(c["kind"] == "REPEAT" for c in deadair([(0, 2, "he built the whole thing alone"), (2.1, 4, "he built the whole thing alone")])["cuts"]) and deadair(talk)["removed"] > 0,
        chapters=lambda: chapters(talk, 4)["valid"],
        retention=lambda: retention([[i / 20, 1 - i * .02 - (.2 if i > 8 else 0)] for i in range(21)], 300, talk)["cliffs"][0]["at_seconds"] == 120,
        swipe=lambda: swipe([dict(channel="A", title=f"How I made ${i}", views=v) for i, v in enumerate((100, 110, 90, 900))])["outliers"][0]["multiple"] > 5)
    out = {}
    for k, f in tests.items():
        try:
            out[k] = None if f() else "answered, but not what it should"
        except Exception as e:  # noqa: BLE001
            out[k] = f"{type(e).__name__}: {str(e)[:200]}"
    return out


def main(a):
    if a[:1] == ["test"]:
        r = check()
        for k, bad in r.items():
            print(f"{'FAILED' if bad else 'ok    '} {k:<10} {bad or ''}".rstrip())
        n = [t for t in templates() if re.search(r"claude|\{(?!voice|input|form)\w+\}", open(os.path.join(HERE, "prompts", t + ".md"), encoding="utf-8").read(), re.I)]
        print(f"{'FAILED' if n else 'ok    '} templates  {', '.join(n or templates())}")
        return 1 if n or any(r.values()) else 0
    if a[:1] == ["title"] and len(a) > 1:
        print(json.dumps(title(*a[1:3]), indent=1))
    elif a[:1] == ["hook"] and len(a) > 1:
        print(json.dumps(hook(a[1]), indent=1))
    elif a[:1] == ["ask"] and len(a) > 2 and a[1] in templates():
        print(ask(a[1], open(a[2], encoding="utf-8").read()))
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
