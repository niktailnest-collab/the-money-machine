"""The writer of documentary films (studio/doc.py): from a researched story to a narrated script with a picture for every line.

python studio/doc_write.py <slug> [owner's note] [parts]      parts: film,short,thumb,title,desc,all (only those are written again)
Order: outline -> chapters one by one -> a different AI judges the whole script -> the weak chapters again -> Short, title, thumbnails.
Everything is saved in episodes/<slug>/doc_progress.json after each step, so a run that ends (free allowance used up) goes on later.
Leaves doc.json, storyboard.json (the copy the website, uploader and learners read), script.md and doc_log.json {"problems", "judge"}.
"""
import datetime
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai  # noqa: E402
from studio import audit  # noqa: E402
from studio import doc as D  # noqa: E402
from studio import looks  # noqa: E402

EX = os.path.join(ROOT, "studio", "examples", "doc_example.json")
CHAPTERS = (6, 9)

HOUSE = """HOW IT SOUNDS
- One narrator telling a friend a true story about one real person. Short spoken sentences, uneven length, plain words a 15-year-old knows. Contractions. Dry humour where the story has it.
- Story first: what the person wanted, tried, got wrong, noticed, decided. A figure only when it changes the story. Never a list of facts.
- Every chapter turns something: it starts with a want or a problem and ends somewhere new, with a reason to stay for the next one.
- Be exact about HOW: what they did, in which order, with which tools, for how long, what it cost, what broke.
- Honest: failures, costs and doubts are in. No praise, no lesson, no advice to viewers, no "you can do it too", no verdict on whether they did right.
- Never describe the picture or the room: no desk, lamp, window, light, camera, screen glow, "he smiles", "night falls". The viewer sees it; you tell what happened.
- Only what the facts say. No invented tweets, objects, habits, thoughts or feelings. A line without a fact is a short link of at most 12 words ("And then it got worse.").
- Round figures as people do when they talk: "about five thousand dollars a month", not "five thousand three hundred and thirty-eight". At most one figure per line, at most four in a chapter.
- Numbers are written the way they are spoken ("eighty million dollars", "twenty twenty-five"). Money and users always with their date somewhere near.
- An old figure is told as the past ("in March twenty twenty-six it was..."), never as if it were today.
- Explain any technical word in the same breath, in everyday language. Never two technical words in one sentence.
- One line of explanation is worth more than three figures: what was the leak, how did he find it, what exactly did he change?
- Forbidden: relentless, iteration, engine, traction, seamless, treadmill, safety net, game-changer, journey, unlock, harness, landscape, delve, revolution, "little did he know", "everything changed", "it's not just X, it's Y", questions to the viewer about their own life."""

SHOWS = """WHAT IS ON SCREEN ("show", and "then" for a second picture when a line has more than 16 words)
Everything happens in one room with one oak desk under a window, or in rooms that share its light.
 {"do":"scene","who":"founder"|"nobody"|"<short description of other people>","what":"one concrete visible action or object","where":"desk"|"<present-day place>","move":"what moves in it"}
     An AI-made photograph. "founder" is an unnamed stand-in seen from behind or the side, never his face. No screens with text, no logos, no famous people. Use it for private moments nobody filmed.
 {"do":"people","n":3}                       that many little paper people on the desk (1 to 40): users, employees, friends, counted
 {"do":"crowd","n":10000,"each":20}          many: n divided by each must be between 20 and 500
 {"do":"money","n":80,"each":"$1 million","take":25}   counted orange coins (1 to 120); "take" of them slide away (costs, shares). Only for sums in the line's facts
 {"do":"lost"}                               coins roll off the desk: money spent for nothing. At most twice in the film
 {"do":"bars","unit":"$10 million","items":[{"v":100,"label":"March 2026","show":"$100M"}]}   2 to 6 stacks of coins with cards: growth over time. v = plain number, all items in the same unit
 {"do":"card","text":"4 weeks","sub":"small line under it"}   a printed card, 1 to 6 words: a date, a name, a decision ("|" = new line)
 {"do":"page","ref":"P3"}                    a real page from the list below, on the laptop: evidence. Use at least 4 in the film
 {"do":"desk"}                               the quiet room
 Add "loose":true to people/crowd/money that only illustrate an idea and count nothing.
Never the same kind three lines in a row, never more than 3 scenes in a row. The picture shows what the sentence is about, not a symbol for it.
"words" (optional, at most 5 times in the film): up to 7 words that appear over the picture while they are spoken: a key figure or a quote ("quote":true if it is the person's own words)."""


