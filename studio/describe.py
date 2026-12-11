"""Write the YouTube description for a cut film: chapter times come from its timeline, so they always match.

python studio/describe.py <slug> <timeline.json> [out.txt]

Uses episodes/<slug>/description.md as the template. "{chapters}" in it is replaced by the chapter list
(0:00 cold open, then every beat with a "chapter" in the storyboard).
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import storyboard as SB  # noqa: E402


def mmss(t):
    t = int(round(t))
    return f"{t // 60}:{t % 60:02d}"


def chapters(sb, timeline):
    first = {b["lines"][0][0]: b["t0"] for b in timeline if b["lines"]}
    out = ["0:00 Cold open"]
    for b in sb["beats"]:
        if "chapter" in b and b.get("lines"):
            num, title = b["chapter"]
            name = title.title() if not num else f"Chapter {num}: {title.title()}"
            out.append(f"{mmss(max(0.0, first[b['lines'][0]] - 1.9))} {name}")  # the chapter card shows 1.9 s before
    return "\n".join(out)


def build(slug, timeline_path, out=None):
    sb = SB.load(slug)
    tl = json.load(open(timeline_path))
    tpl = open(os.path.join(ROOT, "episodes", slug, "description.md"), encoding="utf-8").read()
    text = tpl.replace("{chapters}", chapters(sb, tl))
    if out:
        open(out, "w", encoding="utf-8").write(text)
    return text


if __name__ == "__main__":
    print(build(*sys.argv[1:4]))
