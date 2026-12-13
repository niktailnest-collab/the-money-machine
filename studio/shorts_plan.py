"""Pick at most ONE extra Short from a finished film, and only if a moment is truly strong on its own (owner, 13 Dec
2026: long videos come first; one great clip beats three average ones). The trailer is separate.

python studio/shorts_plan.py <slug> <timeline.json>   -> storyboard "shorts": [...] (built by trailer.py ... all)

A good cut-down Short (docs/SHORTS.md): one moment, understandable with no context, a hook in the first 2 seconds,
20-58 seconds, ends on a line that makes you want the rest (or loops). Honest: nothing out of context that changes
its meaning, no advice framing. The AI proposes the moments; this code checks them against the film's real timing,
picks the framing (split call or a crop around the speaker's face), and drops anything too short, too long, or
overlapping the trailer too much.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import storyboard as SB  # noqa: E402

RULES = """You pick standalone YouTube Shorts from an animated true-story film. Propose {n} different moments. Each:
- understandable with NO context (the first line must set it up: who, what is at stake);
- a hook in the first 2 seconds: the first line or the top text must create a question;
- 20-55 seconds of the film's own lines, in order, consecutive or nearly (you may skip a line that needs context);
- ends on a line with a punch, a twist or an open question (it should make people want the full story);
- honest: never cut a line so it changes its meaning; no "copy this", no advice, no promises of money.
Avoid the trailer's lines where possible: {trailer}.
Return JSON {{"shorts": [{{"title": "under 60 characters, true, curious", "hook": "top text, max 9 words",
"lines": ["line ids in order"], "why": "why this works alone",
"score": "1-10, honest: would a stranger scrolling stop AND watch to the end? 8+ only if clearly yes"}}]}}"""


def framing(sb, tl, ids, pick):
    """'call' for the split-screen video calls, otherwise a crop centred on the speaking character's face."""
    beat = next((b for b in tl if any(l[0] == ids[0] for l in b["lines"])), None)
    if beat and any(s.startswith("call:") for s in beat["shots"]):
        return "call", 0.5
    if beat and beat["shots"][0].startswith("media:"):
        return "full", 0.5  # app footage is shown whole, not cropped
    sid = beat["shots"][0] if beat else None
    face = pick.get(sid, {}).get("face") if sid else None
    if face:
        return "crop", round(min(0.8, max(0.2, (face[0] + face[2] / 2) / 1344)), 2)
    return "crop", 0.5


MIN_SCORE = 8


def plan(slug, tl_path, n=1):
    from studio import ai
    p = os.path.join(ROOT, "episodes", slug, "storyboard.json")
    sb = json.load(open(p, encoding="utf-8"))
    tl = json.load(open(tl_path))
    lt = {l[0]: (l[1], l[2]) for b in tl for l in b["lines"]}
    pick = json.load(open(os.path.join(ROOT, "episodes", slug, "pick.json")))
    trailer_ids = [i for seg in sb.get("trailer", {}).get("segments", []) for i in seg[0]]
    script = "\n".join(f"{l['id']} ({lt[l['id']][1] - lt[l['id']][0]:.0f}s) "
                       f"{sb['chars'].get(l['spk'], {}).get('name') or 'Narrator'}: {l.get('sub') or l['text']}"
                       for l in sb["lines"] if l["id"] in lt)
    r = ai.generate(RULES.format(n=n + 2, trailer=", ".join(trailer_ids) or "none") + f"\n\nTITLE: {sb['title']}\n"
                    f"SCRIPT (id, seconds, speaker: line):\n{script}", want_json=True, max_tokens=3000)
    cands = r.get("shorts", []) if isinstance(r, dict) else r
    order = [l["id"] for l in sb["lines"]]
    out, used = [], set()
    def num(x):
        try:
            return float(x)
        except (TypeError, ValueError):
            return 0
    cands = sorted([c for c in cands if isinstance(c, dict)], key=lambda c: -num(c.get("score")))
    for c in cands:
        if num(c.get("score")) < MIN_SCORE:
            print(f"[shorts] skipped '{c.get('title')}': score {c.get('score')} (needs {MIN_SCORE})", flush=True)
            continue
        ids = [i for i in c.get("lines", []) if i in lt]
        ids = sorted(dict.fromkeys(ids), key=order.index)
        if not ids:
            continue
        dur = sum(lt[i][1] - lt[i][0] + 0.3 for i in ids)
        overlap = len(set(ids) & (set(trailer_ids) | used)) / len(ids)
        if not 18 <= dur <= 58 or overlap > 0.45:
            print(f"[shorts] skipped '{c.get('title')}': {dur:.0f}s, overlap {overlap:.0%}", flush=True)
            continue
        if re.search(r"copy this|steal|guarantee|get rich|you can too", json.dumps(c), re.I):
            continue
        segs, run = [], [ids[0]]
        for a, b in zip(ids, ids[1:]):  # consecutive lines in the same framing play as one segment
            if order.index(b) == order.index(a) + 1 and framing(sb, tl, [a], pick) == framing(sb, tl, [b], pick):
                run.append(b)
            else:
                segs.append(run)
                run = [b]
        segs.append(run)
        out.append({"title": c.get("title", "")[:70], "hook": c.get("hook", "")[:70],
                    "end": "Full story on our channel", "why": c.get("why", ""),
                    "segments": [[s, *framing(sb, tl, s, pick), None] for s in segs]})
        used |= set(ids)
        print(f"[shorts] {len(out)}: {c.get('title')} ({dur:.0f}s)", flush=True)
        if len(out) == n:
            break
    sb["shorts"] = out
    json.dump(sb, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return out


def reframe(slug, tl_path):
    """Tool Shorts: after the cut, frame each line around the speaker's real face position (from the picks)."""
    p = os.path.join(ROOT, "episodes", slug, "storyboard.json")
    sb = json.load(open(p, encoding="utf-8"))
    tl = json.load(open(tl_path))
    pick = json.load(open(os.path.join(ROOT, "episodes", slug, "pick.json")))
    ids = [i for seg in sb["trailer"]["segments"] for i in seg[0]]
    segs = []
    for i in ids:
        f = framing(sb, tl, [i], pick)
        if segs and tuple(segs[-1][1:3]) == f:
            segs[-1][0].append(i)
        else:
            segs.append([[i], *f, None])
    sb["trailer"]["segments"] = segs
    json.dump(sb, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return segs


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[3] == "reframe":
        print(json.dumps(reframe(sys.argv[1], sys.argv[2])))
    else:
        print(json.dumps(plan(sys.argv[1], sys.argv[2]), indent=1, ensure_ascii=False))