CRAFT = audit.guide("WRITE_THE_SCRIPT")  # what an editor changes in almost every first draft


def gen(prompt, best=True, **k):
    """best: the writing itself (owner, 14 Dec 2026: no rush, results must be good - so it waits for the good model instead of
    writing with a weaker one). The judge is deliberately another kind of AI."""
    return ai.generate(prompt, want_json=True, strong="best" if best else True, max_tokens=k.pop("max_tokens", 8000), temperature=k.pop("temperature", .7), **k)


def facts(research, limit=110, chars=21000):
    """The verified facts, the story ones first: the person's own words, money, dates, reputable sources."""
    cl = [c for c in research["claims"] if c.get("strong")]

    def weight(c):
        return (3 * bool(c.get("first_person")) + 2 * bool(D.numbers(c["claim"])) + 2 * (c.get("source") == "reputable") + bool(c.get("date"))
                + (c.get("phase") in ("before", "setback", "growth", "launch", "first_product", "now")))
    top = sorted(cl, key=weight, reverse=True)[:limit]
    top.sort(key=lambda c: (c.get("date") or c.get("page_date") or "9999", c["id"]))
    out, n = [], 0
    for c in top:
        ln = f"{c['id']} [{c.get('date') or c.get('page_date') or 'undated'}, {c.get('phase')}, {c.get('source')}] {c['claim']}" + (f' | own words: "{c["quote"][:220]}"' if c.get("first_person") and c.get("quote") else "")
        n += len(ln)
        if n > chars:
            break
        out.append(ln)
    return "\n".join(out)


STAGE = re.compile(r"\b(oak desk|the desk|his desk|her desk|lamp|the camera|evening light|morning light|night (deepens|falls|ends|feels)|sunrise|the room feels|he smiles|she smiles|"
                   r"the window|flickers?|glows?|silence)\b", re.I)
NO_PAGE = re.compile(r"youtube\.com|youtu\.be|podcasts\.apple|spotify|//(www\.)?(x|twitter|linkedin|facebook|instagram|reddit)\.com|\.pdf", re.I)


def page_list(research, home):
    """Real pages that can be filmed: address + words that really stand on them."""
    out, seen = [dict(ref="P1", url=home, find="", about="the product's own site today")], {}
    good = [c for c in research["claims"] if c.get("strong") and c.get("quote") and not NO_PAGE.search(c.get("url", "")) and c["url"].startswith("https://")]
    good.sort(key=lambda c: ({"reputable": 0, "primary": 1}.get(c.get("source"), 2), -len(D.numbers(c["claim"]))))
    for c in good:
        if seen.get(c["url"], 0) >= 2 or len(out) >= 16:
            continue
        w = c["quote"].split()
        find = " ".join(w[:min(7, len(w))]).strip(" .,;:\"'")
        if len(find) < 12:
            continue
        seen[c["url"]] = seen.get(c["url"], 0) + 1
        out.append(dict(ref=f"P{len(out) + 1}", url=c["url"], find=find, about=c["claim"][:110]))
    return out


def example():
    e = json.load(open(EX, encoding="utf-8"))
    return "\n".join(json.dumps({"title": ch["title"], "time": ch["time"], "mood": ch["mood"], "lines": [{k: v for k, v in ln.items() if k != "id"} for ln in ch["lines"]]},
                                ensure_ascii=False) for ch in e["chapters"][:3])


