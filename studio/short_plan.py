"""Plan the trailer Short so a stranger understands it (19 Dec 2026: the owner wasn't sure viewers could tell what
the Shorts were saying; the old plan took 5-8 "gripping" lines from all over the film, with no setup).

A Short is a small story of its own, in 2-3 runs of consecutive lines:
  1. setup   - who this is and what they're trying (a narration line that names them is best)
  2. trouble - the risk, the fight or the thing that broke
  3. payoff  - the big result, or an open question the full film answers
Each run gets a short label on screen (where/when or what's happening), the hook says who did what, and the end card
says what the full film shows. Then a second AI reads ONLY what the viewer of the Short gets (hook, labels, lines,
end card) and must be able to say who it is about and what happened; if it can't, the plan is made again with its
notes (3 tries; the best plan is kept).

Used by studio/screenwriter.py (new films) and studio/remake.py (the owner's "Make it again: Short").
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

MAX_S, MIN_S = 55.0, 30.0
WORDS_PER_S = 2.6  # (the film's voices speak about this fast; only used to keep a plan near a minute)
RULES = ("Rules: only facts and numbers that are in the film's lines; no advice, no 'copy this', no 'you can do this', "
         "no money promises; plain words a 12-year-old understands.")


def digits(text):
    return set(re.findall(r"\d+", str(text or "").replace(",", "")))


def said(sb):
    return set().union(*(digits(l.get("sub") or l.get("text", "")) for l in sb["lines"])) | digits(sb.get("title"))


def secs(line):
    return len(str(line.get("sub") or line.get("text", "")).split()) / WORDS_PER_S + 0.3


def ask(prompt, **kw):
    from studio import ai
    r = ai.generate(prompt, want_json=True, **kw)
    if isinstance(r, list):
        r = next((x for x in r if isinstance(x, dict)), {})
    return r if isinstance(r, dict) else {}


def clean(sb, r):
    """The AI's answer as a trailer section, or None: consecutive runs in film order, about 30-55 s, true words."""
    lines = sb["lines"]
    ids = [l["id"] for l in lines]
    by = {l["id"]: l for l in lines}
    ok = said(sb)
    segs, t = [], 0.0
    for part in (r.get("parts") or [])[:3]:
        if not isinstance(part, dict):
            continue
        got = [x for x in (part.get("lines") if isinstance(part.get("lines"), list) else []) if x in by]
        if not got:
            continue
        i = ids.index(got[0])
        run = ids[i:i + min(len(got), 8)]  # always consecutive, as the trailer cutter expects
        if segs and ids.index(run[0]) <= ids.index(segs[-1][0][-1]):
            continue  # (in film order, never overlapping)
        while run and t + sum(secs(by[x]) for x in run) > MAX_S:
            run = run[:-1]
        if not run:
            break
        label = part.get("label") if isinstance(part.get("label"), str) else None
        label = label.strip()[:40] if label and len(label.split()) <= 6 and digits(label) <= ok else None
        segs.append([run, "crop", 0.5, label])
        t += sum(secs(by[x]) for x in run)
    hook = r.get("hook") if isinstance(r.get("hook"), str) else ""
    hook = hook.strip()[:80] if hook.strip() and len(hook.split()) <= 10 and digits(hook) <= ok else ""
    end = r.get("end") if isinstance(r.get("end"), str) else ""
    end = end.strip()[:70] if end.strip() and len(end.split()) <= 9 and digits(end) <= ok else ""
    film_s = sum(secs(l) for l in lines)
    if not segs or not hook or t < min(MIN_S * 0.7, film_s * 0.3):
        return None
    return {"hook": hook, "end": end or "Full story on our channel", "segments": segs}


def viewer_sees(sb, tr):
    """Everything a viewer of the Short gets, as text, in order."""
    by = {l["id"]: l for l in sb["lines"]}
    names = {k: (c.get("name") or "Narrator") for k, c in sb["chars"].items()}
    out = [f"[top of screen] {tr['hook']}"]
    for run, _, _, label in tr["segments"]:
        if label:
            out.append(f"[label] {label}")
        out += [f"{names.get(by[x]['spk'], 'Narrator')}: {by[x].get('sub') or by[x]['text']}" for x in run]
        out.append("[cut]")
    out.append(f"[end card] {tr['end']}")
    return "\n".join(out)


