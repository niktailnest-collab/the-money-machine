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
    out, last = ["0:00 Cold open"], 0.0
    for b in sb["beats"]:
        if "chapter" in b and b.get("lines") and b["lines"][0] in first:
            num, title = b["chapter"]
            title = title if any(c.isupper() for c in title[1:]) else title.title()  # keeps "AI", "B2B"
            name = title if not num or sb.get("open") else f"Chapter {num}: {title}"  # (30 Dec 2026: the name of a chapter says enough)
            t = max(0.0, first[b['lines'][0]] - (0 if sb.get("style") == "documentary" else 1.9))  # (chapter card: 1.9 s before)
            if t < 10:  # YouTube: chapters start at 0:00 and are at least 10 s long
                out = ["0:00 " + name]
                continue
            if t - last < 10:  # (a chapter under 10 s, or fewer than 3 of them, and YouTube shows none at all)
                continue
            last = t
            out.append(f"{mmss(t)} {name}")
    return "\n".join(out) if len(out) >= 3 else ""


def default_template(sb):
    """The description when nobody wrote one: what the film covers (its own recap, which comes from cited facts),
    chapters, sources and the dramatisation label. Plain and factual: no advice, no calls to copy anything."""
    recap = " ".join(sb.get("recap") or [])[:900]
    urls = list(dict.fromkeys((u if "watch?" in u else u.split("?")[0]) for u in (sb.get("sources") or [])))
    sources = "\n".join(f"- {u}" for u in urls[:12])
    if sb.get("open"):  # written for this film with its title (studio/doc_write.py): what he sees before "more" comes first, nothing in capitals above it
        return "\n".join(["TITLE", sb["title"], "", "DESCRIPTION", sb["open"], "", *([sb["about"], ""] if sb.get("about") else []),
                          *([] if sb.get("kind") == "doc_short" else ["CHAPTERS", "{chapters}", ""]), "SOURCES", sources or "- public interviews and reports", "",
                          f"{sb.get('label', '')}. {sb.get('disclaimer', '')}".strip(". ") + ".", "Made with AI tools (pictures, voice, music); the story and the figures come from the public sources above.",
                          "", " ".join(sb.get("hashtags") or [])]).strip()
    return "\n".join([
        "TITLE", sb["title"], "",
        "DESCRIPTION", (sb.get("promise") or "").strip(), "", recap, "",
        *([] if sb.get("kind") == "doc_short" else ["CHAPTERS", "{chapters}", ""]),
        "SOURCES", sources or "- public interviews and the founder's own posts", "",
        "ABOUT THIS VIDEO", f"{sb.get('label', '')}. {sb.get('disclaimer', '')}".strip(". "),
        "Made with AI tools (pictures, voices, music); the story and figures come from the public sources above.",
    ])


def build(slug, timeline_path, out=None):
    sb = SB.load(slug)
    tl = json.load(open(timeline_path))
    p = os.path.join(ROOT, "episodes", slug, "description.md")
    tpl = open(p, encoding="utf-8").read() if os.path.exists(p) else default_template(sb)
    c = chapters(sb, tl) if "{chapters}" in tpl else ""
    text = (tpl if c else tpl.replace("CHAPTERS\n{chapters}\n\n", "")).replace("{chapters}", c)
    if out:
        open(out, "w", encoding="utf-8").write(text)
    return text


if __name__ == "__main__":
    print(build(*sys.argv[1:4]))