def learned():
    """What viewers, trends and the playbook taught the studio (the same sources the earlier writer used)."""
    try:
        from studio import screenwriter as S, variety
        x = S.learned_now(variety.load_ledger())
        return dict(text=f"{x['spine']} {x['chapter']}"[:2600], short=str(x["short"])[:1200], rules=x["rules"])
    except Exception as e:
        print(f"[writer] nothing learned could be read ({type(e).__name__})", flush=True)
        return dict(text="", short="", rules=[])


def outline(R, F, notes, les, hosts):
    return gen(f"""You write premium business documentaries for YouTube (modern, true stories from the AI era). Plan a 7 to 9 minute film about {R['subject']} and {R['product']}.

VERIFIED FACTS (the only things you may state; cite ids):
{F}

{HOUSE}

WHAT OUR VIEWERS TAUGHT US: {les['text'] or 'nothing yet'}
{f'THE OWNER ASKS: {notes}' if notes else ''}
The product's site is one of: {', '.join(hosts)}

{CRAFT}

Find the real story: what did this person want, what went wrong, what did they notice, what did it cost, what is open? Open on the most human or surprising true moment (it may be from the middle), then tell it in order from before they started. {CHAPTERS[0]} to {CHAPTERS[1]} chapters, each with one turn. Prefer the last two years; say plainly when a figure is old.
Return JSON:
{{"story":"3 sentences","question":"what the viewer wants answered until the end","title":"YouTube title, max 65 characters, concrete, true, no clickbait","promise":"2 sentences for the description",
 "recap":["3 plain sentences on what happened"],"home":"https address of the product's site","look":"one of: {'; '.join(f'{k} = {v}' for k, v in looks.choice(ROOT).items())}. The key that fits this story best",
 "founder":"the stand-in in 12 words: a man/woman of about that age, hair, plain modern clothes",
 "chapters":[{{"title":"2 to 4 words","time":"dawn (doubt) | morning (ideas, success) | evening (cost, pressure)","mood":"low | lift | reckon","turn":"from what to what","facts":["C001"],"words":number of spoken words, 90 to 170}}]}}""")


def chapter(R, F, O, k, so_far, pages, les, notes, trouble=""):
    c, n = O["chapters"][k], len(O["chapters"])
    nxt = O["chapters"][k + 1]["turn"] if k + 1 < n else "the end: come back to an image from the opening; no moral, no summary"
    return gen(f"""You write premium business documentaries for YouTube. Write chapter {k + 1} of {n} of the film "{O['title']}" about {R['subject']} ({R['product']}).
The film's question: {O['question']}
The whole plan: {json.dumps([dict(title=x['title'], turn=x['turn']) for x in O['chapters']], ensure_ascii=False)}
THIS CHAPTER: {json.dumps(c, ensure_ascii=False)}. Next comes: {nxt}

{CRAFT}

VERIFIED FACTS (state nothing else; every line that states something names its facts):
{F}

WHAT HAS BEEN SAID SO FAR (don't repeat facts, jokes or phrases):
{so_far[-3800:] or 'nothing, this is the opening: the first sentence must make a stranger curious within 5 seconds'}

{HOUSE}

{SHOWS}
REAL PAGES: {json.dumps(pages, ensure_ascii=False)}

{f'WHAT OUR VIEWERS TAUGHT US: {les["text"][:900]}' if les['text'] else ''}
{f'THE OWNER ASKS: {notes}' if notes else ''}
EXAMPLES of finished chapters (another film; copy their rhythm, plainness and care, never their content):
{example()}
{f'YOUR LAST VERSION HAD THESE PROBLEMS, fix all of them: {trouble}' if trouble else ''}
"act" tells the narrator how to say the line (feeling and pace, 3 to 10 words), changing from line to line. Lines have 3 to 32 words; split long thoughts. About {c.get('words') or 130} words in total.
Return JSON: {{"lines":[{{"say":"...","act":"...","facts":["C001"],"show":{{...}},"then":{{...}},"words":"...","time":"only if this line changes the time of day"}}]}}""")


