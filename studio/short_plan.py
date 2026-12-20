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


def _list(x):
    """A list from the AI's answer, whatever came instead (a dict, a number, a string)."""
    return x if isinstance(x, list) else []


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
    for part in _list(r.get("parts"))[:3]:
        if not isinstance(part, dict):
            continue
        got = [x for x in _list(part.get("lines")) if isinstance(x, str) and x in by]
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
    notes = "; ".join(str(x) for x in _list(r.get("confusing"))[:5] if x)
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


# ------------------------------------------------------------------------------------------------------------------
# The Short as its own little film (19 Dec 2026, owner: clips from the long film only make sense to someone who saw
# the film - "if I never saw the long one I don't understand what they're saying or what is happening"). So the Short
# gets its OWN script, written for a stranger: a narrator tells the story in ~45 seconds from the start, a character
# speaks only for a feeling or a decision, the same sets, people and graphics as the film, and it ends on the
# question the full film answers. Its lines are voiced with the film's (kaggle/film/run.py, ids S01...) and drawn
# upright by studio/trailer.py build_story.

STORY_WORDS = (95, 140)  # about 40-55 seconds


def sets_of(sb):
    out = {}
    for sid, s in sb.get("shots", {}).items():
        if s.get("set") or sb.get("style") == "cartoon":
            out[sid] = re.split(r"(?<=[.!?])\s", str(s.get("prompt", "")))[0][:110]
    return out


def story_sees(sb, short):
    names = {k: (c.get("name") or "Narrator") for k, c in sb["chars"].items()}
    out = [f"[top of screen] {short['hook']}"]
    out += [f"{names.get(l['spk'], 'Narrator')}: {l['sub']}" for l in short["lines"]]
    out.append(f"[end card] {short['end']}")
    return "\n".join(out)


def clean_story(sb, r):
    """The AI's Short script as storyboard parts, or None (unknown sets or people, wrong length, invented numbers)."""
    from engine.cartoon_spec import MOOD_NAMES, POSE_NAMES, SPOTS
    from studio import screenwriter as S
    ok, sets, chars = said(sb), sets_of(sb), sb["chars"]
    lines, beats, n = [], [], 0
    for sc in _list(r.get("scenes"))[:5]:
        if not isinstance(sc, dict) or not isinstance(sc.get("set"), str) or sc.get("set") not in sets:
            continue
        who = {a: str(p) for a, p in (sc.get("who") or {}).items() if a in chars and a != "narr"} \
            if isinstance(sc.get("who"), dict) else {}
        who = {a: p if any(w in SPOTS for w in p.lower().replace("-", "_").split()) else "centre" for a, p in who.items()}
        bl, raw_shows, acts, moods, extra = [], {}, {}, {}, {}
        for ln in _list(sc.get("lines"))[:6]:
            if not isinstance(ln, dict) or not isinstance(ln.get("line"), str) or not ln["line"].strip():
                continue
            spk = ln.get("spk") if isinstance(ln.get("spk"), str) and ln.get("spk") in chars else "narr"
            text = ln["line"].strip()
            if not digits(text) <= ok or S.BANNED.search(text) or S.VIEWER.search(text):
                return None  # a Short never says a number the film doesn't, nor talks to the viewer
            n += 1
            lid = f"S{n:02d}"
            lines.append(S.to_line({"id": lid, "spk": spk, "line": text, "src": [], "mode": ""}, chars))
            bl.append(lid)
            if spk != "narr" and spk not in who:  # whoever speaks is on stage
                who[spk] = next((p for p in ("right", "left", "centre") if p not in " ".join(who.values())), "centre")
            if isinstance(ln.get("show"), dict):
                raw_shows[lid] = ln["show"]
            a = ln.get("act")
            a = [a] if isinstance(a, str) else a if isinstance(a, list) else []
            if [p for p in a if isinstance(p, str) and p in POSE_NAMES]:
                acts[lid] = [p for p in a if isinstance(p, str) and p in POSE_NAMES][:2]
            if isinstance(ln.get("mood"), str) and ln.get("mood") in MOOD_NAMES:
                moods[lid] = ln["mood"]
            for k in ("effect", "prop"):  # the studio's own built features (engine/extras), by name
                if ln.get(k):
                    extra.setdefault(k + "s", {})[lid] = ln[k]
        if not bl:
            continue
        if not who:  # never an empty room: the story's person is there
            main = next((c for c in chars if c != "narr"), None)
            if main:
                who = {main: "centre"}
        by_id = {l["id"]: {"line": l["sub"]} for l in lines}
        scene = {"who": dict(list(who.items())[:3]), "acts": acts, "moods": moods,
                 "shows": S.clean_shows(raw_shows, bl, by_id)}
        scene.update(S.clean_workshop(dict(extra, transition=sc.get("transition")), bl, scene["who"]))
        beats.append({"lines": bl, "shots": [sc["set"]], "scene": {k: v for k, v in scene.items() if v},
                      "mood": "hype"})
    words = sum(len(l["sub"].split()) for l in lines)
    hook = r.get("hook") if isinstance(r.get("hook"), str) else ""
    end = r.get("end") if isinstance(r.get("end"), str) else ""
    if not beats or not (STORY_WORDS[0] * 0.85 <= words <= STORY_WORDS[1] * 1.15):
        return None
    if not hook.strip() or len(hook.split()) > 10 or not digits(hook) <= ok or not digits(end) <= ok:
        return None
    return {"hook": hook.strip()[:80], "end": (end.strip() or "The full story is on our channel")[:70],
            "lines": lines, "beats": beats}


