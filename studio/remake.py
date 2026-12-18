"""Make it again - only the parts the owner didn't like (owner, 18 Dec 2026: "ask me what I don't like: the long
video, the Short, the thumbnail, the description or the title").

    /change @slug [film,short,thumb,title,desc] what should be different     (from the website or Telegram)
    /change @slug [all] ...                                                  (everything again, fresh)

This module does the text parts on GitHub (no GPU): a new title and/or description (episodes/<slug>/description.md,
used by the upload) and new trailer moments (storyboard["trailer"], drawn again by the next cut). The conductor then
redoes the film, the Short (a new cut) or the thumbnails as needed.

    python studio/remake.py <slug> <parts, comma separated> <note>
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai  # noqa: E402

PARTS = {"film": "the long film", "short": "the Short", "thumb": "the thumbnail", "title": "the title",
         "desc": "the description", "all": "everything"}
RULES = ("Rules: only facts and numbers that are in the film's lines; no advice, no 'copy this' or 'steal the steps' "
         "framing; no clickbait that the film doesn't deliver; plain English.")


def parse(arg):
    """'[thumb,title] make it punchier' -> (["thumb", "title"], "make it punchier"); no brackets -> ([], arg)."""
    m = re.match(r"\s*\[([a-z, ]*)\]\s*(.*)", arg or "", re.S)
    if not m:
        return [], (arg or "").strip()
    parts = [p.strip() for p in m.group(1).split(",") if p.strip() in PARTS]
    return (["all"] if "all" in parts else list(dict.fromkeys(parts))), m.group(2).strip()


def digits(text):
    return set(re.findall(r"\d[\d,.]*\d|\d", text or ""))


def said(sb):
    return set().union(*(digits(l.get("sub") or l.get("text", "")) for l in sb["lines"])) | digits(sb.get("title"))


def sections(text):
    out, cur = {}, None
    for line in text.split("\n"):
        if line.strip() and line.strip().upper() == line.strip() and len(line.strip()) < 40 and \
                not re.search(r"\d", line):
            cur = line.strip()
            out[cur] = []
        elif cur:
            out[cur].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def title_desc(slug, sb, parts, note):
    from studio import describe
    p = os.path.join(ROOT, "episodes", slug, "description.md")
    tpl = open(p, encoding="utf-8").read() if os.path.exists(p) else describe.default_template(sb)
    s = sections(tpl)
    want = [k for k in ("title", "desc") if k in parts]
    recap = " ".join(sb.get("recap") or [])[:1500]
    r = ai.generate(
        f"A YouTube film's {' and '.join(PARTS[k] for k in want)} must be redone. The owner says: \"{note or 'make it better'}\".\n"
        f"Current title: {s.get('TITLE', sb['title'])}\nCurrent description: {s.get('DESCRIPTION', '')}\n"
        f"What the film covers: {recap}\n{RULES}\n"
        "Return JSON {\"title\": \"new title, at most 70 characters\", \"description\": \"2-4 sentences\"}.",
        want_json=True, max_tokens=800)
    ok = said(sb)
    if "title" in want and isinstance(r.get("title"), str) and r["title"].strip() and digits(r["title"]) <= ok:
        s["TITLE"] = r["title"].strip()[:100]
    if "desc" in want and isinstance(r.get("description"), str) and r["description"].strip() \
            and digits(r["description"]) <= ok:
        s["DESCRIPTION"] = r["description"].strip()[:1500]
    s.setdefault("CHAPTERS", "{chapters}")
    order = ["TITLE", "DESCRIPTION"] + [k for k in s if k not in ("TITLE", "DESCRIPTION")]
    open(p, "w", encoding="utf-8").write("\n\n".join(f"{k}\n{s[k]}" for k in order if k in s) + "\n")
    return s.get("TITLE"), s.get("DESCRIPTION")


def trailer(slug, sb, note):
    """New moments for the trailer Short: runs of consecutive lines (at most about 55 s) and a hook line."""
    lines = sb["lines"]
    ids = [l["id"] for l in lines]
    names = {k: (c.get("name") or "Narrator") for k, c in sb["chars"].items()}
    text = "\n".join(f"{l['id']} {names.get(l['spk'], l['spk'])}: {(l.get('sub') or l['text'])[:140]}" for l in lines)
    old = sb.get("trailer") or {}
    r = ai.generate(
        "Pick the moments for a 45-55 second vertical trailer Short of this film: 2-3 runs of CONSECUTIVE lines "
        "that hook a viewer in the first 2 seconds, show the conflict and the payoff, and make them want the full "
        f"film. The owner didn't like the last trailer: \"{note or 'make it better'}\". Last time: "
        f"{json.dumps(old.get('segments', []))[:300]}.\n{RULES}\nLINES:\n{text[:24000]}\n"
        "Return JSON {\"hook\": \"a short hook for the top of the screen, at most 8 words\", "
        "\"segments\": [[\"A02\", \"A03\"], [\"C10\", \"C11\", \"C12\"]]}.", want_json=True, max_tokens=800)
    segs = []
    for seg in (r.get("segments") or [])[:3]:
        seg = [x for x in (seg if isinstance(seg, list) else []) if x in ids]
        if seg:
            i = ids.index(seg[0])
            segs.append(ids[i:i + min(len(seg), 8)])  # always consecutive, as the trailer cutter expects
    if not segs:
        raise RuntimeError("no usable trailer moments in the answer")
    hook = r.get("hook") if isinstance(r.get("hook"), str) and digits(r["hook"]) <= said(sb) else old.get("hook")
    sb["trailer"] = {"hook": (hook or sb["title"])[:80], "segments": [[s, "crop", 0.5, None] for s in segs]}
    return sb["trailer"]


def main(slug, parts, note):
    p = os.path.join(ROOT, "episodes", slug, "storyboard.json")
    sb = json.load(open(p, encoding="utf-8"))
    parts = [x for x in parts.split(",") if x]
    out = {"parts": parts, "note": note}
    if "thumb" in parts:  # the thumbnail planner reads it (studio/thumb_plan.py)
        sb.setdefault("owner_notes", {})["thumbnail"] = note
    if {"title", "desc"} & set(parts):
        out["title"], out["description"] = title_desc(slug, sb, parts, note)
    if "short" in parts:
        out["trailer"] = trailer(slug, sb, note)
    json.dump(sb, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    json.dump(out, open(os.path.join(ROOT, "episodes", slug, "remake.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return out


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], " ".join(sys.argv[3:]))