def tidy(lines, prefix, pages, fx, keep_bad=False):
    """The model's lines made safe: known pages, known facts, sensible pictures. Returns (lines, problems)."""
    ref = {p["ref"]: p for p in pages}
    out, bad = [], []
    for ln in lines if isinstance(lines, list) else []:
        if not isinstance(ln, dict) or not str(ln.get("say") or "").strip():
            continue
        x = dict(id=f"{prefix}{len(out) + 1:02d}", say=re.sub(r"\s+", " ", re.sub(r"[*_#]|\[[^\]]*\]", "", str(ln["say"]))).strip(), act=str(ln.get("act") or "plain, warm")[:120],
                 facts=[f for f in ln.get("facts") or [] if f in fx])
        for k in ("show", "then"):
            s = ln.get(k)
            if not isinstance(s, dict) or not s.get("do"):
                continue
            s = dict(s)
            if s["do"] == "page":
                p = ref.get(str(s.get("ref") or ""))
                if not p:
                    s = dict(do="desk")
                else:
                    s = dict(do="page", url=p["url"], find=p["find"])
            for q in ("n", "each", "take"):
                if q in s and s["do"] in ("people", "crowd", "money") and not (q == "each" and s["do"] == "money"):
                    m = re.search(r"\d[\d,]*", str(s[q]))
                    s[q] = int(m.group(0).replace(",", "")) if m else 0
            if s["do"] == "crowd" and s.get("n"):  # a sensible number of figures, whatever was asked
                for e in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000, 20000, 50000, 100000):
                    if s["n"] / e <= 500:
                        s["each"] = max(e, int(s.get("each") or 0)) if 20 <= s["n"] / max(1, int(s.get("each") or 0) or 1) <= 500 else e
                        break
                if s["n"] / s["each"] < 20:
                    s = dict(do="people", n=max(1, min(40, s["n"])), **({"loose": True} if s.get("loose") else {}))
            if s["do"] == "bars" and isinstance(s.get("items"), list):
                s["items"] = [dict(i, v=float(i["v"])) for i in s["items"] if isinstance(i, dict) and str(i.get("v", "")).replace(".", "", 1).isdigit()][:6]
            e = []
            D.check_show(s, f"{x['id']} {k}", e)
            if e and k == "show":
                bad += e
                s = dict(do="desk")
            if not e or k == "show":
                x[k] = s
        x.setdefault("show", dict(do="desk"))
        w = str(ln.get("words") or "").strip()
        if w and len(w.replace("|", " ").split()) <= 7 and x["show"]["do"] not in ("card", "bars", "page"):
            if len(w) > 20 and "|" not in w:
                t = w.split()
                k = min(range(1, len(t)), key=lambda i: abs(len(" ".join(t[:i])) - len(w) / 2)) if len(t) > 1 else 0
                w = " ".join(t[:k]) + "|" + " ".join(t[k:]) if k else w
            x["words"] = w
        if ln.get("quote"):
            x["quote"] = True
        if ln.get("time") in D.TIMES:
            x["time"] = ln["time"]
        nw = len(x["say"].split())
        if nw > 34:
            bad.append(f"{x['id']}: {nw} words in one line, split it")
        for rx, what in ((D.BANNED, "worn-out phrase"), (D.ADVICE, "sounds like advice")):
            m = rx.search(x["say"])
            if m:
                bad.append(f"{x['id']}: {what} '{m.group(0)}'")
        if STAGE.search(x["say"]) and not any(STAGE.search(fx[f]["claim"] + str(fx[f].get("quote"))) for f in x["facts"]):
            bad.append(f"{x['id']}: describes the picture ('{STAGE.search(x['say']).group(0)}') instead of telling what happened")
            x["_num"] = True
        if not x["facts"] and nw > 14:
            bad.append(f"{x['id']}: states something without naming a fact; name it, shorten it to a link, or drop it")
            x["_num"] = True
        have = set()
        for f in x["facts"]:
            have |= D.numbers(f"{fx[f]['claim']} {fx[f].get('quote', '')} {fx[f].get('date', '')}")
        for v in D.numbers(x["say"]) | D.numbers(x.get("words", "")) | D.numbers(" ".join(D.shown_text(x.get(k) or {}) for k in ("show", "then"))):
            if not D._near(v, have):
                bad.append(f"{x['id']}: the number {v:g} is not in the facts it names; use the right fact or say it without a number")
                x["_num"] = True
        out.append(x)
    if not keep_bad:
        return out, bad
    out = [x for x in out if not x.pop("_num", None) and len(x["say"].split()) <= 34 and not D.BANNED.search(x["say"]) and not D.ADVICE.search(x["say"])]
    for i, x in enumerate(out):
        x["id"] = f"{prefix}{i + 1:02d}"
    return out, []