def check(sb, tr):
    """A cold read: can someone who knows nothing about the film follow this Short? -> (score 0-10, notes)."""
    r = ask("You are a YouTube viewer who has never heard of this story. This is everything a 50-second Short "
            "shows you (spoken lines with who says them, and the words on screen):\n\n" + viewer_sees(sb, tr) +
            "\n\nAnswer as JSON {\"who\": \"who is it about, in a few words\", \"what\": \"what happened, one sentence\", "
            "\"confusing\": [\"each moment you couldn't follow and why\"], \"want_more\": \"what would make you "
            "watch the full film\", \"clarity\": 0-10, \"pull\": 0-10}. Be strict: if a line needs context you "
            "weren't given, say so.", max_tokens=600, job="short_check")
    try:
        score = min(float(r.get("clarity", 0)), float(r.get("pull", 0)) + 2)
    except (TypeError, ValueError):
        score = 0.0
    notes = "; ".join(str(x) for x in (r.get("confusing") or [])[:5] if x)
    return score, notes


def plan(sb, note=None, tries=3):
    """The trailer section for the storyboard (and the cold-read score it got)."""
    names = {k: (c.get("name") or "Narrator") for k, c in sb["chars"].items()}
    text = "\n".join(f"{l['id']} {names.get(l['spk'], 'Narrator')}: {(l.get('sub') or l['text'])[:140]}"
                     for l in sb["lines"])
    best, best_score, feedback = None, -1.0, ""
    for attempt in range(tries):
        r = ask(
            "Plan a 40-55 second vertical trailer Short for this animated documentary. It must make sense to someone "
            "who has never seen the film, so it tells a tiny story of its own in 2-3 parts, each a run of "
            "CONSECUTIVE lines from the film (in film order):\n"
            "1. setup: who this is and what they want (best: a narration line that names the person and what they "
            "do);\n2. trouble: the risk, the doubt or what went wrong;\n3. payoff: the big result, or a question the "
            "full film answers.\nAvoid lines that only make sense with what came before (\"that\", \"it\", \"him\" "
            "with no name, replies to a missing question). Start a part on a line that stands on its own.\n"
            "Each part gets a label for the top of the screen (max 5 words: when/where or what's happening, e.g. "
            "\"2019 · Singapore\", \"Launch day\"). The hook is the first thing seen: who did what, max 9 words "
            "(e.g. \"He quit a $100k job for one app\"). The end card says what the full film shows, max 8 words "
            "(e.g. \"How he did it: full story on our channel\").\n"
            + (f"The owner's note: \"{note}\".\n" if note else "")
            + (f"A test viewer was confused by the last plan: {feedback}. Fix that.\n" if feedback else "")
            + f"{RULES}\nTITLE: {sb.get('title', '')}\nLINES:\n{text[:24000]}\n"
            "Return JSON {\"hook\": \"...\", \"parts\": [{\"lines\": [\"A01\", \"A02\"], \"label\": \"...\"}], "
            "\"end\": \"...\"}.", max_tokens=900, job="short_plan")
        tr = clean(sb, r)
        if not tr:
            feedback = feedback or "the answer was empty, too short, or used numbers the film doesn't say"
            continue
        score, notes = check(sb, tr)
        print(f"[short_plan] try {attempt + 1}: clarity {score:.1f} {notes[:160]}", flush=True)
        if score > best_score:
            best, best_score = tr, score
        if score >= 8:
            break
        feedback = notes or "it wasn't clear who it is about and what happened"
    if best:
        best["clarity"] = best_score
    return best


if __name__ == "__main__":
    sb = json.load(open(os.path.join(ROOT, "episodes", sys.argv[1], "storyboard.json"), encoding="utf-8"))
    print(json.dumps(plan(sb, " ".join(sys.argv[2:]) or None), indent=1, ensure_ascii=False))
