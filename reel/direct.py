"""The director: reads the finished script line by line and decides how every line is shown, in this film's own look.

python reel/direct.py <slug> ASSETS_DIR PICTURES_DIR [--short]     ->  episodes/<slug>/reel/plan.json (short_plan.json)
A free AI chooses; code checks every choice (figures must be in the line, cues must be words that are spoken, no picture
twice in a row, nothing empty while the narrator talks) and hands the faults back up to three times. A chapter that still
fails is planned by plain rules, so a film never waits for a good mood of an AI.
"""
import collections
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from reel.film import find, norm  # noqa: E402
from studio import doc as D  # noqa: E402

VOC = json.load(open(os.path.join(HERE, "vocabulary.json"), encoding="utf-8"))
WORLDS = os.path.join(ROOT, "data", "reel_worlds.json")
TEXTURES, MOTIFS, GROUNDS = ("dots", "grid", "lines", "none"), ("handles", "crop", "marker", "scan", "slab", "none"), ("warm", "cool", "neutral", "green", "rose")
MODES, ENTER = ("light", "dark", "accent", "alt"), ("cut", "push", "up", "zoom", "rise", "iris", "wipe", "fade")
CUES = ("at", "labelAt", "underAt", "strikeAt", "subAt", "typeAt", "breakAt", "fixAt", "gotAt", "jobAt", "midAt", "textAt", "pickAt", "realAt", "backAt", "totalAt", "bigAt", "bAt", "gapAt", "robotAt", "peopleAt", "zoomAt", "hotAt")
WORDY = re.compile(r"^text:(\d+)$")


# ---- the film's own look: a few choices by the AI, the colours worked out here so that everything stays readable
def _rgb(h):
    return [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]


def _lum(h):
    return sum(k * (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4) for k, c in zip((.2126, .7152, .0722), _rgb(h)))


def contrast(a, b):
    x, y = sorted((_lum(a), _lum(b)), reverse=True)
    return (x + .05) / (y + .05)


def world(accent, ground="warm", texture="dots", motif="handles", radius=22, second=None):
    import colorsys
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(accent or "")):
        accent = "#ff5b1f"
    h, l, s = colorsys.rgb_to_hls(*_rgb(accent))
    s = max(s, .62)
    if .11 < h < .19:  # yellow can't carry white words: it becomes amber
        h = .085
    hexa = lambda h, l, s: "#%02x%02x%02x" % tuple(round(255 * c) for c in colorsys.hls_to_rgb(h % 1, l, s))
    l = min(max(l, .36), .62)
    while contrast(hexa(h, l, s), "#ffffff") < 3.0 and l > .25:  # white words must be readable on it
        l -= .01
    while contrast(hexa(h, l, s), "#12110f") < 3.4 and l < .7:  # and it must glow on the dark ground
        l += .01
    acc = hexa(h, l, s)
    light = dict(warm=("#efece5", "#fffdf8"), cool=("#e6ebf0", "#fbfdff"), neutral=("#ececec", "#ffffff"), green=("#e6ece4", "#fbfef9"), rose=("#f1e7e6", "#fffaf9"))[ground if ground in GROUNDS else "warm"]
    dark = dict(warm=("#11100e", "#2a251f"), cool=("#0c1118", "#1d2836"), neutral=("#101010", "#292929"), green=("#0c1310", "#1e2b24"), rose=("#160e10", "#2e2023"))[ground if ground in GROUNDS else "warm"]
    return dict(accent=acc, accent2=second if re.fullmatch(r"#[0-9a-fA-F]{6}", str(second or "")) and contrast(second, "#ffffff") > 3 else hexa(h + .48, .42, .7),
                texture=texture if texture in TEXTURES else "none", motif=motif if motif in MOTIFS else "none", radius=min(40, max(0, int(radius or 0))), ground=ground,
                light=dict(bg=light[0], bg2=light[1], ink="#191714", dim="#756f65", line="rgba(20,20,24,.13)", card="#ffffff"),
                dark=dict(bg=dark[0], bg2=dark[1], ink="#f5f2ec", dim="#a09a90", line="rgba(255,255,255,.15)", card=hexa(colorsys.rgb_to_hls(*_rgb(dark[1]))[0], .135, .16 if ground != "neutral" else 0)))


def recent():
    return json.load(open(WORLDS)) if os.path.exists(WORLDS) else []


def too_alike(w, past):
    """A film must not look like one of the last two: another accent and at least two other choices of ground, texture, motif, corners."""
    import colorsys
    for p in past[-2:]:
        a, b = (colorsys.rgb_to_hls(*_rgb(x["accent"]))[0] for x in (w, p))
        same = sum(w.get(k) == p.get(k) for k in ("ground", "texture", "motif")) + (abs(w["radius"] - p["radius"]) < 6)
        if min(abs(a - b), 1 - abs(a - b)) < .09 or same > 2:
            return p.get("slug", "the last film")
    return None