def judge(doc, F):
    """A strict reader who didn't write it. {"scores", "pass", "weak": [{"chapter", "why"}]}"""
    text = "\n\n".join(f"{n}. {c['title']}\n" + "\n".join(f"[{ln['id']}] {ln['say']}" for ln in c["lines"]) for n, c in enumerate(doc["chapters"], 1))
    r = gen(f"""You are the strictest commissioning editor for business documentaries on YouTube. You did not write this and you don't want to be nice. 5 is an average AI-written video, 7 a good human one, 9 the best on the platform.
THE FACTS THE WRITER HAD:
{F[:9000]}

THE SCRIPT (spoken by one narrator):
{text}

Return JSON: {{"hook":0-10 (would a stranger stay after 15 seconds?),"story":0-10 (one person, wants, turns, stakes),"clarity":0-10 (could a 15-year-old retell it?),"how":0-10 (do we learn exactly how it was done?),"voice":0-10 (does it sound like a person talking, not a script?),
"wrong":["claims that the facts don't support, with line ids"],"weak":[{{"chapter":number,"why":"what exactly to change, one or two sentences"}}] (at most 3, the worst first),"boring_lines":["ids"]}}""", best=False, temperature=.2, job="judge")
    sc = {k: float(r.get(k) or 0) for k in ("hook", "story", "clarity", "how", "voice")}
    return dict(scores=sc, wrong=[str(x)[:200] for x in r.get("wrong") or []][:6], weak=[w for w in r.get("weak") or [] if isinstance(w, dict)][:3],
                ok=min(sc.values()) >= 6 and sum(sc.values()) / 5 >= 7 and not r.get("wrong"), by=ai.last_model)


def package(R, F, doc, pages, les, notes, want):
    """The Short (its own little film for people who never saw the long one), title and thumbnails."""
    script = "\n".join(ln["say"] for ln in D.lines(doc))
    e = json.load(open(EX, encoding="utf-8"))
    return gen(f"""The documentary "{doc['title']}" about {R['subject']} ({R['product']}) is written. Now write: {', '.join(want)}.
FACTS: {F[:9000]}
THE FILM: {script[:7000]}

{HOUSE}
{SHOWS}
REAL PAGES: {json.dumps(pages[:8], ensure_ascii=False)}
WHAT OUR SHORTS TAUGHT US: {les['short'] or 'nothing yet'}
{f'THE OWNER ASKS: {notes}' if notes else ''}
SHORT: 30 to 40 seconds, 70 to 105 words, 6 to 9 lines, complete in itself for someone who never saw the film: the surprising moment first, then what happened and why it worked, last line lands the story (no "watch the film"). Vertical picture: prefer people, crowd, money, card, lost; at most 2 scenes, no bars. Example: {json.dumps(e['short']['lines'][:3], ensure_ascii=False)}
TITLES: 3 options for the film, max 65 characters each: concrete, true, curious, with the most striking real contrast or number; no clickbait, no ALL CAPS words, no colon lists.
THUMBNAILS: 3 different ideas, 1 to 4 words each ("|" = new line; not the title again), with one simple strong picture: a "show" as above (no bars, no page).
Return JSON: {{"short":{{"hook":"max 60 characters, the Short's title","lines":[...]}},"titles":["..."],"best_title":0,"thumbs":[{{"words":"...","show":{{...}},"why":"..."}}]}}""")


