"""The documentary format ("One place, one light", identity/README.md): what a film is made of, and the checks on it.

episodes/<slug>/doc.json is the whole film in words: chapters of narrated lines, each with what the viewer sees.
    {"slug", "name", "product", "product_url", "title", "question", "promise", "recap": [..],
     "founder": "how the unnamed stand-in looks", "home": "https://... (shown on the laptop)",
     "chapters": [{"id": "A", "title", "time": dawn|morning|evening, "mood": low|lift|reckon, "lines": [LINE]}],
     "short": {"hook", "lines": [LINE]}, "thumbs": [{"words", "show"}]}
    A Short of its own has "format": "short", no chapters and no thumbs (YouTube takes a Short's cover from the video).
LINE: {"id": "A01", "say", "act": "how to say it", "facts": ["C012"], "show": SHOW, "then": SHOW?, "words": "on screen"?, "time"?}
SHOW (what is seen; everything happens in the one room or in rooms that share its light):
    {"do": "scene", "who": "founder|<anyone>|nobody", "what", "where": "desk|<place>", "move": "what moves"}   AI-made; never labelled on screen
    {"do": "people", "n": 3}                    that many paper people on the desk
    {"do": "crowd", "n": 10000, "each": 20}     n/each figures
    {"do": "money", "n": 80, "take": 25}        counted coins; "take" of them slide away. "each": what one coin is
    {"do": "lost"}                              coins roll off the desk
    {"do": "bars", "unit": "$10 million", "items": [{"v": 100, "label": "March 2026", "show": "$100M"}]}
    {"do": "card", "text": "18 June 2025", "sub": "..."}
    {"do": "page", "url": "https://...", "find": "words on the page"}   the real page, on the laptop
    {"do": "desk"}                              the empty room
"loose": true on a picture = it illustrates an idea and counts nothing (its note says so).
"""
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from studio import looks  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FPS = 24
DOS = ("scene", "people", "crowd", "money", "lost", "bars", "card", "page", "desk")
TIMES = ("dawn", "morning", "evening")
MOODS = ("low", "lift", "reckon")
MIN_S, MAX_S = 2.4, 7.2
# (owner, 26 Dec 2026: the story decides the length of a film, there is no target and no minimum. Only what the machines can make in one go
# is a limit: about 40 minutes. A Short is always under 60 seconds: 140 words are about 55 s of our narrator, and the recording itself is measured.)
MOST_WORDS = 7000
SHORT_WORDS = (25, 140)
SHORT_MAX_S = 59.5


def is_short(doc):
    """A Short made for its own sake, without a film (doc.json "format": "short", no chapters)."""
    return doc.get("format") == "short"


_ONES = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
                                    "fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * i for i, w in enumerate("x x twenty thirty forty fifty sixty seventy eighty ninety".split()) if w != "x"}
_BIG = {"hundred": 100, "thousand": 1000, "million": 10 ** 6, "billion": 10 ** 9, "trillion": 10 ** 12}
_NUM = r"(?:(?:" + "|".join([*_ONES, *_TENS, "hundred"]) + r")(?:[ -]+(?:and[ -]+)?(?:" + "|".join([*_ONES, *_TENS, "hundred"]) + r"))*|\d[\d,]*)"
_UNIT = r"(?:[ -]+(thousand|million|billion|trillion))?"


def _plain(words):
    """"one hundred fifty" -> 150.0"""
    v = 0
    for w in re.findall(r"[a-z]+|\d[\d,]*", words.lower()):
        v = float(w.replace(",", "")) if w[0].isdigit() else v * 100 if w == "hundred" and v else v + _ONES.get(w, _TENS.get(w, 100 if w == "hundred" else 0))
    return v