def painted_look(doc):
    """The drawn graphics stand between the painted pictures: their colours should come from the same world."""
    from studio import board
    s = board.load(doc["slug"]).get("film_style")
    return f"\nA THIRD OF THIS FILM ARE PAINTED PICTURES THAT ALL LOOK LIKE THIS: {s}\nThe drawn graphics stand between them: take accent and ground from the same world of colours." if s else ""


def own_world(ask, doc, past):
    say = " ".join(x["say"] for x in D.lines(doc) or doc["short"]["lines"])[:2600]
    q = f"""You are the art director of a documentary series about real people who make money with AI. Every film gets its OWN look, taken from its own story: what is this business made of, what does it feel like to use it?
FILM: {doc['title']} ({doc['name']}, {doc['product']})
STORY: {say}{painted_look(doc)}
THE LAST FILMS LOOKED LIKE THIS, so choose something clearly different: {json.dumps([{k: p[k] for k in ('accent', 'ground', 'texture', 'motif', 'radius')} for p in past[-3:]])}
Return JSON: {{"idea": "one sentence: the picture world of this film and why it fits", "accent": "#hex, one strong colour from this story's world (not yellow)", "ground": one of {list(GROUNDS)}, "texture": one of {list(TEXTURES)} (dots = a canvas, grid = a plan, lines = a notebook), "motif": one of {list(MOTIFS)} (what marks the important thing: selection handles, crop marks, a marker stroke, a scan line, a solid slab), "radius": 0 to 40 (hard or soft corners), "score": {{"<chapter id>": "low|lift|reckon"}}}}
CHAPTERS: {[(c['id'], c['title'], c.get('mood')) for c in doc['chapters']]}"""
    r = {}
    for _ in range(2):
        try:
            r = ask(q) or {}
        except Exception as e:
            print("[director] no AI for the look:", type(e).__name__, str(e)[:100])
            break
        w = world(r.get("accent"), r.get("ground"), r.get("texture"), r.get("motif"), r.get("radius"))
        who = too_alike(w, past)
        if not who:
            return r.get("idea", ""), w, r.get("score") or {}
        q += f"\nThat is too close to {who}. Choose another colour family and other marks."
    import colorsys
    k = sum(map(ord, doc["slug"]))
    for i in range(40):  # by rule: the first look that is unlike the last ones
        c = colorsys.hls_to_rgb(((k * 37 + i * 61) % 360) / 360, .47, .85)
        w = world("#%02x%02x%02x" % tuple(round(255 * x) for x in c), GROUNDS[(k + i) % 5], TEXTURES[(k + i * 3) % 4], MOTIFS[(k + i * 5) % 6], (k * 7 + i * 11) % 40)
        if not too_alike(w, past):
            break
    return "", w, {}