def main(slug, notes="", parts=""):
    ep = os.path.join(ROOT, "episodes", slug)
    R = json.load(open(os.path.join(ep, "research.json"), encoding="utf-8"))
    fx, F, les = D.facts_of(R), facts(R), learned()
    about = f"The film is about {R['subject']} and {R['product']}."
    parts = [p for p in parts.split(",") if p]
    pp = os.path.join(ep, "doc_progress.json")
    old = D.load(slug) if os.path.exists(os.path.join(ep, "doc.json")) else None
    if parts and not {"film", "all"} & set(parts) and old:  # only the packaging again
        pages = page_list(R, old["home"])
        if "desc" in parts and len(parts) == 1:
            r = gen(f"Rewrite the YouTube description of the documentary \"{old['title']}\" ({R['subject']}, {R['product']}). Owner: {notes or 'make it better'}. Facts: {F[:6000]}\n{HOUSE}\n"
                    'Return JSON {"promise":"2 or 3 sentences","recap":["3 sentences"]}')
            old.update(promise=str(r.get("promise") or old["promise"]), recap=[str(x) for x in r.get("recap") or old["recap"]][:4])
        else:
            pack(R, F, old, pages, les, notes, parts, fx)
            if "short" in parts:
                checked(slug, [old["short"]["lines"]], fx, film=about)
        finish(slug, old, R, None, les)
        return
    P = json.load(open(pp, encoding="utf-8")) if os.path.exists(pp) else {}
    if parts:  # the film again, with the owner's note: a fresh plan
        P = {}
    keep = lambda: D.save(slug, "doc_progress.json", P)  # noqa: E731
    hosts = {}
    for c in R["claims"]:
        m = re.match(r"https://([^/]+)", c.get("url") or "")
        if m and c.get("source") == "primary":
            hosts[m[1]] = hosts.get(m[1], 0) + 1
    hosts = [f"https://{h}/" for h, _ in sorted(hosts.items(), key=lambda x: -x[1])][:5] or ["https://www.google.com/"]
    if "outline" not in P:
        for k in range(3):
            O = outline(R, F, notes, les, hosts)
            ch = [c for c in O.get("chapters") or [] if isinstance(c, dict) and c.get("title") and c.get("turn")]
            if CHAPTERS[0] <= len(ch) <= CHAPTERS[1] + 1 and O.get("title") and O.get("founder"):
                break
        else:
            raise SystemExit("[writer] no usable outline")
        for c in ch:
            c["time"] = next((t for t in D.TIMES if t in str(c.get("time"))), "morning")
            c["mood"] = next((m for m in D.MOODS if m in str(c.get("mood"))), "lift")
            w = re.search(r"\d+", str(c.get("words")))
            c["words"] = min(185, max(100, int(w.group(0)) if w else 130))
        low = 980 / max(1, sum(c["words"] for c in ch))
        for c in ch:
            c["words"] = round(c["words"] * max(1, low))
        if not str(O.get("home") or "").startswith("https://") or NO_PAGE.search(O["home"]):
            O["home"] = hosts[0]
        O["chapters"] = ch
        can = looks.choice(ROOT, slug)
        O["look"] = next((k for k in can if str(O.get("look") or "").strip().lower().startswith(k)), next(iter(can)))
        P.update(outline=O, chapters={}, rounds=0)
        keep()
    O = P["outline"]
    pages = page_list(R, O["home"])
    letters = "ABCDEFGHIJKL"

    def write(k, why=""):
        so_far = "\n".join(ln["say"] for i in range(k) for ln in P["chapters"].get(str(i), []))
        trouble, best = why, None
        for t in range(3):
            r = chapter(R, F, O, k, so_far, pages, les, notes, trouble)
            ls, bad = tidy(r.get("lines"), letters[k], pages, fx)
            n = sum(len(x["say"].split()) for x in ls)
            if n < .6 * O["chapters"][k]["words"]:
                bad.append(f"only {n} words; about {O['chapters'][k]['words']} are needed")
            score = len(bad) + (20 if n < 45 else 0)
            if best is None or score < best[0]:
                best = (score, r)
            if not bad:
                break
            trouble = "; ".join(bad[:10])
            print(f"[writer] chapter {k + 1}, try {t + 1}: {trouble[:300]}", flush=True)
        ls, _ = tidy(best[1].get("lines"), letters[k], pages, fx, keep_bad=True)
        if not ls:
            raise SystemExit(f"[writer] chapter {k + 1} came back empty")
        P["chapters"][str(k)] = ls
        keep()
        print(f"[writer] chapter {k + 1} \"{O['chapters'][k]['title']}\": {sum(len(x['say'].split()) for x in ls)} words ({ai.last_model})", flush=True)

    def draft():
        return dict(slug=slug, name=R["subject"], product=R["product"], product_url=O["home"], home=O["home"], title=str(O["title"])[:95], question=O["question"], promise=str(O.get("promise") or ""),
                    recap=[str(x) for x in O.get("recap") or []][:4], founder=str(O["founder"]).strip().rstrip("."), look=O.get("look") or looks.OLD,
                    chapters=[dict(id=letters[i], title=str(c["title"])[:40], time=c["time"], mood=c["mood"], lines=P["chapters"][str(i)]) for i, c in enumerate(O["chapters"])])
    for k in range(len(O["chapters"])):
        if str(k) not in P["chapters"]:
            write(k)
    while True:
        doc = draft()
        J = P.get("judge") if P.get("judged") == D.key([ln["say"] for ln in D.lines(doc)]) else None
        if not J:
            J = judge(doc, F)
            P.update(judge=J, judged=D.key([ln["say"] for ln in D.lines(doc)]))
            keep()
            print(f"[writer] judge {J['scores']} wrong: {J['wrong']} weak: {[w.get('chapter') for w in J['weak']]}", flush=True)
        if J["ok"] or P["rounds"] >= 3:
            break
        P["rounds"] += 1
        todo = {}
        for w in J["weak"]:
            try:
                todo[int(w["chapter"]) - 1] = str(w.get("why"))[:500]
            except (KeyError, TypeError, ValueError):
                pass
        for x in J["wrong"]:
            for m in re.findall(r"\b([A-L])\d\d\b", x):
                todo[letters.index(m)] = (todo.get(letters.index(m), "") + f" Not supported by the facts: {x}")[:700]
        for k in sorted(todo or {0: "make the opening more surprising and more human"}):
            if 0 <= k < len(O["chapters"]):
                write(k, todo.get(k, "") or "make it livelier")
    checked(slug, [c["lines"] for c in doc["chapters"]], fx, P, keep, about)  # (the lists in P["chapters"] are the same ones)
    pack(R, F, doc, pages, les, notes, ["short", "title", "thumb"], fx)
    checked(slug, [doc["short"]["lines"]], fx, P, keep, about)
    finish(slug, doc, R, J, les)


