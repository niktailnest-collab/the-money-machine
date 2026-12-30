"""From script + voice to a film: which picture is on screen when, and what the GPU has to make.

python studio/doc_plan.py <slug> VOICE_DIR PAGES_JSON   ->  episodes/<slug>/cut.json (shots with times) and jobs.json (pictures to make)
Rules: a shot lasts 2.4 to 7.2 s, cuts fall on spoken words, a long line gets a second picture, a very short one borrows from the next.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import doc as D  # noqa: E402

LEAD = .45       # the film starts, a breath, then the voice
TAIL = 1.9       # the last picture stays after the last word
MOVING = 8       # AI scenes that really move (about 22 GPU minutes each); the others get a camera move
AWAY = [  # small in-between pictures of the same room, for lines that outlast their picture
    dict(do="scene", who="only a pair of hands", what="hands typing on the laptop keys, the mug beside them", where="desk", move="the fingers type calmly"),
    dict(do="scene", who="nobody", what="the plants on the window sill and the soft shapes of the street behind the glass", where="desk", move="the leaves sway gently"),
    dict(do="scene", who="only one hand", what="a hand writes in a small notebook next to the laptop", where="desk", move="the pen moves along a line"),
    dict(do="scene", who="nobody", what="steam rises from the black mug on the wooden desk", where="desk", move="thin steam curls up"),
    dict(do="scene", who="nobody", what="the desk chair pushed back, the laptop open, the room empty", where="desk", move="the curtain moves slightly")]


def every_word(t, say):
    """All words of the script with a time each: a word the listener wrote differently ("15" for "Fifteen") gets its time from
    its neighbours. What is shown is always the script, never the listener's spelling."""
    want, have = say.split(), t["words"]
    at, k = [None] * len(want), 0
    for i, w in enumerate(want):
        if k < len(have) and have[k][0] == w:
            at[i], k = have[k][1], k + 1
        else:  # is it further on? then the ones between were never in the script's order
            n = next((j for j in range(k, len(have)) if have[j][0] == w), None)
            left = want[i + 1:]
            if n is not None and sum(h[0] in left for h in have[k:n]) == 0:
                at[i], k = have[n][1], n + 1
    known = [(-1, t["t0"])] + [(i, x) for i, x in enumerate(at) if x is not None] + [(len(want), t["t1"])]
    for (i, a), (j, b) in zip(known, known[1:]):
        for m in range(i + 1, j):
            at[m] = a if i < 0 and m == 0 else a + (b - a) * (m - i) / (j - i)
    return dict(t, words=[[w, round(x, 2)] for w, x in zip(want, at)])


def spans(T, total):
    """[line, start, end] of every line's picture time: from just before it is spoken to just before the next one."""
    a = [0.0] + [max(0, t["t0"] + LEAD - .12) for t in T[1:]]
    return [[t, a[i], a[i + 1] if i + 1 < len(a) else total] for i, t in enumerate(T)]


def cut_points(t, a, b, n):
    """n-1 moments inside a line for a change of picture: at the starts of words, best after a comma or full stop."""
    ws = [(w, x + LEAD) for w, x in t["words"]]
    out, lo = [], a
    for k in range(1, n):
        want = a + (b - a) * k / n
        best = None
        for i in range(1, len(ws)):
            x = ws[i][1] - .08
            if x < lo + D.MIN_S or x > b - D.MIN_S * (n - k):
                continue
            c = abs(x - want) - (.9 if re.search(r"[.,!?:;]$", ws[i - 1][0]) else 0)
            if best is None or c < best[0]:
                best = (c, x)
        out.append(best[1] if best else min(max(want, lo + D.MIN_S), b - D.MIN_S * (n - k)))
        lo = out[-1]
    return out


def moment(s, ln, t, a, b):
    """When inside the shot the counted thing happens, as a part of its length: the last coin falls on "nothing", the crowd
    bursts on the number."""
    ws = [(re.sub(r"[^a-z0-9]", "", w.lower()), x + LEAD) for w, x in t["words"]]
    if s["do"] == "lost":
        hit = [x for w, x in ws if w in ("nothing", "gone", "zero", "none")]
        x = hit[-1] - .55 if hit else None
    elif s["do"] == "crowd":
        big = {"ten", "eleven", "twelve", "hundred", "thousand", "million"}  # ("Ten thousand people, in three weeks": not "three")
        x = next((x for w, x in ws if w in big or D.numbers(w) or w in D._ONES or w in D._TENS or w[:1].isdigit()), None)
        if x is not None and x < a + .2:
            x = a + .2  # said right on the cut: the crowd starts at once
    else:
        x = None
    return (x - a) / (b - a) if x is not None and a < x < b else None