def _decimals(text):
    """"six point six billion" -> "6.6 billion", "seven and a half billion" -> "7.5 billion". Until 31 Dec 2026 the first was read as 6 billion and the second as
    nothing: true lines were sent back up to three times and then struck out, and no decimal figure was ever checked."""
    def point(m):
        tail = "".join(str(_ONES[w]) if w in _ONES else str(_TENS[w])[0] if w in _TENS else w for w in re.findall(r"[a-z]+|\d+", m[2].lower().replace("oh", "zero")))
        return f"{int(_plain(m[1]))}.{tail}" + (f" {m[3]}" if m[3] else "")

    def part(m):
        v = _plain(m[1]) + {"half": .5, "quarter": .25, "quarters": .75}[m[2].lower()]
        return f"{v:g}" + (f" {m[3]}" if m[3] else "")
    digit = r"(?:" + "|".join([*_ONES, *_TENS, "oh"]) + r"|\d+)"
    text = re.sub(rf"\b({_NUM})[ -]point[ -]({digit}(?:[ -]{digit})*)\b{_UNIT}", point, text, flags=re.I)
    text = re.sub(rf"\b({_NUM})[ -]and[ -](?:a[ -]|three[ -])(half|quarter|quarters)\b{_UNIT}", part, text, flags=re.I)
    return re.sub(r"\b(a|one)[ -](million|billion|trillion)[ -]and[ -]a[ -](half|quarter)\b", lambda m: ("1.5 " if m[3].lower() == "half" else "1.25 ") + m[2], text, flags=re.I)


def load(slug):
    return json.load(open(os.path.join(ROOT, "episodes", slug, "doc.json"), encoding="utf-8"))