# ---- checks
def spoken_numbers(text):
    return D.numbers(text) | {float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", D.digits(text)) if x.strip(",")}


def shown_numbers(v):
    """Figures in what a picture shows. Years, small counts and percent of a hundred are figures too: everything is checked."""
    out = set()
    for cur, n, k in re.findall(r"([$€£]?)(\d[\d,]*(?:\.\d+)?)\s?((?:[KMBT]|k|million|billion|trillion|thousand)\b)?", str(v)):
        out.add(float(n.replace(",", "")) * {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "b": 1e9, "billion": 1e9, "t": 1e12, "trillion": 1e12}.get(k.lower(), 1))
    return out


FALL = re.compile(r"^(fall|falls|falling|fell|drop|drops|dropped|dropping|sink|sinks|sank|sinking|shrink|shrinks|shrank|shrinking|declin\w*|plung\w*|plummet\w*|collaps\w*|dwindl\w*|tank|tanked|tanking)$")


def falls(a, line):
    """A line that falls in the sentence falls in the picture too (29 Dec 2026: "signups falling" was drawn as a rising line)."""
    w = [norm(x) for x in line.split() if norm(x)]
    at = [i for i, x in enumerate(w) if FALL.match(x)]
    if not at or min(a.get("ka", .5), a.get("kb", .9)) < 0:
        return
    far = {}
    for k in ("a", "b"):
        own = {norm(x) for x in str(a.get(k) or "").split()}
        far[k] = min((abs(i - j) for i in at for j, x in enumerate(w) if x in own), default=99)
    k = min(far, key=far.get)
    if far[k] <= 6:
        a["k" + k] = -max(.6, abs(a.get("k" + k, .7)))


def proves(find, *facts):
    """Do the words marked on a page belong to what is being said? (29 Dec 2026: a page was marked at a passage about something else)"""
    w = [norm(x) for x in str(find or "").split() if norm(x)]
    have = {norm(x) for f in facts for x in str(f or "").split()}
    return len(w) >= 2 and sum(x in have for x in w) >= .7 * len(w)


def exact(quote, *places):
    """The words of a quote as they are really spoken, if the director only wrote them a little differently ("24/7" for "twenty-four seven",
    a word left out): the longest stretch of the line that covers at least three fifths of it. None = these are other words."""
    import difflib
    q = [norm(w) for w in str(quote).replace("|", " ").split() if norm(w)]
    for p in places:
        w = [x for x in p.split() if norm(x)]
        blocks = [b for b in difflib.SequenceMatcher(None, [norm(x) for x in w], q, False).get_matching_blocks() if b.size]
        if q and blocks and sum(b.size for b in blocks) >= .6 * len(q):
            a, z = blocks[0].a, blocks[-1].a + blocks[-1].size
            if z - a <= 1.6 * len(q) + 1:
                return " ".join(w[a:z]).strip(" ,;:")
    return None


def check_shot(s, line, near, ws, dur, pics, pages, facts=""):
    """What is wrong with one shot, in words the AI can act on. Small slips are put right here."""
    bad, do, a = [], s.get("do"), s.setdefault("a", {})
    if do not in VOC:
        return [f"unknown picture '{do}'"]
    spec = VOC[do]["a"]
    s["mode"] = s.get("mode") if s.get("mode") in MODES else "light"
    s["enter"] = s.get("enter") if s.get("enter") in ENTER else "cut"
    if do in ("crowd",) and s["mode"] == "light":
        s["mode"] = "dark"
    if do == "clip" and (a.get("clip") or a.get("still")) in pics:  # (which of the two it is, is known: "clip" for a still made four finished pictures count as missing)
        i = a.get("clip") or a.get("still")
        a.pop("clip", None), a.pop("still", None)
        a[pics[i]["kind"]] = i
    for k in list(a):
        if k not in spec:
            a.pop(k)
    bad += [f"{do} needs '{k}'" for k in VOC[do]["need"] if a.get(k) in (None, "", [])]
    have = spoken_numbers(line) | spoken_numbers(near) | shown_numbers(facts)  # (said, or in the very sources this line rests on)
    known = lambda n: any(abs(n - h) <= .021 * max(n, h) for h in have)

    def text(v, n, where):
        w = str(v).replace("|", " ").split()
        if len(w) > n + 1:
            bad.append(f"{do}.{where}: {len(w)} words, at most {n}")
        for x in shown_numbers(v):
            if not known(x):
                bad.append(f"{do}.{where} shows {x:g}, which isn't said here")

    def cue(v, where):
        if isinstance(v, (int, float)):
            return min(max(0, v), max(0, dur - .6))
        if find(ws, v, 0) is None:
            bad.append(f"{do}.{where}: \"{v}\" isn't spoken in this line; use exact words of the line")
        return v
    for k, v in list(a.items()):
        t = spec[k]
        if v is None:
            a.pop(k)
        elif t == "cue":
            a[k] = cue(v, k)
        elif WORDY.match(t):
            text(v, int(WORDY.match(t)[1]), k)
        elif t in ("number", "int", "0-1", "0-100", "-1-1"):
            try:
                a[k] = float(str(v).replace(",", "").strip("$%"))
            except ValueError:
                bad.append(f"{do}.{k} must be a number")
                continue
            if t == "-1-1":
                a[k] = min(max(-1, a[k]), 1)
            if t in ("0-1", "0-100"):
                a[k] = min(max(0, a[k]), 100 if t == "0-100" else 1)
            if t != "0-1" and k in ("n", "keep") and do not in ("spread",) and not known(a[k]):
                bad.append(f"{do}.{k} = {a[k]:g} isn't said here")
            a[k] = int(a[k]) if a[k] == int(a[k]) else a[k]
        elif t.startswith("words"):
            lo, hi = map(int, t.split()[1].split("-"))
            a[k] = [str(x)[:26] for x in v] if isinstance(v, list) else []
            if not lo <= len(a[k]) <= hi:
                bad.append(f"{do}.{k}: {lo} to {hi} short names")
        elif t.startswith("items"):
            lo, hi = map(int, t.rsplit(" ", 1)[1].split("-"))
            f = dict(x.strip().split(":", 1) for x in t[t.index("{") + 1:t.index("}")].split(", "))
            if not isinstance(v, list) or not lo <= len(v) <= hi:
                bad.append(f"{do}.items: {lo} to {hi} entries")
                continue
            for i, x in enumerate(v):
                if not isinstance(x, dict):
                    v[i] = x = {"s": str(x)}
                for q, y in list(x.items()):
                    if q not in f:
                        x.pop(q)
                    elif f[q] == "cue":
                        x[q] = cue(y, f"items.{q}")
                    elif f[q] == "number":
                        try:
                            x[q] = float(str(y).replace(",", "").strip("$"))
                        except ValueError:
                            bad.append(f"{do}.items.{q} must be a plain number")
                    else:
                        text(y, int(f[q][5:]), f"items.{q}")
                bad += [f"{do}.items[{i}] needs '{q}'" for q in f if q not in CUES and x.get(q) in (None, "")]
        elif t.startswith("one of"):
            if v not in t[7:].split("|"):
                a.pop(k)
    if do in ("number", "crowd") and isinstance(a.get("n"), (int, float)):  # "$80,000,000M": the unit was meant to be read, not added
        if re.fullmatch(r"\s*(k|m|b|bn|t|tn|million|billion|trillion|thousand)\s*", str(a.get("post", "")), re.I) and known(a["n"]):
            a.pop("post")
        for x in shown_numbers(f"{a.get('pre', '')}{a['n']:g}{a.get('post', '')}" if a["n"] < 1e6 else f"{int(a['n'])}{a.get('post', '')}"):
            if not known(x):
                bad.append(f"{do}: {a.get('pre', '')}{a['n']:g}{a.get('post', '')} is not what is said; write the full number in n and leave post empty")
    if do == "lines":
        falls(a, line)
    if do == "team":  # empty places are what makes one person look alone
        a["of"] = int(max(a.get("of") or 0, a.get("n", 1) if a.get("n", 1) >= 5 else 7))
    if do == "say" and a.get("sub") and not a.get("subAt"):
        a["subAt"] = max(0.6, round(dur * .6, 1))
    if do == "quote" and norm(a.get("text", "")) not in norm(line) and norm(a.get("text", "")) not in norm(near):
        real = exact(a.get("text", ""), line)
        if real:
            a["text"] = real
        else:
            bad.append("quote: these are not the exact words of the line")
    if do == "page" and a.get("page") not in pages:
        bad.append(f"page: not in the list of real pages ({', '.join(pages) or 'none'})")
    if do == "clip" and (a.get("clip") or a.get("still")) not in pics:
        bad.append("clip: not in the list of pictures")
    if do == "crowd" and a.get("n", 0) / (a.get("unit") or 1) > 12000:
        a["unit"] = int(-(-a["n"] // 10000))
    first = [v for v in [a.get("at")] + [x.get("at") for x in a.get("items", []) if isinstance(x, dict)][:1] if v is not None]
    if first and do not in ("clip", "page", "say", "team", "drain", "press", "title", "build", "breakfix", "meter", "lines", "votes", "crowd", "org", "steps", "clutter", "spread", "calendar", "cents", "months"):
        t0 = min((x if isinstance(x, (int, float)) else (find(ws, x, 0) or 0) - ws[0][1]) for x in first)
        t0 -= max(0, (find(ws, s["on"], 0) or ws[0][1]) - ws[0][1]) if s.get("on") else 0
        if t0 > 2.4 and not a.get("label"):
            s["_late"] = round(t0, 1)
    return bad


def check_part(P, lines, times, prev, pics, pages, used, facts=None):
    bad, last = {}, list(prev)
    every = " ".join(x["say"] for x in lines)
    for i, x in enumerate(lines):
        shots = P.get(x["id"])
        ws, dur = times[x["id"]]
        b = []
        if shots is None or not isinstance(shots, list) or len(shots) > 3:
            bad[x["id"]] = ["needs a list of 1 or 2 pictures ([] = the picture before goes on)"]
            continue
        if len(shots) == 1 and dur < 1.7 and (i or prev):  # (a breath of a line: the picture before simply goes on; no question is spent on it)
            shots = P[x["id"]] = []
        if not shots:
            if i == 0 and not prev or dur > 5.5:
                b.append("this line is too long to go without a new picture")
        elif dur / len(shots) < 1.7:
            b.append(f"{len(shots)} pictures in {dur:.1f} s: too many")
        elif dur / len(shots) > 9.5:
            b.append(f"one picture for {dur:.1f} s: too long, use two")
        for k, s in enumerate(shots):
            b += check_shot(s, x["say"], every, ws, dur / len(shots), pics, pages, (facts or {}).get(x["id"], ""))
            if s.pop("_late", None):
                b.append(f"{s['do']}: nothing on screen for the first seconds; start with another picture and bring this one in with \"on\"")
            if k and find(ws, s.get("on", ""), 0) is None:
                b.append(f"picture {k + 1} needs \"on\": exact words of the line at which it comes in")
            if s.get("do") in last[-2:] and s.get("do") not in ("clip",):
                b.append(f"'{s['do']}' was just used; choose another picture")
            pic = (s.get("a") or {}).get("clip") or (s.get("a") or {}).get("still")
            if pic and pic in used:
                b.append(f"picture {pic} was used already")
            if pic:
                used.add(pic)
            last.append(s.get("do"))
        if b:
            bad[x["id"]] = b
    return bad, last


# ---- by rule, when no AI is good enough
def by_rule(x, ws, dur, prev, pics, pages, used):
    """A plain, correct picture for a line: its figure if it has one, else its strongest words."""
    say, s = x["say"], x.get("show") or {}
    nums = [n for n in sorted(spoken_numbers(say), reverse=True) if n >= 13 and not 1990 <= n <= 2035]
    money = re.search(r"\b(dollars?|revenue|profit)\b|\$", say, re.I)
    opts = []
    if s.get("do") == "page":
        opts += [dict(do="page", a=dict(page=p)) for p, u in pages.items() if u == s.get("url")]
    if s.get("do") == "bars" and all(k in i for i in s.get("items", []) for k in ("v", "label", "show")):
        opts.append(dict(do="bars", a=dict(items=[dict(k=i["label"], n=i["v"], v=i["show"]) for i in s["items"]][:6])))
    if nums and money:
        opts.append(dict(do="number", a=dict(pre="$", n=nums[0])))
    elif nums and re.search(r"\b(people|users|customers|subscribers|sign)", say, re.I):
        opts.append(dict(do="crowd", mode="dark", a=dict(n=nums[0], label=(re.search(r"\b(people|users|customers|subscribers|sign\w*)", say, re.I)[1]))))
    ss = [t.strip() for t in re.split(r"(?<=[.!?:;])\s+", say) if t.strip()]
    parts = [t.strip(" ,;:") for t in re.split(r"[,;:.!?]\s+|\s+(?=(?:but|because|so|when|while|which|since|though|and)\b)", say) if 3 <= len(t.split()) <= 14]
    whole = [t for t in ss if 2 <= len(t.split()) <= 14]  # (never a sentence broken off in the middle: "She says that was all she hoped this project")
    short = [t for t in whole if len(t.split()) <= 9] or [t for t in parts if len(t.split()) <= 9]
    best = min(short or whole or parts or ss or [say], key=lambda t: (abs(len(t.split()) - 6), t))
    w = best.split()[:14]
    w[0] = w[0][:1].upper() + w[0][1:]
    n = 1 if len(w) <= 4 else 2 if len(w) <= 9 else 3
    size = -(-len(w) // n)
    opts.append(dict(do="say", a=dict(text="|".join(" ".join(w[i:i + size]) for i in range(0, len(w), size)))))
    free = [p for p in pics if p not in used]
    if free and prev[-1:] == ["say"]:
        used.add(free[0])
        opts.insert(0, dict(do="clip", a={pics[free[0]]["kind"]: free[0]}))
    for o in opts:
        if o["do"] not in prev[-1:] or o is opts[-1]:
            o.setdefault("mode", "dark" if x.get("time") == "dawn" else "light")
            o.setdefault("enter", "push")
            return [o]


def prompt(doc, chap, lines, times, W, before, pics, pages, used, tall, facts=None, finds=None, own=None):
    voc = "\n".join(f"- {k}: {v['when']}. {json.dumps(v['a'])} e.g. {json.dumps(v['ex'], ensure_ascii=False)}" for k, v in VOC.items() if not (tall and k in ("org", "calendar", "posts", "page")))
    good = json.load(open(os.path.join(HERE, "example_plan.json"), encoding="utf-8"))
    L = "\n".join(f"{x['id']} (A PAINTED PICTURE IS SHOWN HERE, leave this line out of your plan): {x['say']}" if x["id"] in (own or {}) else f"{x['id']} ({times[x['id']][1]:.1f} s): {x['say']}" + (f"   [FACTS: {facts[x['id']][:260]}]" if facts and facts.get(x['id']) else "") for x in lines)
    return f"""You direct one chapter of a documentary. For EVERY narrated line you decide what is SEEN. Do not decorate and do not repeat the narration as text: make the idea HAPPEN on screen, so that someone watching without sound would still understand the story.

THIS FILM'S LOOK: {W['idea'] or 'clean and modern'}
PICTURES YOU CAN ORDER (name: when to use it. what it takes, with an example)
{voc}

HOW TO WRITE IT
- Return JSON: {{"lines": {{"<line id>": [picture, ...]}}}} with every line id. One picture per line, two if the line is longer than about 6 seconds or turns in the middle. [] = the picture before simply goes on (only short lines).
- picture = {{"do": name, "a": {{...}}, "mode": "light"|"dark"|"accent"|"alt", "enter": "push"|"up"|"zoom"|"rise"|"iris"|"wipe"|"fade"|"cut", "on": "words"}}. "on" only for the second picture of a line: the exact words at which it comes in.
- A cue ("at", "labelAt", "jobAt" ...) is one to three EXACT words of that line, copied letter for letter, at which this part appears; or a number of seconds after the line starts. Use cues everywhere: things must appear when they are named. "word#2" = the second time it is said.
- Only figures and names from the line itself (or its FACTS). Never invent one. Write figures short: $80M, 10,000.
- mode: dark for doubt, loss, cost and night; light for making and explaining; accent and alt (a full screen in the film's first or second colour) once each per chapter, for lines that matter. Change the mode every two or three pictures: a film that stays light looks flat.
- The first thing must be on screen within a second: never let the narrator talk over an empty picture. If the decisive word comes late, start with another picture and bring this one in with "on".
- number: n is the whole figure (80000000), pre "$"; no "M" behind it.
- Never the same picture twice within three pictures. Prefer a picture that shows HOW something works over "say". "say" at most once in four lines.
- enter "fade" when the mood changes, "zoom" when going into a detail, "rise" for a new part, "push"/"up" for the next thought.

REAL PAGES (proof; use one where the fact comes from it): {json.dumps({k: u + (f' (marked there: "{finds[u]}")' if (finds or {}).get(u) else '') for k, u in pages.items()}, ensure_ascii=False) if pages and not tall else 'none'}
MADE AND LICENSED PICTURES still free (for human moments; at most one per three lines): {json.dumps({k: v['what'] for k, v in pics.items() if k not in used}, ensure_ascii=False) if pics else 'none'}

A CHAPTER FROM ANOTHER FILM, DONE WELL:
{json.dumps(good, ensure_ascii=False)}

THE FILM: {doc['title']}. The pictures just before this chapter were: {before or 'none, this is the opening: start with something striking'}
CHAPTER "{chap}":
{L}"""


class Waiting(Exception):
    """The free AIs are used up for now: the plan so far is kept, and the studio carries on when they are back."""


def batches(chapters, most=17):
    """Neighbouring chapters together, about 17 lines at a time: four questions for a film instead of nine."""
    out = []
    for c in chapters:
        if out and len(out[-1][1]) + len(c["lines"]) <= most:
            out[-1] = (out[-1][0] + " / " + c["title"], out[-1][1] + c["lines"])
        else:
            out.append((c["title"], list(c["lines"])))
    return out


def direct(slug, assets, pics_dir, tall=False, ask=None, rounds=3, wait=False, mend=None):
    """wait=True (a real film): without a free AI it raises Waiting instead of making a plain film; a try-out goes on by rule."""
    if ask is None:
        from studio import ai

        def ask(q):
            r = ai.generate(q, want_json=True, strong=True, max_tokens=40000, temperature=.6)  # (the big models think first: 16,000 cut them off)
            print("[director] asked", ai.last_model)
            return r

        def mend(q):  # a few lines to put right: the model with the big allowance does that (29 Dec 2026: 7 of 15 of the day's good questions went on it)
            r = ai.generate(q, want_json=True, max_tokens=24000, temperature=.6)
            print("[director] mended by", ai.last_model)
            return r
    mend = mend or ask
    doc = D.load(slug)
    V = json.load(open(os.path.join(assets, "short.json" if tall else "voice.json")))
    from studio.doc_plan import every_word
    lines = doc["short"]["lines"] if tall else D.lines(doc)
    by = {x["id"]: x for x in lines}
    T = [every_word(t, by[t["id"]]["say"]) for t in V["lines"] if t["id"] in by]
    times = {t["id"]: ([[w, x] for w, x in t["words"]], (T[i + 1]["t0"] if i + 1 < len(T) else t["t1"] + 1.2) - t["t0"]) for i, t in enumerate(T)}
    pp = os.path.join(assets, "pages", "pages.json")
    pages = {k: v["url"] for k, v in (json.load(open(pp)) if os.path.exists(pp) else {}).items() if v.get("ok") and not v.get("blocked") and v.get("box")}
    boxes = {k: v for k, v in (json.load(open(pp)) if os.path.exists(pp) else {}).items()}
    finds = {(x.get(k) or {}).get("url"): x[k]["find"] for x in D.lines(doc) + doc["short"]["lines"] for k in ("show", "then") if (x.get(k) or {}).get("find")}
    pics = pictures(slug, pics_dir)
    rf = os.path.join(ROOT, "episodes", slug, "research.json")
    fx = D.facts_of(json.load(open(rf, encoding="utf-8"))) if os.path.exists(rf) else {}
    facts = {x["id"]: " ; ".join([doc["product"], doc["name"]] + [str(fx[f].get(k) or "") for f in x.get("facts", []) if f in fx for k in ("claim", "quote", "date", "page_date")]) for x in lines}
    d = os.path.join(ROOT, "episodes", slug, "reel")
    os.makedirs(d, exist_ok=True)
    past = [p for p in recent() if p.get("slug") != slug]
    if tall and os.path.exists(os.path.join(d, "plan.json")):  # the Short belongs to its film
        P = json.load(open(os.path.join(d, "plan.json")))
        idea, W, score = P.get("idea", ""), P["world"], {}
    else:
        idea, W, score = own_world(ask, doc, past)
    W = dict(W, idea=idea)
    plan, prev, used, ruled = {}, [], set(), []
    painted, own = None, {}
    if not tall:  # pictures ordered for certain lines (studio/board.py): those lines are decided
        from studio import board
        own = board.film_plan(slug, doc, pics_dir)
        print(f"[director] {len(own)} lines are shown as painted pictures", flush=True)
    if tall:  # its own pictures were painted for it (studio/board.py): they are cut to the voice, nothing is left to decide
        from studio import board
        painted = board.short_plan(slug, doc, pics_dir)
    parts = [] if painted else [("the whole Short", lines)] if tall else batches(doc["chapters"])
    pg = os.path.join(d, "short_progress.json" if tall else "plan_progress.json")  # (what is planned already survives a day without free AI)
    mark = {x["id"]: x["say"] for x in lines}
    done = json.load(open(pg, encoding="utf-8")) if os.path.exists(pg) else {}
    if done.get("said") != mark:
        done = dict(said=mark, world=W, idea=idea, score=score, got={})
    elif wait:
        W, idea, score = done["world"], done["idea"], done["score"]
    for title, ls in parts:
        got, extra = dict(done["got"].get(ls[0]["id"], {})), ""
        everything, ls = ls, [x for x in ls if x["id"] not in own]
        want, ready = list(ls), bool(got) or not ls
        for r in range(0 if ready else rounds):
            try:
                p = ((mend if r else ask)(prompt(doc, title, everything, times, W, prev[-3:], pics, pages, used, tall, facts, finds, own) + extra) or {}).get("lines") or {}
            except Exception as e:
                print(f"[director] {title}: no AI answer ({type(e).__name__} {str(e)[:90]})")
                if wait and type(e).__name__ == "AIUnavailable" and not got:
                    json.dump(done, open(pg, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
                    raise Waiting(str(e)[:300])
                break
            p = {**got, **{k: v for k, v in p.items() if k in {x["id"] for x in want}}} if r else p
            u = set(used)
            bad, last = check_part(p, ls, times, prev, pics, pages, u, facts)
            print(f"[director] {title}: round {r + 1}, {len(bad)} of {len(ls)} lines to correct", list(bad.items())[:3])
            got = p
            if not bad:
                break
            want = [x for x in ls if x["id"] in bad]
            extra = "\n\nYOUR LAST PLAN:\n" + json.dumps({"lines": p}, ensure_ascii=False)[:7000] + "\nCORRECT ONLY THESE LINES and return just them, in the same form:\n" + "\n".join(f"- {k}: " + "; ".join(v[:4]) for k, v in bad.items())
        if got and not ready:
            done["got"][everything[0]["id"]] = got
            json.dump(done, open(pg, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        for x in everything:  # what is still wrong is replaced by a plain, correct picture
            if x["id"] in own:
                plan[x["id"]], prev = own[x["id"]], prev + ["clip"]
                continue
            ws, dur = times[x["id"]]
            u = set(used)
            shots = got.get(x["id"])
            b, last = check_part({x["id"]: shots}, [x], times, prev or ["-"], pics, pages, u, facts) if shots is not None else ({x["id"]: 1}, prev)
            if b:
                keep = [s for s in (shots or []) if isinstance(s, dict) and s.get("do") in VOC and s["do"] not in prev[-1:] and not check_shot(json.loads(json.dumps(s)), x["say"], x["say"], ws, dur, pics, pages, facts[x["id"]])]
                shots = keep[:1] or by_rule(x, ws, dur, prev, pics, pages, used)
                if not keep:
                    ruled.append(x["id"])
                last = prev + [s["do"] for s in shots]
            for s in shots:
                q = s["a"].get("clip") or s["a"].get("still")
                if q:
                    used.add(q)
                if s["do"] == "page":
                    v = boxes[s["a"]["page"]]
                    here = lines.index(x)
                    s["a"].update(box=v["box"], rows=max(1, min(4, round(v["box"][3] / .034))), mark=bool(v.get("found")) and proves(finds.get(v["url"]), facts[x["id"]], facts[lines[min(here + 1, len(lines) - 1)]["id"]]))
            plan[x["id"]], prev = shots, last
    if painted and len(painted) == len(lines):
        plan, ruled = painted, []
    if wait and len(ruled) > .3 * len(lines):
        os.remove(pg)
        raise SystemExit(f"[director] {len(ruled)} of {len(lines)} lines could only be planned by rule: too plain to show")
    if os.path.exists(pg):
        os.remove(pg)
    out = dict(said=D.key([x["say"] for x in lines]), idea=idea, by="rules" if len(ruled) == len(lines) else "ai", ruled=ruled, world={k: v for k, v in W.items() if k != "idea"}, score={c["id"]: score.get(c["id"]) if score.get(c["id"]) in ("low", "lift", "reckon") else c.get("mood", "lift") for c in doc["chapters"]}, lines=plan)
    json.dump(out, open(os.path.join(d, "short_plan.json" if tall else "plan.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    n = collections.Counter(s["do"] for v in plan.values() for s in v)
    print(f"[director] {len(plan)} lines, {sum(n.values())} pictures of {len(n)} kinds; {len(ruled)} lines planned by rule {ruled}\n[director] idea: {idea}\n[director] {dict(n)}")
    return out


def unproven(slug, tall=False):
    """Every figure any plan puts on screen, whoever wrote the plan, that is neither spoken in its line nor in that line's sources."""
    doc = D.load(slug)
    P = json.load(open(os.path.join(ROOT, "episodes", slug, "reel", "short_plan.json" if tall else "plan.json"), encoding="utf-8"))
    rf = os.path.join(ROOT, "episodes", slug, "research.json")
    fx = D.facts_of(json.load(open(rf, encoding="utf-8"))) if os.path.exists(rf) else {}
    L, out = doc["short"]["lines"] if tall else D.lines(doc), []
    for i, x in enumerate(L):
        near = L[i:i + 1 + sum(1 for y in L[i + 1:i + 2] if not P["lines"].get(y["id"]))]  # (a picture that goes on through the next line)
        src = " ; ".join([doc["product"], doc["name"]] + [str(fx[f].get(k) or "") for y in near for f in y.get("facts", []) if f in fx for k in ("claim", "quote", "date", "page_date", "url")])
        have = {0.} | shown_numbers(src) | set().union(*(spoken_numbers(y["say"]) for y in L[:i] + near))  # (or already told earlier in the film)
        for s in P["lines"].get(x["id"], []):
            a = s.get("a", {})
            seen = [a.get(k) for k in ("text", "sub", "label", "over", "under", "stamp", "in", "out", "plan", "real", "planLabel", "realLabel", "totalLabel", "partLabel", "big", "v", "head", "left", "right", "total", "who", "where")]
            seen += [y.get(k) for y in a.get("items", []) if isinstance(y, dict) for k in ("s", "k", "v", "got", "job", "who")]
            seen += [f"{a['n']:.0f}"] if s["do"] in ("number", "crowd") else []
            for v in seen:
                for n in shown_numbers(v) if v not in (None, "") else []:
                    if not any(abs(n - h) <= .021 * max(n, h) for h in have):
                        out.append(f"{x['id']}: \"{v}\"")
    return sorted(set(out))


def apart(title, words):
    """Number of the thumbnail that repeats least of the title: the two are read together, so each should add something."""
    w = lambda t: set(re.findall(r"[a-z0-9']+", str(t).lower())) - {"the", "a", "an", "of", "for", "to", "in", "on", "and", "it", "he", "she", "his", "her"}  # noqa: E731
    return 1 + min(range(len(words)), key=lambda i: (len(w(words[i]) & w(title)) / max(1, len(w(words[i]))), i))


def said(slug, tall=False):
    doc = D.load(slug)
    return D.key([x["say"] for x in (doc["short"]["lines"] if tall else D.lines(doc))])


def fits(slug, tall=False):
    """Is there a plan made for exactly the words that are spoken now? Then a new thumbnail or title never changes a film the owner liked."""
    p = os.path.join(ROOT, "episodes", slug, "reel", "short_plan.json" if tall else "plan.json")
    return os.path.exists(p) and json.load(open(p, encoding="utf-8")).get("said") == said(slug, tall)


def remember(slug):
    d = os.path.join(ROOT, "episodes", slug, "reel")
    P = json.load(open(os.path.join(d, "plan.json" if os.path.exists(os.path.join(d, "plan.json")) else "short_plan.json")))
    w = [x for x in recent() if x.get("slug") != slug] + [dict({k: P["world"].get(k) for k in ("accent", "ground", "texture", "motif", "radius")}, slug=slug, idea=P.get("idea", ""))]
    json.dump(w[-12:], open(WORLDS, "w"), indent=1, ensure_ascii=False)


def pictures(slug, d):
    """What there is to show of human moments: moving scenes and stills of this film, licensed clips. {id: {kind, what}}"""
    out = {}
    jf = os.path.join(ROOT, "episodes", slug, "jobs.json")
    what = {j["id"]: j.get("what", "") for j in (json.load(open(jf)).get("jobs", []) if os.path.exists(jf) else []) if not j.get("tall") and not j.get("thumb") and not j.get("film")}
    lic = os.path.join(d or "", "clips", "licences.json")
    for k, v in (json.load(open(lic)) if os.path.exists(lic) else {}).items():
        if os.path.exists(os.path.join(d, "clips", k + ".mp4")):
            out[k] = dict(kind="clip", what=v.get("what") or v.get("title") or "licensed footage")
    for i, w in what.items():
        if os.path.exists(os.path.join(d or "", "moves", i + ".mp4")):
            out[i] = dict(kind="clip", what=w + " (moves)")
        elif os.path.exists(os.path.join(d or "", "scenes", i + ".png")):
            out[i] = dict(kind="still", what=w)
    return out


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    direct(a[0], a[1], a[2], "--short" in sys.argv)
    if "--short" not in sys.argv:
        remember(a[0])