def checked(slug, groups, fx, P=None, keep=None, film=""):
    """The source check (studio/audit.py): every line against the exact words it is based on. What it changed is kept in audit.json."""
    done = [x for g in groups for x in g if x.get("checked") == D.key(x["say"])]
    log = audit.clean(groups, fx, film=film)
    for g in groups:  # the ids stay in order after a line was dropped
        for i, x in enumerate(g):
            x["id"] = f"{x['id'][0]}{i + 1:02d}"
    if P is not None:
        P["audit"] = (P.get("audit") or []) + log
        keep()
        log = P["audit"]
    D.save(slug, "audit.json", log)
    print(f"[writer] source check: {sum(len(g) for g in groups) - len(done)} lines checked, {len(log)} changed or dropped", flush=True)


def pack(R, F, doc, pages, les, notes, parts, fx):
    want = [w for p, w in (("short", "the SHORT"), ("title", "3 TITLES"), ("thumb", "3 THUMBNAIL ideas")) if p in parts]
    for k in range(3):
        r = package(R, F, doc, pages, les, notes, want)
        ls, bad = tidy((r.get("short") or {}).get("lines"), "S", pages, fx)
        n = sum(len(x["say"].split()) for x in ls)
        thumbs = []
        for t in r.get("thumbs") or []:
            e = []
            if isinstance(t, dict) and isinstance(t.get("show"), dict):
                D.check_show(t["show"], "thumb", e)
                if not e and t["show"]["do"] not in ("page", "bars") and 1 <= len(str(t.get("words") or "").replace("|", " ").split()) <= 5:
                    thumbs.append(dict(words=str(t["words"]).upper(), show=t["show"], why=str(t.get("why") or "")[:160]))
        ok = ("short" not in parts or (not bad and 55 <= n <= 130)) and ("thumb" not in parts or len(thumbs) >= 2)
        if ok or k == 2:
            break
        print(f"[writer] packaging, try {k + 1}: {n} words, {bad[:4]}, {len(thumbs)} thumbnails", flush=True)
    if "short" in parts:
        if bad:
            ls, _ = tidy((r.get("short") or {}).get("lines"), "S", pages, fx, keep_bad=True)
        doc["short"] = dict(hook=str((r.get("short") or {}).get("hook") or doc["title"])[:80], lines=ls)
    if "thumb" in parts and len(thumbs) >= 2:
        doc["thumbs"] = thumbs[:3]
        doc.pop("thumbnail_pick", None)
    if "title" in parts:
        t = [str(x).strip() for x in r.get("titles") or [] if 12 <= len(str(x)) <= 90]
        if t:
            b = int(r.get("best_title") or 0) if str(r.get("best_title") or 0).isdigit() else 0
            doc["title"], doc["other_titles"] = t[b if b < len(t) else 0], t