def learned_text():
    """What the Short writer must use from the studio's learning (each part '' until there is something):
    our own Shorts' results (studio/analytics.py short_lessons), the playbook's "short" rules (studio/strategist.py,
    from the niche's best Shorts) and this week's Shorts openings on similar channels (studio/trends.py)."""
    learned = ""
    try:  # what our own Shorts' results taught us (studio/analytics.py short_lessons, weekly)
        les = json.load(open(os.path.join(ROOT, "data", "short_lessons.json"), encoding="utf-8"))
        if les:
            learned = "Lessons from how our past Shorts did (follow them unless they break a rule here): " + \
                      " | ".join(str(x) for x in les[-6:]) + "\n"
    except (OSError, ValueError):
        pass
    try:  # what the strategist learned from the niche's best Shorts (area "short" of the playbook)
        from studio import strategist
        n = strategist.notes("short")
        learned += n + "\n" if n else ""
    except Exception:
        pass
    try:  # what's working in similar Shorts this week (the weekly trend check)
        from studio import trends
        n = trends.notes("short")
        learned += n + "\n" if n else ""
    except Exception:
        pass
    return learned


def write_story(sb, note=None, tries=3, learned=None):
    """The Short's own script (sb["short"]), checked by a cold read; None if no try was usable.
    learned: the learning block to follow (default: today's, from learned_text())."""
    names = {k: (c.get("name") or "Narrator") for k, c in sb["chars"].items()}
    film = "\n".join(f"{names.get(l['spk'], 'Narrator')}: {(l.get('sub') or l['text'])[:160]}" for l in sb["lines"])
    cast = ", ".join(f"{k} ({c.get('name')})" for k, c in sb["chars"].items() if k != "narr")
    from engine import shows as SH
    if learned is None:
        learned = learned_text()
    best, best_score, feedback = None, -1.0, ""
    for attempt in range(tries):
        r = ask(
            learned + "Write the script of a 45-second vertical YouTube Short that retells this true story for someone who "
            "has NEVER seen the long film. It is its own little film, not clips: it must make complete sense alone.\n"
            "- Mostly the narrator, in short spoken sentences (95-140 words in all, 8-13 lines).\n"
            "- Line 1 grabs: the most surprising true fact, with the person's name and what they did.\n"
            "- Then, in order: who they were and what they had to lose; the risk or what went wrong; the result.\n"
            "- At most 3 short lines from the characters, only for a feeling or a decision, each understandable "
            "alone (no \"that\" or \"it\" without saying what).\n"
            "- End on the question the full film answers (how exactly they did it), without telling the viewer what "
            "to do. No advice, no 'you can do this too', no money promises.\n"
            "- Only facts and numbers from the film below.\n"
            f"- 3-4 scenes, each on one of these sets: {json.dumps(sets_of(sb))}. People: {cast}. Spots: left, "
            "right, centre, desk. Moods: happy, excited, proud, worried, tired, surprised, sceptical, focused, angry.\n"
            f"- At least {int(__import__('engine.style', fromlist=['of']).of(sb)['graphics_share'] * 100)}% of "
            "narration lines show a graphic: {\"kind\": counter|chart_up|chart_down|timeline|versus|steps|"
            f"map|icon, \"value\", \"label\", \"items\"}} (icons: {', '.join(SH.ICONS)}); numbers only from that line.\n"
            + (f"- Features the studio built for itself (a graphic goes in a line's \"show\" by its name, a gesture "
               "in \"act\", an effect in the line's \"effect\": name, a prop in its \"prop\": name, a transition in "
               "the scene's \"transition\": name; use a few where they fit):\n"
               f"{__import__('engine.extras', fromlist=['describe']).describe()}\n"
               if __import__('engine.extras', fromlist=['describe']).describe() else "") +
            "The hook is the top text for the first seconds (who did what, max 9 words). The end card says what the "
            "full film shows (max 8 words).\n"
            + (f"The owner's note: \"{note}\".\n" if note else "")
            + (f"A test viewer who never saw the film was confused by the last version: {feedback}. Fix that.\n"
               if feedback else "")
            + f"TITLE: {sb.get('title', '')}\nTHE FILM:\n{film[:22000]}\n"
            "Return JSON {\"hook\": \"...\", \"end\": \"...\", \"scenes\": [{\"set\": \"a01\", \"who\": {\"tony\": "
            "\"centre\"}, \"lines\": [{\"spk\": \"narr\", \"line\": \"...\", \"show\": {...}}, {\"spk\": \"tony\", "
            "\"line\": \"...\", \"mood\": \"worried\", \"act\": \"shrug\"}]}]}.", max_tokens=2500, job="short_plan")
        short = clean_story(sb, r)
        if not short:
            feedback = feedback or "the answer had the wrong length, unknown sets, or numbers the film doesn't say"
            continue
        c = ask("You are a YouTube viewer who has never heard of this story. This is everything a 45-second Short "
                "shows you (spoken lines with who says them, and the words on screen):\n\n" + story_sees(sb, short) +
                "\n\nAnswer as JSON {\"who\": \"...\", \"what\": \"one sentence\", \"confusing\": [\"each moment you "
                "couldn't follow and why\"], \"clarity\": 0-10, \"pull\": 0-10}. Be strict.",
                max_tokens=600, job="short_check")
        try:
            score = min(float(c.get("clarity", 0)), float(c.get("pull", 0)) + 2)
        except (TypeError, ValueError):
            score = 0.0
        notes = "; ".join(str(x) for x in _list(c.get("confusing"))[:5] if x)
        print(f"[short_plan] story try {attempt + 1}: clarity {score:.1f} {notes[:160]}", flush=True)
        if score > best_score:
            best, best_score = short, score
        if score >= 8:
            break
        feedback = notes or "it wasn't clear who it is about and what happened"
    if best:
        best["clarity"] = best_score
    return best