def save(slug, name, data, root=None):
    p = os.path.join(root or ROOT, "episodes", slug, name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(data, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)


def digits(text):
    """Spoken numbers as figures: "a hundred and eighty-nine thousand dollars" -> "189000 dollars"."""
    text = re.sub(r"\btwenty[ -]twenty(?:[ -](one|two|three|four|five|six|seven|eight|nine))?\b",
                  lambda m: str(2020 + (_ONES[m.group(1).lower()] if m.group(1) else 0)), str(text or ""), flags=re.I)
    # the other years: "twenty sixteen" was read as 20 + 16 = 36, so every line with a year from 2010 to 2019 looked like a false figure
    # and was struck out of the studio's own scripts (found 26 Dec 2026)
    text = re.sub(r"\b(nineteen|twenty)[ -]twenties\b", "the decade", text, flags=re.I)
    text = re.sub(r"\btwenty[ -](ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen)\b", lambda m: str(2000 + _ONES.get(m.group(1).lower(), 10)), text, flags=re.I)
    text = re.sub(r"\b(nineteen|twenty)[ -](thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[ -](one|two|three|four|five|six|seven|eight|nine))?\b",
                  lambda m: str((1900 if m.group(1).lower() == "nineteen" else 2000) + _TENS[m.group(2).lower()] + (_ONES[m.group(3).lower()] if m.group(3) else 0)), text, flags=re.I)
    text = re.sub(r"\b(?:a )?quarter of a (million|billion)", lambda m: {"million": "250 thousand", "billion": "250 million"}[m.group(1).lower()], text, flags=re.I)
    text = re.sub(r"\bhalf a (million|billion)", lambda m: {"million": "500 thousand", "billion": "500 million"}[m.group(1).lower()], text, flags=re.I)
    text = _decimals(re.sub(r"\b(half|(?:a )?quarter) (?:of )?a trillion\b", lambda m: "500 billion" if m[1].lower() == "half" else "250 billion", text, flags=re.I))
    out, cur, tot, on = [], 0, 0, False
    toks = re.findall(r"[A-Za-z]+|\d[\d,]*(?:\.\d+)?|[^\sA-Za-z\d]+|\s+", text.replace("-", " "))

    def flush():
        nonlocal cur, tot, on
        if on:
            v = tot + cur
            out.append(f"{v:g}" if v < 10 ** 6 else str(int(v)))
            out.append(" ")
        cur, tot, on = 0, 0, False
    i = 0
    while i < len(toks):
        t = toks[i]
        w = t.lower()
        nxt = next((x.lower() for x in toks[i + 1:] if x.strip()), "")
        if w in _ONES or w in _TENS:
            cur, on = cur + _ONES.get(w, _TENS.get(w, 0)), True
        elif w == "a" and nxt in ("hundred", "thousand", "million", "billion", "trillion"):
            cur, on = 1, True
        elif w in _BIG and on:
            if w == "hundred":
                cur = (cur or 1) * 100
            else:
                tot, cur = tot + (cur or 1) * _BIG[w], 0
        elif w == "and" and on and nxt in {**_ONES, **_TENS} and toks[i - 2:i - 1] and toks[i - 2].lower() in _BIG:
            pass
        elif re.fullmatch(r"\d[\d,]*(?:\.\d+)?", t) and nxt in ("thousand", "million", "billion", "trillion"):
            flush()
            v = float(t.replace(",", "")) * _BIG[nxt]
            out.append(f"{v:g}" if v < 10 ** 6 else str(int(v)))
            j = i + 1
            while toks[j].lower() != nxt:
                j += 1
            i = j
        elif t.isspace():
            if not on:
                out.append(t)
        else:
            flush()
            out.append(t)
        i += 1
    flush()
    return re.sub(r"\s+", " ", "".join(out)).strip()


def false_money(words, lines):
    """Sums of money in a few big words (title, thumbnail) that no spoken line gives as money. "50,000 users" once became "$50,000 DRAIN" on a thumbnail (30 Dec 2026)."""
    out = []
    for m in re.finditer(r"[$€£]\s?\d[\d,.]*\s?(?:k|m|bn|b|tn|t|thousand|million|billion|trillion)?(?![a-z])", str(words), re.I):
        v = numbers(m[0])
        if not any(v <= numbers(x) and re.search(r"dollar|[$€£]|\beuros?\b|\bpounds?\b|\bcents?\b", x, re.I) for x in lines):
            out.append(m[0].strip())
    return out


def numbers(text):
    """Every number that makes a claim (small bare counts under 13 and years are left alone), as plain values."""
    out = set()
    d = digits(text)
    for cur, n, mult in re.findall(r"([$€£]?)\s?(\d[\d,]*(?:\.\d+)?)\s?(k|m|bn|b|tn|t|thousand|million|billion|trillion)?\b", d, re.I):
        v = float(n.replace(",", "").rstrip(".") or 0) * {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "b": 1e9, "bn": 1e9,
                                                          "billion": 1e9, "tn": 1e12, "t": 1e12, "trillion": 1e12}.get(mult.lower(), 1)
        if not cur and not mult and (v <= 12 or 1900 <= v <= 2100):
            continue
        out.add(round(v, 2))
    return out


def lines(doc):
    return [ln for ch in doc.get("chapters") or [] for ln in ch["lines"]]


def facts_of(research):
    return {c["id"]: c for c in research.get("claims", [])}


def _near(v, have):
    return any(abs(v - h) <= .05 * max(v, h) for h in have)  # ("about five thousand" for 5,338 is how people talk)


OVER = re.compile(r"\b(over|more than|above|past|topped|at least|upwards of|beyond)\b", re.I)
ROUND = re.compile(r"\b(about|roughly|around|some|near|nearly|almost|just under|close to|or so)\b", re.I)


def years_of(cited):
    import datetime
    return {int(y) for c in cited for y in re.findall(r"\b(?:19|20)\d\d\b", f"{c['claim']} {c.get('quote', '')} {c.get('date', '')}")} | {datetime.date.today().year}


def figure_ok(v, say, have, years=()):
    """May this spoken figure stand, given the figures of its facts? Besides the same figure: honest rounding ("nearly four billion" for 3.7, "over ten billion" for 10.59),
    a range or a second figure that shares the unit ("fifty to sixty billion", "fifty billion in, forty-five out"), the difference of two figures, and the years
    between two dates. (1 Jan 2027: such lines were sent back up to three times each and ate the day's free questions. The source check still reads every line.)"""
    if _near(v, have):
        return True
    if OVER.search(say) and any(v < h <= 1.25 * v for h in have):
        return True
    if ROUND.search(say) and any(abs(v - h) <= .12 * h for h in have):
        return True
    if v < 1000:
        units = [u for u, w in ((1e3, "thousand"), (1e6, "million"), (1e9, "billion"), (1e12, "trillion")) if w in say.lower()]
        if any(_near(v * u, have) for u in units or ((1e9, 1e6) if not re.search(r"percent|%", say) else ())):
            return True
        if re.search(r"\byears?\b", say, re.I) and any(abs(abs(a - b) - v) <= 1 for a in years for b in years):
            return True
    big = sorted(h for h in have if h >= 1000)
    return any(abs((b - a) - v) <= .03 * v for a in big for b in big if b > a)


BANNED = re.compile(
    r"testament to|pivotal|\bdelve|tapestry|\blandscape\b|\brealm\b|\bembark|game[- ]changer|revolutioni[sz]|\bunlock|\bharness|"
    r"skyrocket|seamless|cutting[- ]edge|supercharge|little did (he|she|they) know|everything changed|rest is history|buckle up|"
    r"dive in|fast[- ]paced world|ever[- ]evolving|at the end of the day|only time will tell|one thing is clear|\bmoreover\b|"
    r"\bnotably\b|without further ado|stay tuned|in this video|not just .{2,40}(but|it'?s)", re.I)
ADVICE = re.compile(r"\bsteal\b|copy this|get rich|passive income|guaranteed? (?:you|to work|success|results?|income|money|returns?)|quit your job|you can do (it|this) too|"
                    r"\byou should\b|here'?s how you|follow these", re.I)


def check_show(s, where, errs):
    if not isinstance(s, dict) or s.get("do") not in DOS:
        errs.append(f"{where}: unknown picture {str(s)[:60]}")
        return
    d = s["do"]
    if d == "scene" and len(str(s.get("what", ""))) < 12:
        errs.append(f"{where}: the scene doesn't say what is seen")
    if d == "people" and not 1 <= int(s.get("n") or 0) <= 40:
        errs.append(f"{where}: 'people' needs n from 1 to 40 (more: use crowd)")
    if d == "crowd" and not 20 <= int(s.get("n") or 0) / max(1, int(s.get("each") or 1)) <= 500:
        errs.append(f"{where}: a crowd shows 20 to 500 figures; set 'each' (people per figure)")
    if d == "money" and not (1 <= int(s.get("n") or 0) <= 120 and (s.get("each") or s.get("loose"))):
        errs.append(f"{where}: 'money' needs n (1 to 120 coins) and each (what one coin is worth)")
    if d == "bars" and not (2 <= len(s.get("items") or []) <= 6 and s.get("unit") and all(
            isinstance(i.get("v"), (int, float)) and i.get("show") and i.get("label") for i in s["items"])):
        errs.append(f"{where}: 'bars' needs a unit and 2 to 6 items with v, label and show")
    if d == "card" and not 1 <= len(str(s.get("text", "")).replace("|", " ").split()) <= 6:
        errs.append(f"{where}: a card holds 1 to 6 words")
    if d == "page" and not str(s.get("url", "")).startswith("https://"):
        errs.append(f"{where}: a page needs its https address")


def shown_text(s):
    """Everything a picture says in figures."""
    if s.get("do") == "bars":
        return " ".join(f"{i['show']} {i['label']}" for i in s.get("items") or [])
    if s.get("do") == "card":
        return f"{s.get('text', '')} {s.get('sub', '')}"
    if s.get("do") in ("crowd", "people") and not s.get("loose"):
        return f"{s.get('n', '')} people"
    return ""


def check(doc, research=None):
    """Plain-language problems with a film's script and pictures. Empty = it can be made."""
    errs = [f"missing '{k}'" for k in ("slug", "name", "title", "founder", "home", "short") + (() if is_short(doc) else ("chapters", "thumbs")) if not doc.get(k)]
    if errs:
        return errs
    if doc.get("look") and doc["look"] not in looks.LOOKS:
        errs.append(f"unknown look '{doc['look']}'")
    fx = facts_of(research) if research else None
    ids, n_scene, run = set(), 0, 0
    parts = [(c.get("title", "?"), c["lines"], False) for c in doc.get("chapters") or []] + [("Short", doc["short"].get("lines") or [], True)]
    for title, lns, short in parts:
        for ln in lns:
            i = ln.get("id", "?")
            say = ln.get("say", "")
            if i in ids:
                errs.append(f"{i}: used twice")
            ids.add(i)
            nw = len(say.split())
            if not 2 <= nw <= 34:
                errs.append(f"{i}: {nw} words in one line (2 to 34)")
            if BANNED.search(say):
                errs.append(f"{i}: worn-out phrase '{BANNED.search(say).group(0)}'")
            if ADVICE.search(say):
                errs.append(f"{i}: sounds like advice ('{ADVICE.search(say).group(0)}')")
            if ln.get("quote") and (ln.get("show") or {}).get("do") == "scene" and (ln["show"].get("who") or "nobody") != "nobody":
                errs.append(f"{i}: a real person's exact words can't stand over a picture of someone else; use the desk, a page or a scene with nobody in it")
            for k in ("show", "then"):
                if k == "show" or ln.get(k):
                    check_show(ln.get(k), f"{i} {k}", errs)
            if ln.get("words") and len(ln["words"].replace("|", " ").split()) > 7:
                errs.append(f"{i}: more than 7 words on screen")
            if fx is not None:
                cited = [fx[f] for f in ln.get("facts") or [] if f in fx]
                have = set().union(*[numbers(f"{c['claim']} {c.get('quote', '')} {c.get('date', '')}") for c in cited]) if cited else set()
                years = years_of(cited)
                shows = " ".join(shown_text(ln.get(k) or {}) for k in ("show", "then"))
                for v in numbers(say) | numbers(ln.get("words", "")) | numbers(shows):
                    if not figure_ok(v, say, have, years):
                        errs.append(f"{i}: the number {v:g} is not in its facts")
            if not short:
                run = run + 1 if (ln.get("show") or {}).get("do") == "scene" else 0
                n_scene += (ln.get("show") or {}).get("do") == "scene"
                if run > 4:
                    errs.append(f"{i}: more than 4 AI scenes in a row; show a real page, people, money or a card")
                    run = 0
    st = sum(len(x["say"].split()) for x in doc["short"].get("lines") or [])
    if not SHORT_WORDS[0] <= st <= SHORT_WORDS[1]:
        errs.append(f"the Short has {st} words ({SHORT_WORDS[0]} to {SHORT_WORDS[1]}: it must stay under 60 seconds)")
    if is_short(doc):
        return errs
    total = sum(len(x["say"].split()) for x in lines(doc))
    if total > MOST_WORDS:
        errs.append(f"{total} words of narration: more than one film can be made of ({MOST_WORDS})")
    if len(doc["chapters"]) < 2:
        errs.append("fewer than 2 chapters: that is a Short, not a film")
    for c in doc["chapters"]:
        if c.get("time") not in TIMES or c.get("mood") not in MOODS:
            errs.append(f"chapter {c.get('id')}: time must be {'/'.join(TIMES)} and mood {'/'.join(MOODS)}")
    if not any((ln.get(k) or {}).get("do") == "page" for ln in lines(doc) for k in ("show", "then")):
        errs.append("no real page is shown anywhere: a documentary needs real evidence")
    if not 2 <= len(doc["thumbs"]) <= 4:
        errs.append("2 to 4 thumbnail ideas are needed")
    for k, t in enumerate(doc["thumbs"], 1):
        check_show(t.get("show"), f"thumbnail {k}", errs)
        if not 1 <= len(str(t.get("words", "")).replace("|", " ").split()) <= 5:
            errs.append(f"thumbnail {k}: 1 to 5 words")
    return errs


# ------------------------------------------------------------------------------------------ words -> pictures
LIGHT = {"dawn": "Blue early dawn before sunrise, cool window light from the left, one small warm desk lamp is on.",
         "morning": "Bright soft morning, clear window daylight from the left.",
         "evening": "Early evening, last amber light outside the window on the left, warm lamp on, long soft shadows."}
PHOTO = (" Candid editorial photograph, 35mm look, real skin and fabric texture, unposed, true-to-life colour, slightly muted, "
         "shallow depth of field. Screens show no readable text. No logos, no captions, no letters.")
DESK = {"people": "fifteen", "crowd": "crowd", "money": "money", "lost": "ads", "bars": "bars", "card": "card", "page": "page", "desk": "desk"}


def prompt(s, time, founder, close=False, look=None):
    look = look or looks.LOOKS[looks.OLD]
    who = str(s.get("who") or "nobody")
    subj = {"founder": f"{founder}, seen from behind or in profile, face turned away and not clearly visible. ", "nobody": "No people. "}.get(
        who, f"{who}. ")
    where = str(s.get("where") or "desk")
    place = look["room"] if where == "desk" else f"Place: {where}. {look['elsewhere']}"
    lead = "Close-up detail of hands and objects, very shallow focus, no face in the picture: " if close else ""
    return f"{LIGHT[time]} {lead}{subj}{s['what'].rstrip('.')}. {place}{PHOTO}"


def key(d):
    return hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()[:10]


def job(s, time, dur, doc, tall=False, close=False, still=False, seed=0, at=None):
    """One picture as a job for the GPU: {"id", "type": scene|desk, ...}. The same job always gets the same id, so nothing
    is ever made twice (a second version of the same scene has another seed)."""
    if s["do"] == "scene":
        j = dict(type="scene", prompt=prompt(s, time, doc["founder"], close, looks.get(doc)), tall=tall, motion=str(s.get("move") or ""), seed=seed)
        return dict(j, id="s" + key({k: j[k] for k in ("prompt", "tall", "seed")}), what=s["what"], who=s.get("who") or "nobody", close=close)
    p = {}
    n = round(dur * FPS)
    if s["do"] == "people":
        p = {"n": int(s["n"])}
    elif s["do"] == "crowd":
        p = {"n": max(1, round(int(s["n"]) / int(s.get("each") or 1)))}
    elif s["do"] == "money":
        p = {"n": int(s["n"]), "take": int(s.get("take") or 0)}
    elif s["do"] == "bars":
        p = {"items": [{k: i[k] for k in ("v", "label", "show")} for i in s["items"]], "unit": bar_unit(s)}
    elif s["do"] == "card":
        p = {"text": s["text"], "sub": s.get("sub", "")}
    elif s["do"] == "page":
        p = {"page": key({"u": s["url"], "f": s.get("find", "")})}
    if at is not None and s["do"] in ("crowd", "lost", "money"):
        p["at"] = round(min(.8, max(.12, at)), 2)
    if looks.numbers(doc):  # (the first look adds nothing, so its pictures keep their names)
        p["look"] = looks.numbers(doc)
    j = dict(type="desk", shot=DESK[s["do"]], time=time, len=n, params=p, tall=tall, still=still)
    return dict(j, id="d" + key(j))


def plate_job(doc):
    """The film's own empty room, painted once: it stands out of focus behind the 3D desk. None for the first look (it has a photo)."""
    if not looks.numbers(doc):
        return None
    s = dict(do="scene", who="nobody", where="desk", what="the empty room seen straight on from the desk, the window on the left half, the plain wall on the right half, nothing in front")
    return dict(job(s, "morning", 3, doc), plate=True)


def bar_unit(s):
    """What one coin stands for, as a plain number in the items' own unit ("$10 million" with items in millions -> 10)."""
    top = max(i["v"] for i in s["items"])
    m = re.search(r"\d[\d,.]*", str(s.get("unit")))
    u = float(m.group(0).replace(",", "")) if m else 0
    return u if u and 4 <= top / u <= 26 else top / 22


SITES = {"techcrunch.com": "TechCrunch", "ceoinsider.io": "interview with CEO Insider", "globes.co.il": "Globes", "calcalistech.com": "CTech",
         "lennysnewsletter.com": "Lenny's Podcast", "indiehackers.com": "Indie Hackers", "starterstory.com": "Starter Story",
         "youtube.com": "his own interview", "x.com": "his own posts", "twitter.com": "his own posts", "linkedin.com": "his own posts",
         "fool.com": "Wix earnings call", "finance.yahoo.com": "Wix results", "news.ycombinator.com": "Hacker News"}
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def source_note(facts):
    """"Source: TechCrunch, Jun 2025" for the first fact that carries a source."""
    for c in facts:
        host = re.sub(r"^(www|en|m)\.", "", (re.match(r"https?://([^/]+)", c.get("url") or "") or [None, ""])[1])
        if not host:
            continue
        name = c.get("source_name") or next((v for k, v in SITES.items() if host.endswith(k)), host)
        d = str(c.get("page_date") or c.get("date") or "")
        when = f", {MONTHS[int(d[5:7]) - 1]} {d[:4]}" if re.match(r"20\d\d-\d\d", d) and 1 <= int(d[5:7]) <= 12 else (f", {d[:4]}" if re.match(r"20\d\d", d) else "")
        return f"Source: {name}{when}"
    return ""


def note_for(ln, fx):
    """The small line under a picture: what the objects stand for, then where the figure comes from."""
    if ln.get("note"):
        return ln["note"]
    s = ln.get("show") or {}
    if s.get("loose"):
        return ""  # (nothing is counted: nothing to explain)
    bits = []
    if s.get("do") == "crowd" and int(s.get("each") or 1) > 1:
        bits.append(f"1 figure = {int(s['each']):,} people.")
    if s.get("do") in ("money", "lost", "bars") and (s.get("each") or s.get("unit")):
        bits.append(f"1 coin = {s.get('each') or s.get('unit')}.")
    src = source_note([fx[f] for f in ln.get("facts") or [] if f in fx])
    if src and (bits or numbers(ln["say"]) or s.get("do") in ("bars", "people") or ln.get("quote")):
        bits.append(src)
    return " ".join(bits)


# ------------------------------------------------------------------------------------------ for the rest of the studio
def storyboard(doc, recipe=None):
    """The same film in the shape the website, the uploader and the learners read (episodes/<slug>/storyboard.json)."""
    rows = [{"id": ln["id"], "spk": "narr", "text": ln["say"], "facts": ln.get("facts") or []} for ln in lines(doc)]
    beats = [{"chapter": [n, c["title"]], "lines": [x["id"] for x in c["lines"]], "shots": [], "mood": c["mood"]}
             for n, c in enumerate(doc.get("chapters") or [], 1)]
    fic = "Scenes with people are illustrations and never show the real people."
    return {"slug": doc["slug"], "title": doc["title"], "film": doc["slug"], "subject": f"{doc['name']} / {doc['product']}", "kind": "doc_short" if is_short(doc) else "long",
            "style": "documentary", "recipe": recipe or {"structure": str(doc.get("approach") or "documentary")[:60], "voice_of_story": "narrator", "look": "one_place_one_light",
                                                          "chapter_style": "statement", "music": "one_score"},
            "chars": {"narr": {"name": "Narrator", "cast": False}}, "shots": {}, "lines": rows, "beats": beats, "promise": doc.get("promise", ""),
            "main_question": doc.get("question", ""), "label": "Real story, public sources", "recap": doc.get("recap") or [],
            "disclaimer": f"{fic} Figures are as reported on the date shown. Not financial advice.", "sources": doc.get("sources") or [], **{k: doc[k] for k in ("open", "about", "tags", "hashtags") if doc.get(k)},
            "trailer": None, "short": {"hook": doc["short"].get("hook", ""), "lines": doc["short"].get("lines") or []},
            "playbook_rules": doc.get("playbook_rules") or [], "owner_notes": doc.get("owner_notes") or {},
            **({"thumbnail_pick": doc["thumbnail_pick"]} if doc.get("thumbnail_pick") else {})}


def reseed(slug, ids, root=None):
    """Other versions of these pictures: the same scene, painted again from another start. Returns how many changed."""
    cut, jobs = (json.load(open(os.path.join(root or ROOT, "episodes", slug, f), encoding="utf-8")) for f in ("cut.json", "jobs.json"))
    new = {}
    for j in jobs["jobs"]:
        if j["id"] in ids and j["type"] == "scene":
            old, j["seed"] = j["id"], j.get("seed", 0) + 7
            j["id"] = new[old] = "s" + key({k: j[k] for k in ("prompt", "tall", "seed")})
    for part in (cut["film"]["shots"], cut["short"]["shots"], cut["thumbs"]):
        for s in part:
            s["job"] = new.get(s["job"], s["job"])
    save(slug, "cut.json", cut, root)
    save(slug, "jobs.json", jobs, root)
    return len(new)


def script_text(doc):
    out = [f"# {doc['title']}", ""]
    for n, c in enumerate(doc.get("chapters") or [], 1):
        out += [f"## {n}. {c['title']}", ""] + [f"{ln['say']}  " for ln in c["lines"]] + [""]
    return "\n".join(out + ["## The Short", ""] + [f"{ln['say']}  " for ln in doc["short"]["lines"]])


if __name__ == "__main__":
    import sys
    d = load(sys.argv[1])
    rp = os.path.join(ROOT, "episodes", sys.argv[1], "research.json")
    bad = check(d, json.load(open(rp)) if os.path.exists(rp) else None)
    said = lines(d) or d["short"]["lines"]
    print("\n".join(bad) or f"OK: {sum(len(x['say'].split()) for x in said)} words, {len(said)} lines")
    sys.exit(bool(bad))