def plan(doc, V, pages, fx, tall=False):
    T = V["lines"]
    by = {ln["id"]: (ln, "dawn") for ln in doc["short"]["lines"]} if tall else {ln["id"]: (ln, c["time"]) for c in doc["chapters"] for ln in c["lines"]}
    T = [every_word(t, by[t["id"]][0]["say"]) for t in T]
    total = T[-1]["t1"] + LEAD + TAIL
    S, away = [], 0

    def usable(s):
        return not (s and s["do"] == "page" and not (pages.get(D.key({"u": s["url"], "f": s.get("find", "")})) or {}).get("ok"))
    for t, a, b in spans(T, total):
        ln, day = by[t["id"]]
        day = ln.get("time") or day
        shows = [s for s in (ln["show"], ln.get("then")) if s and usable(s)] or [dict(do="desk")]
        d = b - a
        longest = 10.4 if shows[0]["do"] == "bars" else D.MAX_S  # (a chart needs its time)
        n = max(1, int(-(-d // longest)))
        if len(shows) > 1 and d >= 5.2 and shows[0]["do"] != "bars":
            n = max(n, 2)
        cuts = [a] + cut_points(t, a, b, n) + [b]
        for k in range(n):
            close = False  # (the same people are never painted twice for one line: they came out as other people, in
            if k < len(shows):  # other clothes or without a head - Base44, 25 Dec 2026. A detail of the room takes over.)
                s = shows[k]
            else:
                s, away = AWAY[away % len(AWAY)], away + 1
            S.append(dict(line=ln["id"], t0=cuts[k], t1=cuts[k + 1], show=s, time=day, close=close, first=k == 0))
    i = 0
    while i < len(S):  # too short to read: it borrows from the next picture, or goes into the one before
        s = S[i]
        if s["t1"] - s["t0"] < D.MIN_S - .01:
            need = s["t0"] + D.MIN_S
            if i + 1 < len(S) and S[i + 1]["t1"] - need >= D.MIN_S:
                s["t1"] = S[i + 1]["t0"] = need
            elif i and s["t1"] - S[i - 1]["t0"] <= 7.4:
                S[i - 1]["t1"] = s["t1"]
                S[i - 1].setdefault("also", []).append(s["line"])
                S.pop(i)
                continue
            elif i and S[i - 1]["t1"] - S[i - 1]["t0"] >= 2 * D.MIN_S - (s["t1"] - s["t0"]):
                S[i - 1]["t1"] = s["t0"] = s["t1"] - D.MIN_S
        i += 1
    tm = {t["id"]: t for t in T}
    jobs, words, notes, prev = {}, [], [], None
    for s in S:
        s["t0"], s["t1"] = round(s["t0"] * D.FPS) / D.FPS, round(s["t1"] * D.FPS) / D.FPS
    for n, s in enumerate(S):
        ln, t = by[s["line"]][0], tm[s["line"]]
        dur = s["t1"] - s["t0"]
        j = D.job(s["show"], s["time"], dur, doc, tall, s["close"], at=moment(s["show"], ln, t, s["t0"], s["t1"]))
        if j["id"] in jobs and j["type"] == "scene" and prev == j["id"]:  # never the same picture twice in a row
            j = D.job(s["show"], s["time"], dur, doc, tall, not s["close"])
        prev = j["id"]
        jobs.setdefault(j["id"], j)
        s.update(job=j["id"], kind="ai" if j["type"] == "scene" else "3d", do=s["show"]["do"])
        # nothing on the picture says "AI" (owner, 25 Dec 2026): YouTube's own label and the description say it
        if s["do"] == "bars":
            s["why"] = "a chart is read, not glanced at"
        if s["do"] == "page":
            host = re.sub(r"^www\.", "", re.match(r"https?://([^/]+)", s["show"]["url"])[1])
            notes.append(dict(s="Source: " + next((v for k, v in D.SITES.items() if host.endswith(k)), host), t0=s["t0"] + dur * .62, t1=s["t1"], plate=True))  # (on its own strip: a page is full of words)
        elif s["first"]:
            nt = D.note_for(ln, fx)
            again = notes and nt.startswith("Source:") and notes[-1]["s"].endswith(nt) and s["t0"] - notes[-1]["t1"] < 30
            if nt and not again:  # (the same source isn't repeated under picture after picture)
                notes.append(dict(s=nt, t0=s["t0"], t1=s["t1"]))
        w = ln.get("words")
        if w and s["first"] and not tall and s["do"] not in ("card", "bars", "page"):
            key = D.digits(re.sub(r"[|“”\"]", " ", w)).lower().split()
            hits = [x + LEAD for y, x in t["words"] if re.sub(r"\W", "", D.digits(y).lower()) in {re.sub(r"\W", "", k) for k in key if len(k) > 1}]
            end = next((q["t0"] for q in S[n + 1:] if q["line"] != s["line"]), s["t1"])
            end = max(end, s["t1"]) if s["kind"] == "ai" else s["t1"]
            t0 = min(max(s["t0"] + .15, hits[0] - .1 if hits else s["t0"] + .4), s["t1"] - 1.5)
            words.append(dict(s=w, t0=max(s["t0"], t0), t1=s["t1"]))
    if tall:  # most people watch Shorts without sound: the words follow the voice, a few at a time
        words = captions(T, total)
        notes = []
    chapters = [] if tall else [dict(t=next(s["t0"] for s in S if s["line"][0] == c["id"]), title=c["title"], mood=c["mood"], time=c["time"]) for c in doc["chapters"]]
    return dict(size=[1080, 1920] if tall else [1920, 1080], lead=LEAD, total=S[-1]["t1"], shots=[{k: v for k, v in s.items() if k != "first"} for s in S],
                words=words, notes=notes, chapters=chapters), jobs


def clumsy(a, b):
    """How bad a line break between two words looks: a number parted from its unit, a little word left hanging at the end."""
    unit = re.match(r"(dollars?|percent|million|billion|thousand|hundred|users?|people|months?|weeks?|days?|years?|hours?)\b", b, re.I)
    number = re.search(r"\d$", a) or re.match(r"(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion)$", a, re.I)
    return 5 * bool(unit and number) + 5 * bool(re.fullmatch(r"(a|an|the|to|of|in|on|at|for|and|or|but|his|her|he|she|it|was|is|with|when)", a, re.I))


def captions(T, total, longest=16):
    out = []
    for t in T:
        ws, cur = t["words"], []
        for i, (w, x) in enumerate(ws):
            cur.append((w, x))
            text = " ".join(c[0] for c in cur)
            nxt = ws[i + 1][0] if i + 1 < len(ws) else ""
            if not nxt or re.search(r"[.!?:]$", w) or (re.search(r",$", w) and len(cur) > 2) or len(text) + len(nxt) + 1 > 2 * longest or len(cur) >= 6:
                out.append([text, cur[0][1] + LEAD - .05, t["t1"] + LEAD if not nxt else None])
                cur = []
    for i, c in enumerate(out):
        end = out[i + 1][1] if i + 1 < len(out) else total
        c[2] = min(end, (c[2] or end) + .5)
    res = []
    for text, a, b in out:
        w, half = text.split(), len(text) / 2
        if len(text) > longest and len(w) > 1:
            k = min(range(1, len(w)), key=lambda i: abs(len(" ".join(w[:i])) - half) + clumsy(w[i - 1], w[i]))
            text = " ".join(w[:k]) + "|" + " ".join(w[k:])
        if b - a > .12:
            res.append(dict(s=text, t0=a, t1=b))
    return res


def moving(shots, jobs):
    """Which AI scenes get real movement: the opening, then the first person of every chapter, then the longest looks."""
    c = [(n, s) for n, s in enumerate(shots) if s["kind"] == "ai" and jobs[s["job"]]["motion"] and not s["close"] and s["t1"] - s["t0"] <= 6.4]
    seen, first, rest = set(), [], []
    for n, s in c:
        ch = s["line"][0]
        person = s["show"].get("who") != "nobody"
        (first if ch not in seen and person else rest).append((0 if n < 4 else 1, -(s["t1"] - s["t0"]) if person else 9, s["job"]))
        if person:
            seen.add(ch)
    return list(dict.fromkeys(j for _, _, j in sorted(first, key=lambda x: x[0]) + sorted(rest)))


MUSIC = {"low": "sparse and reflective, a single soft felt piano over a low warm pad, slow pulse, space between the notes, 78 bpm",
         "lift": "hopeful and forward-moving, felt piano with light plucked synth and a soft steady pulse, warm bass, 96 bpm",
         "reckon": "tense but restrained, low pulsing synth and muted piano, quiet ticking rhythm, unresolved, 88 bpm"}


STORY_SCENES, STORY_MOVES = 12, 5  # about two GPU hours instead of six to ten


def look_of(slug):
    """The look this film was started with (data/state.json), else the one new films get."""
    def of(film):
        return film.get("look") or ("documentary" if any(" doc_" in h for h in film.get("history", [])) else None)
    for p, get in (("state.json", lambda d: of(d.get("videos", {}).get(slug) or {})), ("settings.json", lambda d: d.get("look"))):
        try:
            r = get(json.load(open(os.path.join(ROOT, "data", p), encoding="utf-8")))
        except (OSError, ValueError):
            r = None
        if r:
            return r
    return "documentary"


def main(slug, vdir, pages_json):
    doc = D.load(slug)
    fx = D.facts_of(json.load(open(os.path.join(ROOT, "episodes", slug, "research.json"), encoding="utf-8")))
    pages = json.load(open(pages_json)) if os.path.exists(pages_json) else {}
    alone = D.is_short(doc)
    film, jobs = (dict(shots=[], total=0), {}) if alone else plan(doc, json.load(open(os.path.join(vdir, "voice.json"))), pages, fx)
    short, js = plan(doc, json.load(open(os.path.join(vdir, "short.json"))), pages, fx, tall=True)
    order = moving(film["shots"], jobs)
    for k, i in enumerate(order[:MOVING + 4]):
        jobs[i]["animate"] = k + 1  # 1 = first; the GPU makes as many as its time allows
    thumbs = []
    for k, t in enumerate(doc["thumbs"], 1):
        j = D.job(t["show"], t.get("time") or ("dawn" if k == 2 else "morning"), 3.0, doc, still=True)
        jobs.setdefault(j["id"], j)
        thumbs.append(dict(n=k, words=t["words"], job=j["id"], why=t.get("why", "")))
    for i, j in js.items():
        jobs.setdefault(i, j)
    if D.plate_job(doc):
        j = D.plate_job(doc)
        jobs[j["id"]] = j
    seed = sum(ord(c) for c in slug)
    if look_of(slug) == "story":  # the story engine (reel/) draws nearly everything itself: only a few human moments are painted
        pick = [s["job"] for s in film["shots"] if jobs[s["job"]]["type"] == "scene"]
        pick = list(dict.fromkeys([i for i in order if i in pick][:STORY_MOVES] + pick))[:STORY_SCENES]
        jobs = {i: jobs[i] for i in pick}
        for k, i in enumerate(pick):
            jobs[i].pop("animate", None)
            if k < STORY_MOVES and i in order:
                jobs[i]["animate"] = k + 1
        thumbs = []
        from studio import board
        own = board.jobs(slug, doc)  # the pictures ordered for this film, its Short and its thumbnails (30 Dec 2026)
        if any(j.get("film") for j in own):  # (they share one look; the writer's scenes in another one would stand out between them)
            jobs = {}
        for j in own:
            jobs.setdefault(j["id"], j)
    D.save(slug, "cut.json", dict(film=film, short=short, thumbs=thumbs))
    D.save(slug, "jobs.json", dict(slug=slug, assets=os.environ.get("ASSETS_TAG", ""), home=D.key({"u": doc["home"], "f": ""}), jobs=list(jobs.values()), music=dict(seed=seed, cues=MUSIC)))
    n3 = sum(j["len"] for j in jobs.values() if j["type"] == "desk" and not j["still"])
    print(f"[plan] film {film['total']:.0f} s in {len(film['shots'])} shots, Short {short['total']:.0f} s in {len(short['shots'])}; "
          f"{sum(j['type'] == 'scene' for j in jobs.values())} AI scenes ({min(len(order), MOVING + 4)} may move), {n3} frames of the desk room", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:4])