def finish(slug, doc, R, J, les):
    fx = D.facts_of(R)
    used = [fx[f]["url"] for ln in D.lines(doc) for f in ln.get("facts") or [] if f in fx and fx[f].get("url")]
    doc["sources"] = list(dict.fromkeys(used))[:14] or doc.get("sources") or []
    doc["playbook_rules"] = les["rules"]
    doc["written"] = datetime.date.today().isoformat()
    bad = D.check(doc, R)
    if J and not J["ok"]:
        avg = sum(J["scores"].values()) / 5
        if avg < 6.4 or min(J["scores"].values()) < 5 or J["wrong"]:  # (a shade under the bar after 3 rounds is let through)
            bad.append(f"the judge isn't satisfied: {J['scores']}, unsupported: {J['wrong'][:2]}")
    D.save(slug, "doc.json", doc)
    D.save(slug, "storyboard.json", D.storyboard(doc))
    open(os.path.join(ROOT, "episodes", slug, "script.md"), "w", encoding="utf-8").write(D.script_text(doc))
    D.save(slug, "doc_log.json", dict(problems=bad, judge=J, words=sum(len(x["say"].split()) for x in D.lines(doc))))
    if bad and J:  # the next run works on exactly this
        p = os.path.join(ROOT, "episodes", slug, "doc_progress.json")
        P = json.load(open(p, encoding="utf-8"))
        P["rounds"] = min(P.get("rounds", 0), 1)
        P.pop("judged", None)
        for k in {b[0] for b in bad if re.match(r"[A-L]\d\d\b", b)}:
            P["chapters"].pop(str("ABCDEFGHIJKL".index(k)), None)
        json.dump(P, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"[writer] {doc['title']}: " + ("; ".join(bad[:8]) or "ready"), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:4])
