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
        width = 2688 if pick.get(sid, {}).get("upscaled") or face[0] + face[2] > 1344 else 1344  # (2x upscaled)
        return "crop", round(min(0.8, max(0.2, (face[0] + face[2] / 2) / width)), 2)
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


PEAK_RULES = """This animated true-story film is already on YouTube. Viewers watched the moments below more than the
rest of the film (they kept watching or went back to them). Decide whether ONE of them makes a great standalone
YouTube Short that brings new viewers to the full film. Be strict: most films have no such moment.
A great one: understandable with no context (the first line sets up who and what is at stake), grabs in 2 seconds,
20-55 seconds, ends on a punch, a twist or an open question, honest (never cut a line so it changes its meaning,
no advice, no promises of money). You may drop a few lines at the start or end of a moment, never add any.
Return JSON {{"pick": {{"moment": 1, "lines": ["line ids in order"], "title": "under 60 characters, true, curious",
"hook": "top text, max 9 words", "why": "why this works alone", "score": "1-10; 8+ only if clearly great"}}}}
or {{"pick": null, "why": "..."}} if none is clearly great."""


def peak(slug, tl_path, min_views=300):
    """Owner, 15 Dec 2026: an extra Short only if it is truly the best moment, chosen AFTER release from what viewers
    watched most, and the AI agrees it works alone. Uses the film's YouTube retention curve (studio/analytics.py):
    the moments that hold viewers best compared with the film's usual decline."""
    import math
    from studio import ai, variety
    p = os.path.join(ROOT, "episodes", slug, "storyboard.json")
    sb = json.load(open(p, encoding="utf-8"))
    led = next((v for v in variety.load_ledger()["videos"] if v["slug"] == slug), {})
    res = led.get("results", {})
    curve = [(float(x), float(y)) for x, y in res.get("retention", []) if y]
    if len(curve) < 40 or res.get("views", 0) < min_views:
        print(f"[peak] not enough viewer data yet ({res.get('views', 0)} views, {len(curve)} points)", flush=True)
        return []
    tl = json.load(open(tl_path))
    lines = [(l[0], l[1], l[2]) for b in tl for l in b["lines"]]
    total = max(e for _, _, e in lines)
    # the film's usual decline: a smooth fit of log(watch ratio); a moment "holds" when it is above that line
    pts = [(x, math.log(max(y, 1e-3))) for x, y in curve if 0.04 <= x <= 0.97]
    n = len(pts)
    mx = sum(x for x, _ in pts) / n
    my = sum(y for _, y in pts) / n
    k = sum((x - mx) * (y - my) for x, y in pts) / max(1e-9, sum((x - mx) ** 2 for x, _ in pts))
    hold = {round(x, 3): y - (my + k * (x - mx)) for x, y in pts}

    def score(s, e):
        v = [h for x, h in hold.items() if s / total <= x <= e / total]
        return sum(v) / len(v) if v else -9

    trailer_ids = {i for seg in sb.get("trailer", {}).get("segments", []) for i in seg[0]}
    wins = []
    for i in range(len(lines)):
        for j in range(i, len(lines)):
            dur = lines[j][2] - lines[i][1]
            if dur > 55:
                break
            if dur >= 20:
                ids = [x[0] for x in lines[i:j + 1]]
                if len(set(ids) & trailer_ids) / len(ids) <= 0.45:
                    wins.append((score(lines[i][1], lines[j][2]), ids))
    wins.sort(key=lambda w: -w[0])
    top = []
    for sc, ids in wins:  # the 3 best moments that don't overlap
        if all(not set(ids) & set(t) for _, t in top):
            top.append((sc, ids))
        if len(top) == 3:
            break
    if not top:
        return []
    text = {l["id"]: f"{sb['chars'].get(l['spk'], {}).get('name') or 'Narrator'}: {l.get('sub') or l['text']}"
            for l in sb["lines"]}
    prompt = PEAK_RULES + f"\n\nFILM: {sb['title']}\n" + "\n\n".join(
        f"MOMENT {m} (held viewers {sc:+.2f} above the film's usual curve):\n" +
        "\n".join(f"{i} {text.get(i, '')}" for i in ids) for m, (sc, ids) in enumerate(top, 1))
    r = ai.generate(prompt, want_json=True, max_tokens=1500)
    pk = (r or {}).get("pick") if isinstance(r, dict) else None
    try:
        good = pk and float(pk.get("score", 0)) >= MIN_SCORE
    except (TypeError, ValueError):
        good = False
    if not good:
        print(f"[peak] no moment is strong enough on its own: {(r or {}).get('why', '') if isinstance(r, dict) else ''}",
              flush=True)
        sb["peak_checked"] = True
        json.dump(sb, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        return []
    allowed = set(top[int(pk.get("moment", 1)) - 1][1]) if str(pk.get("moment", "1")).isdigit() and \
        1 <= int(pk.get("moment", 1)) <= len(top) else set()
    order = [l[0] for l in lines]
    ids = sorted({i for i in pk.get("lines", []) if i in allowed}, key=order.index)
    lt = {l[0]: (l[1], l[2]) for l in lines}
    if not ids or not 18 <= sum(lt[i][1] - lt[i][0] + 0.3 for i in ids) <= 58:
        print("[peak] the chosen lines don't make a 18-58 s Short", flush=True)
        return []
    pick_p = os.path.join(ROOT, "episodes", slug, "pick.json")
    pick = json.load(open(pick_p)) if os.path.exists(pick_p) else {}
    segs, run = [], [ids[0]]
    for a, b in zip(ids, ids[1:]):
        if order.index(b) == order.index(a) + 1 and framing(sb, tl, [a], pick) == framing(sb, tl, [b], pick):
            run.append(b)
        else:
            segs.append(run)
            run = [b]
    segs.append(run)
    sb["shorts"] = [{"title": str(pk.get("title", ""))[:70], "hook": str(pk.get("hook", ""))[:70],
                     "end": "Full story on our channel", "why": pk.get("why", ""), "from": "viewers",
                     "segments": [[s, *framing(sb, tl, s, pick), None] for s in segs]}]
    sb["peak_checked"] = True
    json.dump(sb, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"[peak] {pk.get('title')} ({pk.get('score')}/10): {pk.get('why')}", flush=True)
    return sb["shorts"]


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[3] == "peak":
        print(json.dumps(peak(sys.argv[1], sys.argv[2]), ensure_ascii=False))
    elif len(sys.argv) > 3 and sys.argv[3] == "reframe":
        print(json.dumps(reframe(sys.argv[1], sys.argv[2])))
    else:
        print(json.dumps(plan(sys.argv[1], sys.argv[2]), indent=1, ensure_ascii=False))
