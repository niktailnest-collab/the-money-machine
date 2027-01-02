"""The writer of documentary films (studio/doc.py): from a researched story to a narrated script with a picture for every line.

python studio/doc_write.py <slug> [owner's note] [parts]      parts: film,short,thumb,title,desc,all (only those are written again)
Order: outline -> chapters one by one -> a different AI judges the whole script and a newcomer reads it cold -> the weak chapters again ->
title, thumbnails -> the Short, written on its own from the facts and read by a stranger who sees nothing else.
A video that is only a Short (data/state.json kind "doc_short") gets just that last part.
Everything is saved in episodes/<slug>/doc_progress.json after each step, so a run that ends (free allowance used up) goes on later.
Leaves doc.json, storyboard.json (the copy the website, uploader and learners read), script.md and doc_log.json {"problems", "judge"}.
"""
import datetime
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai  # noqa: E402
from studio import audit  # noqa: E402
from studio import doc as D  # noqa: E402
from studio import craft  # noqa: E402
from studio import looks  # noqa: E402

STORY = False  # films of the story engine (reel/): its director chooses the pictures from the finished words. The writer only marks evidence and human moments

EX = os.path.join(ROOT, "studio", "examples", "doc_example.json")
CHAPTERS = (2, 16)  # as many as the story has turns (owner, 26 Dec 2026: no fixed length, structure or number of chapters)
LETTERS = "ABCDEFGHIJKLMNOP"  # (S is the Short)

HOUSE = """HOW IT SOUNDS
- One narrator telling a friend a true story about one real person. Short spoken sentences, uneven length, plain words a 15-year-old knows. Contractions. Dry humour where the story has it.
- Story first: what the person wanted, tried, got wrong, noticed, decided. A figure only when it changes the story. Never a list of facts.
- Every chapter turns something: it ends somewhere new, with a reason to stay for the next one.
- Be exact about HOW: what they did, in which order, with which tools, for how long, what it cost, what broke.
- Honest: failures, costs and doubts are in. No praise, no sermon, no advice to viewers, no "you can do it too", no verdict on whether they did right. What the facts show about business may be said plainly.
- Never describe the picture or the room: no desk, lamp, window, light, camera, screen glow, "he smiles", "night falls". The viewer sees it; you tell what happened.
- Only what the facts say. No invented tweets, objects, habits, thoughts or feelings. A line without a fact is a short link of at most 12 words ("And then it got worse.").
- Round figures as people do when they talk: "about five thousand dollars a month", not "five thousand three hundred and thirty-eight". At most one figure per line, at most four in a chapter.
- Numbers are written the way they are spoken ("eighty million dollars", "twenty twenty-five"). Money and users always with their date somewhere near.
- An old figure is told as the past ("in March twenty twenty-six it was..."), never as if it were today.
- The viewer knows nothing about AI, software, start-ups or business, and is clever. Explain any special word in the same breath, in everyday language, by what the thing does. Never two special words in one sentence, never a lecture.
- When money is in the story: who pays, for what, what it costs to deliver, what is left. As far as the facts go; say so where nobody knows.
- Say why things happened, not only that they did. Keep apart what is proven, what the person claims, what is an estimate and what nobody knows.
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


# The first scripts the studio wrote alone talked about lamps, desks and skylines: they had been asked to furnish a room while writing (25 Dec 2026)
SHOWS_STORY = """PICTURES are chosen later, by a director who reads your finished words. You write for the ear. Mark only two things, and leave "show" out everywhere else:
 "show":{"do":"page","ref":"P3"}   this line rests on that real page (evidence); at least 4 lines in the film
 "show":{"do":"scene","who":"founder"|"nobody"|"<short description of other people>","what":"one concrete visible action","where":"<present-day place>","move":"what moves in it"}   a private human moment nobody filmed, at most one in a chapter. "founder" is an unnamed stand-in seen from behind. No readable screens, no logos."""


def pictures():
    return SHOWS_STORY if STORY else SHOWS


def form():
    """How one line is handed in."""
    return '{"say":"...","act":"...","facts":["C001"],"show":{... only if needed}}' if STORY else \
        '{"say":"...","act":"...","facts":["C001"],"show":{...},"then":{...},"words":"...","time":"only if this line changes the time of day"}'


CRAFT = audit.guide("WRITE_THE_SCRIPT")  # what an editor changes in almost every first draft


PEN = "best"  # "top" while a film is planned anew by the best writer only


def gen(prompt, best=True, **k):
    """best: the writing itself (owner, 14 Dec 2026: no rush, results must be good - so it waits for the good model instead of
    writing with a weaker one). The judge is deliberately another kind of AI."""
    return ai.generate(prompt, want_json=True, strong=PEN if best else True, max_tokens=k.pop("max_tokens", 16000), temperature=k.pop("temperature", .7), **k)


def facts(research, limit=110, chars=24000):
    """The verified facts, the story ones first: the person's own words, money, dates, reputable sources."""
    cl = [c for c in research["claims"] if c.get("strong")]

    def weight(c):
        return (3 * bool(c.get("first_person")) + 2 * bool(D.numbers(c["claim"])) + 2 * (c.get("source") == "reputable") + bool(c.get("date"))
                + (c.get("phase") in ("before", "setback", "growth", "launch", "first_product", "now")))
    top = sorted(cl, key=weight, reverse=True)[:limit]
    top.sort(key=lambda c: (c.get("date") or c.get("page_date") or "9999", c["id"]))
    out, n = [], 0
    for c in top:
        ln = f"{c['id']} [{audit.day(c)}, {c.get('phase')}, {whose(c)}] {c['claim']}" + (f' | own words: "{c["quote"][:220]}"' if c.get("first_person") and c.get("quote") else "")
        n += len(ln)
        if n > chars:
            break
        out.append(ln)
    return "\n".join(out)


def whose(c):
    """Who stands behind a fact: a script must be able to tell what is proven from what somebody says about himself."""
    host = lambda u: re.sub(r"^(www|m|blog)\.", "", (re.match(r"https?://([^/]+)", str(u or "")) or [None, ""])[1])  # noqa: E731
    mine = host(c.get("url"))
    more = len({host(u) for u in c.get("also") or []} - {mine, ""})
    if c.get("first_person") or c.get("self_reported") or c.get("source") == "primary":
        s = "their own claim"
    else:
        s = f"reported by {mine or 'a page'}"
    return s + (f", also on {more} other site{'s' * (more > 1)}" if more else "")


def unknown(R, chars=2200):
    """What the research could not find out and where its sources disagree: said plainly it makes a film believable, guessed it ruins it."""
    out = [f"- not found: {g}" for g in R.get("gaps") or []]
    for s in (R.get("sheets") or {}).values():
        out += [f"- sources disagree about {x.get('about')}: {x.get('chosen')} (better source) against {x.get('rejected')}" for x in s.get("conflicts") or [] if isinstance(x, dict) and x.get("about")][:2]
        out += [f"- not known ({s.get('phase')}): {g}" for g in s.get("gaps") or [] if isinstance(g, str)][:2]
    t = "\n".join(out)
    return t[:chars].rsplit("\n", 1)[0] if len(t) > chars else t


def cited(F, lines, chars=30000):
    """The facts a script names, first and complete, then the others as far as there is room. (26 Dec 2026: the judge used to see only
    the first 9,000 characters, the oldest half of the facts, and called true lines from the other half unsupported.)"""
    rows = F.split("\n")
    used = {f for ln in lines for f in ln.get("facts") or []}
    rows = [r for r in rows if r.split(" ", 1)[0] in used] + [r for r in rows if r.split(" ", 1)[0] not in used]
    out, n = [], 0
    for r in rows:
        n += len(r) + 1
        if n > chars:
            break
        out.append(r)
    return "\n".join(out)


def last_ones(slug="", n=6):
    """How the last films and Shorts were told, so that the next one is told differently."""
    out = []
    for p in glob.glob(os.path.join(ROOT, "episodes", "*", "doc.json")):
        d = json.load(open(p, encoding="utf-8"))
        if d.get("slug") != slug:
            first = lambda ls: " ".join(ls[0]["say"].split()[:12]) if ls else ""  # noqa: E731
            out.append((str(d.get("written") or ""), dict(title=d.get("title"), told_as=d.get("approach") or "in order of time", opens=first(D.lines(d)),
                                                          short_told_as=(d.get("short") or {}).get("approach") or "", short_opens=first((d.get("short") or {}).get("lines") or []))))
    return [x for _, x in sorted(out, key=lambda x: x[0])][-n:]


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
        out.append(dict(ref=f"P{len(out) + 1}", url=c["url"], find=find, about=c["claim"][:110], fact=c["id"]))
    return out


def evidence(doc, pages, most=7):
    """The real pages a script rests on, marked where the writer forgot to: exactly the line that names a page's fact shows that page."""
    ls = D.lines(doc)
    have = sum((x.get("show") or {}).get("do") == "page" for x in ls)
    by = {p["fact"]: p for p in pages if p.get("fact")}
    for x in ls:
        p = next((by.pop(f) for f in x.get("facts") or [] if f in by), None)
        if p and have < most and (x.get("show") or {}).get("do") in (None, "desk"):
            x["show"], have = dict(do="page", url=p["url"], find=p["find"]), have + 1
    return have


def best_chapters(slug="", n=3):
    """Finished chapters to learn the sound from: from the films the owner published, the last ones first, each time others. Until there are
    enough of them, the house example fills up."""
    out = []
    for p in glob.glob(os.path.join(ROOT, "episodes", "*", "upload.json")):
        q = os.path.join(os.path.dirname(p), "doc.json")
        if os.path.exists(q) and json.load(open(p, encoding="utf-8")).get("film_id"):
            d = json.load(open(q, encoding="utf-8"))
            if d.get("slug") != slug and len(d.get("chapters") or []) > 2:
                out.append((str(d.get("written") or ""), d["chapters"]))
    out = [c for _, c in sorted(out, key=lambda x: x[0], reverse=True)][:3]
    k = sum(map(ord, slug))
    return [c[0] if i == 0 else c[1 + (k + i) % (len(c) - 1)] for i, c in enumerate(out)][:n] if len(out) >= 3 else []


def example(slug=""):
    e = json.load(open(EX, encoding="utf-8"))
    own = best_chapters(slug) if STORY else []
    e["chapters"] = own + e["chapters"][:3 - len(own)]
    keep = lambda ln: {k: v for k, v in ln.items() if k in ("say", "act", "facts")} if STORY else {k: v for k, v in ln.items() if k != "id"}  # noqa: E731
    return "\n".join(json.dumps({"title": ch["title"], "time": ch["time"], "mood": ch["mood"], "lines": [keep(ln) for ln in ch["lines"]]},
                                ensure_ascii=False) for ch in e["chapters"][:3])


def learned():
    """What viewers, trends and the playbook taught the studio (the same sources the earlier writer used)."""
    if STORY:  # only what our own viewers showed, and rules made for this kind of film. (Until 26 Dec 2026 every documentary was told to "open the
        try:   # animated scene", "pull the tool out of a drawer" and follow title patterns of other channels: lessons of the cartoon films.)
            from studio import strategist, variety
            seen = "; ".join(variety.load_ledger().get("lessons", [])[-8:])
            rule = " ".join(x for x in (strategist.notes("writer"), strategist.notes("title")) if x)
            p = os.path.join(ROOT, "data", "short_lessons.json")
            own = " | ".join(str(x) for x in json.load(open(p, encoding="utf-8"))[-6:]) if os.path.exists(p) else ""
            return dict(text=" ".join(x for x in (craft.notes(), seen, rule) if x)[:3400], short=" ".join(x for x in (own, strategist.notes("short")) if x)[:1200], rules=strategist.shown_ids())
        except Exception as e:
            print(f"[writer] nothing learned could be read ({type(e).__name__})", flush=True)
            return dict(text="", short="", rules=[])
    try:
        from studio import screenwriter as S, variety
        x = S.learned_now(variety.load_ledger())
        return dict(text=f"{x['spine']} {x['chapter']}"[:2600], short=str(x["short"])[:1200], rules=x["rules"])
    except Exception as e:
        print(f"[writer] nothing learned could be read ({type(e).__name__})", flush=True)
        return dict(text="", short="", rules=[])


def outline(R, F, notes, les, hosts, slug=""):
    a = asked_for(slug, R) if slug else dict(typed=[], clicked=[])
    return gen(f"""You write premium business documentaries for YouTube (modern, true stories from the AI era). Plan a film about {R['subject']} and {R['product']}.

VERIFIED FACTS (the only things you may state; cite ids. In the brackets: when, which part of the story, and who stands behind it):
{F}

NOT KNOWN (never fill these with guesses; where it matters, the film says that nobody knows or that sources disagree):
{unknown(R) or 'nothing noted'}

{HOUSE}

WHAT WE LEARNED: {les['text'] or 'nothing yet'}
{f'THE OWNER ASKS: {notes}' if notes else ''}
The product's site is one of: {', '.join(hosts)}

{CRAFT}

WHAT PEOPLE TYPE INTO YOUTUBE ABOUT IT: {json.dumps(a['typed'][:24], ensure_ascii=False) if a['typed'] else 'not known'}
WHAT STRANGERS REALLY WATCHED ABOUT IT: {json.dumps(a['clicked'], ensure_ascii=False) if a['clicked'] else 'not known'}
{f'THIS FILM WAS CHOSEN FOR THE QUESTION: "{R["question"]}" (sharpen it, but answer it with facts and dates; the person at the centre matters only where he decides something). Name in "story" the three figures the viewer will keep; the film stands on those and leaves most others out. Look for the people, the quarrel and the risk behind the sums: a film that reads like a balance sheet is watched by nobody.' if R.get('question') else ''}
The viewer is somebody who isn't in tech and has already wondered about this. "question" is the one question many people really have about it and that these facts can answer, better than the videos above did. Everything in the film serves it.
Find the real story: what did this person want, what went wrong, what did they notice, what did it cost, what is open? How exactly does the money come in, and what does it cost to earn it?
Who else does this, and why did people choose this one? What could go wrong with it? Use what the facts hold about that, and only that.
THEN DECIDE HOW TO TELL IT. There is no fixed shape. An investigation, a business taken apart, a founder's journey, a rivalry, a failure followed back to its cause, one strange decision and its consequences, or something else: take what these facts carry best. Open wherever a stranger gets curious; go through time in the order that tells it best, always clear about when things happen.
{f'HOW THE LAST ONES WERE TOLD (choose another way and another kind of opening, unless the story really demands the same): {json.dumps(last_ones(slug), ensure_ascii=False)}' if last_ones(slug) else ''}
LENGTH: there is no target. Decide from the story: how much is there to understand, how much do the facts really support? A simple story may be done in three minutes, a complicated business may need twenty or more. Leave out nothing a beginner needs in order to understand it, and nothing important that the facts hold; add nothing to fill time. {CHAPTERS[0]} to {CHAPTERS[1]} chapters: one for each real turn, long or short as each needs (150 spoken words are about one minute).
Prefer the last two years; say plainly when a figure is old.
Return JSON:
{{"story":"3 sentences","approach":"how it is told and why that fits this story, max 15 words","length":"how long it should be and why, one sentence","question":"what the viewer wants answered until the end","title":"YouTube title, max 65 characters, concrete, true, no clickbait","promise":"2 sentences for the description",
 "recap":["3 plain sentences on what happened"],"home":"https address of the product's site","look":"one of: {'; '.join(f'{k} = {v}' for k, v in looks.choice(ROOT).items())}. The key that fits this story best",
 "founder":"the stand-in in 12 words: a man/woman of about that age, hair, plain modern clothes",
 "chapters":[{{"title":"2 to 4 words","time":"dawn (doubt) | morning (ideas, success) | evening (cost, pressure)","mood":"low | lift | reckon","turn":"from what to what","facts":["C001"],"words":number of spoken words this chapter really needs, about 40 to 400}}]}}""")


def chapter(R, F, O, k, so_far, pages, les, notes, trouble=""):
    c, n = O["chapters"][k], len(O["chapters"])
    nxt = O["chapters"][k + 1]["turn"] if k + 1 < n else "nothing, this is the end: close the story in the way that fits it; no moral, no summary"
    return gen(f"""You write premium business documentaries for YouTube. Write chapter {k + 1} of {n} of the film "{O['title']}" about {R['subject']} ({R['product']}).
The film's question: {O['question']}
How this film is told: {O.get('approach') or 'as the plan shows'}
The whole plan: {json.dumps([dict(title=x['title'], turn=x['turn']) for x in O['chapters']], ensure_ascii=False)}
THIS CHAPTER: {json.dumps(c, ensure_ascii=False)}. Next comes: {nxt}

{CRAFT}

VERIFIED FACTS (state nothing else; every line that states something names its facts):
{F}

NOT KNOWN: {unknown(R, 1200) or 'nothing noted'}

WHAT HAS BEEN SAID SO FAR (don't repeat facts, jokes or phrases):
{so_far[-9000:] or 'nothing, this is the opening: the first sentence must make a stranger curious within 5 seconds'}

{HOUSE}

{pictures()}
REAL PAGES: {json.dumps([{k: p[k] for k in ("ref", "url", "about")} for p in pages], ensure_ascii=False)}

{f'WHAT WE LEARNED: {les["text"][:2400]}' if les['text'] else ''}
{f'THE OWNER ASKS: {notes}' if notes else ''}
EXAMPLES of finished chapters (another film; copy their rhythm, plainness and care, never their content):
{example(O.get('slug', ''))}
{f'YOUR LAST VERSION HAD THESE PROBLEMS, fix all of them: {trouble}' if trouble else ''}
"act" tells the narrator how to say the line (feeling and pace, 3 to 10 words), changing from line to line. Lines have 3 to 32 words; split long thoughts. The plan guessed about {c.get('words') or 130} words for this chapter: use fewer if it is said, more if a beginner would otherwise not understand it.
Return JSON: {{"lines":[{form()}]}}""")


def whole(R, F, O, pages, les, notes):
    """The first draft in one breath. Chapter by chapter it cost most of Google's free questions of a day and each chapter opened anew; written
    in one go a film has one voice, and its end knows its beginning. What isn't right is then written again chapter by chapter."""
    return gen(f"""You write premium business documentaries for YouTube. Write the whole film "{O['title']}" about {R['subject']} ({R['product']}), from the first word to the last.
The film's question: {O['question']}
How this film is told: {O.get('approach') or 'as the plan shows'}
THE PLAN: {json.dumps(O['chapters'], ensure_ascii=False)}
(The words per chapter are a guess: fewer if it is said, more if a beginner would otherwise not understand it. Never leave a needed explanation out, never fill.)

{CRAFT}

VERIFIED FACTS (state nothing else; every line that states something names its facts):
{F}

NOT KNOWN: {unknown(R, 1200) or 'nothing noted'}

{HOUSE}

{pictures()}
REAL PAGES: {json.dumps([{k: p[k] for k in ("ref", "url", "about")} for p in pages], ensure_ascii=False)}

{f'WHAT WE LEARNED: {les["text"][:2400]}' if les['text'] else ''}
{f'THE OWNER ASKS: {notes}' if notes else ''}
EXAMPLES of finished chapters (another film; copy their rhythm, plainness and care, never their content):
{example(O.get('slug', ''))}
The first sentence must make a stranger curious within 5 seconds. No fact, joke or phrase twice in the whole film. "act" tells the narrator how to say the line (feeling and pace, 3 to 10 words), changing from line to line. Lines have 3 to 32 words; split long thoughts.
Return JSON with exactly {len(O['chapters'])} chapters in the order of the plan: {{"chapters":[{{"lines":[{form()}]}}]}}""", max_tokens=24000)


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
                bad += e if not STORY else []  # (the story engine's director picks another picture: no reason to write the words again)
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
            have |= figures(fx[f])
        for v in D.numbers(x["say"]) | D.numbers(x.get("words", "")) | D.numbers(" ".join(D.shown_text(x.get(k) or {}) for k in ("show", "then"))):
            if not D.figure_ok(v, x["say"], have, D.years_of([fx[f] for f in x["facts"]])):
                f = right_fact(v, x["say"], fx)
                if f:  # (a true figure with the wrong number beside it: the source check still reads the line against the fact's own words)
                    x["facts"].append(f)
                    have |= figures(fx[f])
                    continue
                bad.append(f"{x['id']}: the number {v:g} is not in the facts it names; use the right fact or say it without a number")
                x["_num"] = True
        out.append(x)
    if not keep_bad:
        return out, bad
    out = [x for x in out if not x.pop("_num", None) and len(x["say"].split()) <= 34 and not D.BANNED.search(x["say"]) and not D.ADVICE.search(x["say"])]
    for i, x in enumerate(out):
        x["id"] = f"{prefix}{i + 1:02d}"
    return out, []


def figures(c):
    return D.numbers(f"{c['claim']} {c.get('quote', '')} {c.get('date', '')}")


SMALL = {"that", "this", "with", "from", "they", "were", "have", "been", "about", "than", "then", "when", "what", "which", "their", "there", "into", "over", "more", "just", "every", "after", "before",
         "hundred", "thousand", "million", "billion", "dollars", "percent", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "year", "years", "month", "months"}


def right_fact(v, say, fx):
    """The strong fact that holds this figure and speaks of the same thing, or None. The writer often names the neighbour of the fact he means."""
    w = lambda t: {x[:6] for x in re.findall(r"[a-z]{4,}", str(t).lower()) if x not in SMALL}  # noqa: E731
    mine, best = w(say), (1, None)
    for k, c in fx.items():
        if c.get("strong") and any(abs(v - h) <= .011 * max(v, h) for h in figures(c)):
            n = len(mine & w(f"{c['claim']} {c.get('quote', '')}"))
            if n > best[0]:
                best = (n, k)
    return best[1]


def spoken(doc):
    return "\n\n".join(f"{n}. {c['title']}\n" + "\n".join(f"[{ln['id']}] {ln['say']}" for ln in c["lines"]) for n, c in enumerate(doc["chapters"], 1))


def marks(r, keys):
    def num(x):
        try:
            return max(0.0, min(10.0, float(x)))
        except (TypeError, ValueError):
            return 0.0
    return {k: num(r.get(k)) for k in keys}


def judge(doc, F):
    """A strict editor who didn't write it, then a newcomer who gets nothing but the words. Real problems with the place to mend, not only marks:
    {"scores", "wrong", "weak": [{"chapter", "why"}], "newcomer", "ok"}"""
    r = gen(f"""You are the strictest commissioning editor for business documentaries on YouTube. You did not write this and you don't want to be nice, only right. 5 is an average AI-written video, 7 a good human one, 9 the best on the platform.
THE FACTS THE WRITER HAD (the ones he used come first):
{cited(F, D.lines(doc))}

THE SCRIPT (spoken by one narrator; meant to be told as: {doc.get('approach') or 'the writer did not say'}):
{spoken(doc)}

HOW TO MARK, 0 to 10. Read everything first. Use the whole scale; good and bad scripts must end up far apart. Short, plain, spoken sentences are a strength, not a weakness.
- hook: 9 = a true, odd, concrete moment that makes a stranger ask "why?"; 5 = a general statement about a person or a market; 2 = weather, mood, praise or a definition.
- story: 9 = somebody wants something, things go wrong, each chapter changes something because of the one before, and the end pays off the beginning; 5 = true events in order; 2 = figures and features next to each other.
- clarity: 9 = a 15-year-old could retell it, who did what and when is never in doubt; 5 = one has to think; 2 = products, years or people get mixed up.
- how: 9 = we learn exactly what was done, with what, and why it worked or didn't; 5 = we learn what happened; 2 = "he worked hard and it grew".
- business: 9 = who pays for what, what it costs and what is left, as far as the facts go; 5 = only income; 2 = no idea where money comes from.
- honesty: 9 = every line stands in the facts, own claims and unknowns are said to be that; 5 = small overstatements; 2 = invented scenes, objects, messages or feelings.
- voice: 9 = you hear a person talking: contractions, changes of pace, dry humour, a short line after a long one; 5 = a correct report; 2 = scenery and literary mood, adjectives, slogans.
- own: 9 = told in a way that belongs to this story, with something found out; 5 = the usual founder story, decently done; 2 = could be about anybody.
Return JSON: {{"hook":0-10,"story":0-10,"clarity":0-10,"how":0-10,"business":0-10,"honesty":0-10,"voice":0-10,"own":0-10,
"wrong":["A01: the exact words that the facts don't support"],"filler":["ids of lines that only take time or repeat"],"missing":["something important in the facts, or needed by a beginner, that is not told, and in which chapter it belongs"],
"drop":[numbers of whole chapters without which the film is better: they lead away from its question or only list events; mostly empty, at most 2],
"weak":[{{"chapter":number,"why":"the actual problem and exactly what to change, one or two sentences"}}] (at most 4, the worst first)}}""", best=False, temperature=.2, job="judge")
    by, sc = ai.last_model, marks(r, ("hook", "story", "clarity", "how", "business", "honesty", "voice", "own"))
    N = newcomer(doc)
    weak = [w for w in r.get("weak") or [] if isinstance(w, dict)][:4]
    lost = {}
    for x in N["lost"]:  # (what a beginner didn't understand goes to the chapter it stands in)
        for m in re.findall(r"\b([A-P])\d\d\b", x)[:1]:
            lost.setdefault(LETTERS.index(m) + 1, []).append(x)
    weak += [dict(chapter=k, why="A viewer without any previous knowledge got lost here; explain it inside the story: " + "; ".join(v[:4])) for k, v in lost.items()]
    if r.get("filler"):
        weak += [dict(chapter=LETTERS.index(m) + 1, why=f"Takes time without giving anything: {x}") for x in [str(q)[:80] for q in r["filler"]][:4] for m in re.findall(r"\b([A-P])\d\d\b", x)[:1]]
    sc["beginner"] = N["score"]
    J = dict(scores=sc, wrong=[str(x)[:200] for x in r.get("wrong") or []][:6], weak=weak, missing=[str(x)[:200] for x in r.get("missing") or []][:4], newcomer=N,
             lost=len(N["lost"]), by=by, drop=sorted({int(x) for x in r.get("drop") or [] if str(x).isdigit() and 1 < int(x) < len(doc["chapters"])})[:2])
    return dict(J, ok=passes(J))


def drop(P, J, letters):
    """Whole chapters the editor wants out are taken out (never below five; the first and the last stay). Returns {old place: new place} of those that stay."""
    O, n = P["outline"], len(P["outline"]["chapters"])
    out = [k - 1 for k in J.get("drop") or []][:max(0, n - 5)]
    stay = [i for i in range(n) if i not in out]
    J["drop"] = [k + 1 for k in out]
    if out:
        print(f"[writer] taken out: {[O['chapters'][i]['title'] for i in out]}", flush=True)
        ch = {}
        for new, i in enumerate(stay):
            ch[str(new)] = P["chapters"][str(i)]
            for m, x in enumerate(ch[str(new)], 1):
                x["id"] = f"{letters[new]}{m:02d}"
        P["chapters"] = ch
        O["chapters"] = [O["chapters"][i] for i in stay]
    return {i: new for new, i in enumerate(stay)}


def average(J):
    return sum(J["scores"].values()) / max(1, len(J["scores"]))


def passes(J):
    """(A strict beginner always names eight things. Where he still gives the whole film a 7 it is understood: on 2 Jan 2027 a script with 7.1 was written anew for
    his list, 25 questions later it stood at 6.)"""
    return min(J["scores"].values()) >= 6 and average(J) >= 7 and not J["wrong"] and (J.get("lost", 0) <= 2 or J["scores"].get("beginner", 0) >= 7)


def settle(J, doc, fx):
    """What the judge calls unsupported is decided by the fact checker with the sources in hand. (A strict judge always names something; lines the source
    check had long corrected or confirmed used to sink the whole script.)"""
    by, items, left = {x["id"]: x for x in D.lines(doc)}, [], []
    for x in J["wrong"]:
        i = next((m for m in re.findall(r"\b[A-P]\d\d\b", x) if m in by), None)
        if i:
            items.append(dict(id=i, n=len(items), line=by[i]["say"], marked=x, said_to_be="event"))
    if items:
        ls = D.lines(doc)
        at = {ln["id"]: n for n, ln in enumerate(ls)}
        near = [y for it in items for y in ls[max(0, at[it["id"]] - 3):at[it["id"]] + 3]]
        v = audit.confirm(items, audit.pool(near, fx)[:24])
        left = [it["marked"] for it in items if (v.get((it["id"], it["n"])) or dict(right=True))["right"]]
        print(f"[writer] the judge doubted {len(items)} lines, the fact checker agrees about {len(left)}", flush=True)
    return dict(J, wrong=left)


def newcomer(doc):
    """Someone clever who knows nothing about AI, software, start-ups or business, and sees no facts and no plan: only what is said."""
    r = gen(f"""You are watching a documentary. You are clever and curious, but you have never worked with software, AI, start-ups or business, and you don't know these people. You only hear this:

{spoken(doc)}

Listen to the END before you answer. Be honest about what you still did not get then. A question the film itself answers later, or raises on purpose, is not something you were lost at. Don't guess from knowledge a normal viewer wouldn't have.
Return JSON: {{"what_happened":"the story in two sentences, in your own words","how_the_money_works":"who pays for what and what is left, in your own words, or 'not clear'","lost":["line id: the word or thought that was not explained, or the jump you could not follow"],"bored":["line ids where you would have stopped watching"],"score":0-10 (how well could you follow it and tell it to a friend?)}}""", best=False, temperature=.2, max_tokens=2000, job="newcomer")
    return dict(score=marks(r, ("score",))["score"], lost=[str(x)[:180] for x in r.get("lost") or []][:8], bored=[str(x)[:60] for x in r.get("bored") or []][:6],
                retold=str(r.get("what_happened") or "")[:400], money=str(r.get("how_the_money_works") or "")[:300], by=ai.last_model)


SHORT_CRAFT = audit.guide("WRITE_A_SHORT")


def write_short(R, F, pages, les, notes, slug="", film=None, trouble=""):
    """The Short, from the facts and not from the film's script: its own idea, its own shape."""
    e = json.load(open(EX, encoding="utf-8"))
    return gen(f"""You make standalone YouTube Shorts about people and businesses in the modern AI world. Make one about {R['subject']} ({R['product']}).

{SHORT_CRAFT}

FACTS (state nothing else; every line that states something names its facts):
{F}

{HOUSE}
{'' if STORY else SHOWS}
{'' if STORY else 'REAL PAGES: ' + json.dumps(pages[:8], ensure_ascii=False)}
WHAT OUR SHORTS TAUGHT US: {les['short'] or 'nothing yet'}
WHAT PEOPLE TYPE INTO YOUTUBE ABOUT IT: {json.dumps(asked_for(slug, R)['typed'][:16], ensure_ascii=False) if slug else ''}
{f'THE OWNER ASKS: {notes}' if notes else ''}
{f'HOW THE LAST ONES WERE TOLD (choose another way): {json.dumps([dict(told_as=x["short_told_as"], opens=x["short_opens"]) for x in last_ones(slug) if x["short_opens"]], ensure_ascii=False)}' if last_ones(slug) else ''}
{f'There is also a long film, "{film}". The Short is not about that film and never mentions it; it may take another side of the subject.' if film else ''}
{f'YOUR LAST VERSION HAD THESE PROBLEMS, solve them really, not by a word here and there: {trouble}' if trouble else ''}
First choose the one thing worth telling and the way to tell it. 60 to 105 words in total (25 to 40 seconds); up to {D.SHORT_WORDS[1]} only when it would be incomplete otherwise. The first line has at most 12 words, the others 3 to 20. "act" tells the narrator how to say the line (feeling and pace), changing from line to line.
{'Pictures are chosen later by a director: write for the ear and leave them out.' if STORY else 'The picture stands upright: prefer people, crowd, money, card, lost; at most 2 scenes, no bars.'} Form of the lines: {json.dumps([{k: x[k] for k in ('say', 'act', 'facts') if k in x} if STORY else x for x in e['short']['lines'][:2]], ensure_ascii=False)}
Return JSON: {{"idea":"the one thing, in a sentence","approach":"how it is told, max 10 words","hook":"max 55 characters, the Short's title: the thing everybody knows plus what is strange about it; true, answered in the Short, no name a stranger doesn't know","home":"https address of the product's site if known","founder":"an unnamed stand-in in 12 words: a man/woman of about that age, hair, plain modern clothes","lines":[...]}}""")


def stranger(short):
    """Somebody who sees only the Short: does it stand on its own? {"ok", "score", "problems"}"""
    r = gen(f"""You scroll through YouTube Shorts and see this one. You know nothing about the subject and will not look at anything else. The title is "{short.get('hook')}". This is all that is said:

{chr(10).join(x['say'] for x in short['lines'])}

First only the first line: would your thumb stop? Then the rest: at which words would you have swiped away?
Return JSON: {{"stop":0-10 (the first line alone, heard cold, among a hundred others; 5 = I'd probably swipe),"swipe":"the exact words where you would leave, or empty","who":"who or what is it about, in your words","what":"what happened or how it works, one sentence","learned":"the one concrete thing you could tell a friend","clear":0-10,"complete":0-10 (does it finish what it began? 10 = nothing is missing),"worth":0-10 (glad you watched it, even if you never see this channel again?),"told":0-10 (does it develop and land, with a natural rhythm?),
"held_back":"something it made you curious about and then deliberately did not tell, or empty","sells":true if it feels like an advert or trailer for something else,"unexplained":["words or jumps you could not follow"],"fix":"the one change that would help most"}}""", best=False, temperature=.2, max_tokens=1500, job="short_check")
    sc = marks(r, ("clear", "complete", "worth", "told", "stop"))
    bad = [f"{k} only {v:g} of 10" for k, v in sc.items() if v < 7]
    held = str(r.get("held_back") or "").strip()
    if len(held) > 3 and held.lower() not in ("none", "nothing", "empty", "no", "n/a", "false"):
        bad.append(f"it holds something back: {held[:160]}")
    if r.get("sells") is True:
        bad.append("it feels like an advert for something else")
    if len(r.get("unexplained") or []) > 1:
        bad.append(f"not explained: {'; '.join(str(x) for x in r['unexplained'][:4])[:200]}")
    if sc["stop"] < 7:
        bad.append(f"the first line doesn't stop anybody: \"{short['lines'][0]['say'][:120]}\"; open with the strangest true thing in the whole story")
    if bad and len(str(r.get("swipe") or "")) > 4:
        bad.append(f"he would swipe away at: {str(r['swipe'])[:120]}")
    if bad and r.get("fix"):
        bad.append(f"what would help most: {str(r['fix'])[:200]}")
    return dict(ok=not bad, score=round(sum(sc.values()) / len(sc), 1), scores=sc, problems=bad, learned=str(r.get("learned") or "")[:200], by=ai.last_model)


def make_short(slug, R, F, pages, les, notes, fx, about, film=None, trouble="", tries=3):
    """Write, check against the facts, let a stranger judge, write again. The best version is kept with what is still wrong with it."""
    best, p = None, os.path.join(ROOT, "episodes", slug, "short_tries.json")
    mark, done = D.key([film, about, notes]), 0
    if os.path.exists(p):  # (the free AIs ended between two tries: the ones already made count)
        had = json.load(open(p, encoding="utf-8"))
        if had.get("mark") == mark:
            done, trouble, best = had["tries"], had["trouble"], tuple(had["best"]) if had.get("best") else None

    def note():
        if os.path.isdir(os.path.dirname(p)):
            json.dump(dict(mark=mark, tries=k + 1, trouble=trouble, best=best), open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    for k in range(min(done, tries - 1) if best else 0, tries):
        r = write_short(R, F, pages, les, notes, slug, film, trouble)
        ls, bad = tidy(r.get("lines"), "S", pages, fx)
        n = sum(len(x["say"].split()) for x in ls)
        if not D.SHORT_WORDS[0] <= n <= D.SHORT_WORDS[1]:
            bad.append(f"{n} words; at most {D.SHORT_WORDS[1]}, and enough to be complete")
        if bad and k < tries - 1:
            trouble = "; ".join(bad[:8])
            print(f"[writer] Short, try {k + 1}: {trouble[:300]}", flush=True)
            continue
        if bad:
            ls, _ = tidy(r.get("lines"), "S", pages, fx, keep_bad=True)
        if not ls:
            continue
        short = dict(hook=str(r.get("hook") or R["subject"])[:80], idea=str(r.get("idea") or "")[:240], approach=str(r.get("approach") or "")[:80], lines=ls)
        checked(slug, [ls], fx, film=about, name="audit_short.json")  # (the source check may drop a line: so the stranger judges what is left)
        n = sum(len(x["say"].split()) for x in ls)
        v = stranger(short) if n >= D.SHORT_WORDS[0] else dict(ok=False, score=0, scores={}, problems=[f"only {n} words are left after the source check"], learned="", by="")
        if n > D.SHORT_WORDS[1]:
            v = dict(v, ok=False, score=0, problems=[f"{n} words, too long"] + v["problems"])
        short["stranger"] = v
        print(f"[writer] Short, try {k + 1}: {n} words, stranger {v['score']} {v['problems'][:3]} ({v['by']})", flush=True)
        if best is None or v["score"] > best[0]["stranger"]["score"] or v["ok"]:
            best = (short, r)
        if v["ok"]:
            break
        trouble = "; ".join(v["problems"])
        note()
    if best is None:
        raise SystemExit("[writer] no usable Short")
    if os.path.exists(p):
        os.remove(p)
    return best


def asked_for(slug, R):
    """What strangers type and click about this subject (measured on YouTube, no AI): {"typed": [...], "clicked": ["views: title"]}. Kept beside the film."""
    p = os.path.join(ROOT, "episodes", slug, "asked.json")
    if os.path.exists(p):
        return json.load(open(p, encoding="utf-8"))
    from studio import demand
    out = dict(typed=[], clicked=[])
    try:
        known = re.split(r"[/(),|&]", str(R.get("product") or ""))[0].strip() or R["subject"]
        for q in (known, f"why {known}", f"how {known}", f"{known} money", R["subject"]):
            out["typed"] += [x for x in demand.asked(q, 8) if x not in out["typed"]]
        d = demand.measure(R["subject"], R.get("product") or "") or {}
        out["clicked"] = [f"{v['views']:,} views on a channel with {v['subscribers']:,} subscribers: {v['title']}" for v in d.get("videos") or []]
        if os.path.isdir(os.path.dirname(p)):
            json.dump(out, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    except Exception as e:  # noqa: BLE001 (a help, never a hurdle)
        print(f"[writer] what people look for: {type(e).__name__}", flush=True)
    return out


def package(R, F, doc, pages, les, notes, want):
    """Title, description, tags and the first idea of the thumbnails (the Short is written on its own: make_short)."""
    ls, a = D.lines(doc) or doc["short"]["lines"], asked_for(doc["slug"], R)
    script = "\n".join(ln["say"] for ln in ls)
    return gen(f"""You package films for a young YouTube channel that nobody knows yet. A film is only shown to people when strangers click it, so the packaging decides whether all the work is ever seen.
The documentary "{doc['title']}" about {R['subject']} ({R['product']}) is written. Now write: {', '.join(want)}.
FACTS: {cited(F, ls, 9000)}
THE FILM: {script[:9000]}

WHAT PEOPLE TYPE INTO YOUTUBE ABOUT IT: {json.dumps(a['typed'][:30], ensure_ascii=False) if a['typed'] else 'not known'}
WHAT STRANGERS REALLY WATCHED ABOUT IT (learn from what these titles do, never copy one): {json.dumps(a['clicked'], ensure_ascii=False) if a['clicked'] else 'not known'}
{'' if STORY else HOUSE + chr(10) + SHOWS}
{f'THE OWNER ASKS: {notes}' if notes else ''}
TITLES: 8 really different ones, 25 to 60 characters. A stranger who isn't in tech must see within the first 40 characters what it is about: the name or thing he knows, or what it does to his money, job or phone.
If he doesn't know the person's or product's name, leave the name out and say what happened. One open question or one surprising true contradiction that the film really answers. The words people use themselves: no MRR, ARR, SaaS, startup, founder, bootstrapped, indie, scaling, no ALL CAPS words, no colons, no "How X built Y". Every figure must be spoken in the film.
THUMBNAILS: 3 different ideas, 1 to 4 words each ("|" = new line; not the title again{')' if STORY else '), with one simple strong picture: a "show" as above (no bars, no page)'}. Say something the title doesn't; true, and short enough to read on a phone.
DESCRIPTION: "open": two sentences, together at most 170 characters, that name the subject at once and make a stranger want the answer (this is all he sees before "more"). "about": 70 to 130 words in plain natural sentences: what the film shows, with the names and questions people type where they fit honestly. No list of keywords, no "in this video", no advice, no request to subscribe.
TAGS: 12 to 20: the subject's names and their usual misspelling, the questions people type about it that this film answers, the wider subjects. Lower case, 1 to 5 words each, nothing the film isn't about.
HASHTAGS: exactly 3, the subject first.
Return JSON: {{"titles":["..."],"thumbs":[{{"words":"...",{'' if STORY else '"show":{...},'}"why":"..."}}],"open":"...","about":"...","tags":["..."],"hashtags":["#..."]}}""", best=not D.is_short(doc))


def spoken_figures(doc):
    return {v for x in D.lines(doc) or doc["short"]["lines"] for v in D.numbers(x["say"])}


def words_around(doc, r):
    """The description and the tags of a packaging answer, tidied; what isn't usable is left out."""
    ok, said = spoken_figures(doc), [x["say"] for x in D.lines(doc) or doc["short"]["lines"]]
    for k, least in (("open", 30), ("about", 120)):
        t = re.sub(r"\s+", " ", str(r.get(k) or "")).strip()
        if len(t) >= least:
            t = " ".join(x for x in re.split(r"(?<=[.!?])\s+", t) if D.numbers(x) <= ok and not D.false_money(x, said) and not re.search(r"\bsubscribe\b|https?:", x, re.I))
        if len(t) >= least:
            doc[k] = t[:1200]
    tags, size = [], 0
    for t in [str(x) for x in r.get("tags") or []]:
        t = re.sub(r"[<>\",#]", "", t).strip().lower()
        if 2 <= len(t) <= 40 and t not in tags and size + len(t) + 3 <= 440:  # (YouTube takes 500 characters in all; a tag with spaces counts its quotes)
            tags.append(t)
            size += len(t) + 3
    if len(tags) >= 5:
        doc["tags"] = tags
    h = list(dict.fromkeys("#" + re.sub(r"\W", "", str(x)) for x in r.get("hashtags") or [] if re.search(r"[a-z]{2}", str(x), re.I)))[:3]
    if h:
        doc["hashtags"] = h


def clicked(doc, titles):
    """A stranger sees the titles in one list with those of other channels: which would he click? The order of ours, best first."""
    if len(titles) < 2:
        return titles
    try:
        r = gen(f"""You are at home in the evening, scrolling through YouTube on your phone. You don't work in tech and know none of these channels. For each title: what do you think it is about, and how much do you want to click, 0-10? Be honest: most titles get 2 or 3. Take points off where you don't know a name or a word, where it sounds like an advert, a course or a school lesson, or where it could be about anything.
{json.dumps([dict(n=k, title=t) for k, t in enumerate(titles, 1)], ensure_ascii=False)}
Return JSON: {{"titles":[{{"n":1,"about":"...","click":0-10,"stumbles":"word or name he doesn't know, or empty"}}]}}""", best=False, temperature=.1, max_tokens=2500, job="judge")
        m = {int(x["n"]): float(x.get("click") or 0) for x in r.get("titles") or [] if str(x.get("n") or "").isdigit()}
        print("[writer] titles, as a stranger clicks:", sorted(((m.get(k, 0), t) for k, t in enumerate(titles, 1)), reverse=True)[:4], flush=True)
        return [t for _, t in sorted(enumerate(titles, 1), key=lambda x: -m.get(x[0], 0))]
    except Exception as e:  # noqa: BLE001
        print(f"[writer] the titles weren't compared ({type(e).__name__})", flush=True)
        return titles


def kind_of(slug):
    """What this video is (data/state.json): "doc_short" = only a Short, for its own sake; else a film with its Short."""
    try:
        return (json.load(open(os.path.join(ROOT, "data", "state.json"), encoding="utf-8"))["videos"].get(slug) or {}).get("kind", "long")
    except (OSError, ValueError, KeyError):
        return "long"


def site_hosts(R):
    """The subject's own sites, the most used first."""
    hosts = {}
    for c in R["claims"]:
        m = re.match(r"https://([^/]+)", c.get("url") or "")
        if m and c.get("source") == "primary":
            hosts[m[1]] = hosts.get(m[1], 0) + 1
    return [f"https://{h}/" for h, _ in sorted(hosts.items(), key=lambda x: -x[1])][:5] or ["https://www.google.com/"]


def only_short(slug, R, F, les, notes, fx, hosts, about):
    """A Short that belongs to no film."""
    pages = page_list(R, hosts[0])
    p = os.path.join(ROOT, "episodes", slug, "doc.json")
    before = (D.load(slug).get("short") or {}).get("stranger") if os.path.exists(p) else None
    short, r = make_short(slug, R, F, pages, les, notes, fx, about.replace("The film", "The Short"), trouble="; ".join((before or {}).get("problems") or []))
    home = str(r.get("home") or "")
    doc = dict(slug=slug, format="short", name=R["subject"], product=R["product"], product_url=hosts[0], home=home if home.startswith("https://") and not NO_PAGE.search(home) else hosts[0],
               title=short["hook"], question="", promise=short["idea"], recap=[], approach=short["approach"], founder=str(r.get("founder") or "a person in plain modern clothes").strip().rstrip("."),
               look=looks.OLD, chapters=[], short=short, thumbs=[])
    if (short.get("stranger") or {}).get("ok"):
        pack(R, F, doc, pages, les, notes, ["desc"], fx, about)
    finish(slug, doc, R, None, les)


def dress(slug, parts, notes=""):
    """The art director orders the pictures of the Short and the thumbnails (studio/board.py), once the words are final. When the free AIs are used up the step
    waits for them like any other; after three days it goes on without, as it was before."""
    from studio import board
    if not STORY or os.environ.get("LOCAL_LLM_URL") or not {"film", "short", "thumb"} & set(parts):
        return
    ep = os.path.join(ROOT, "episodes", slug)
    if json.load(open(os.path.join(ep, "doc_log.json"), encoding="utf-8")).get("problems"):
        return  # (these words are written again first)
    w = os.path.join(ep, "board_wait.json")
    try:
        board.make(slug, notes, parts)
        if os.path.exists(w):
            os.remove(w)
    except ai.AIUnavailable:
        n = json.load(open(w))["tries"] + 1 if os.path.exists(w) else 1
        json.dump(dict(tries=n, parts=list(parts), notes=notes), open(w, "w"))
        if n < 4:
            raise
        print("[writer] no art director for days: the pictures are made the old way", flush=True)
        os.remove(w)
    except (SystemExit, KeyError, TypeError, ValueError, AttributeError) as e:
        print(f"[writer] no picture list ({type(e).__name__}: {str(e)[:160]}): the pictures are made the old way", flush=True)


def renew(P):
    """Was this film planned and drafted by a second-best writer, and hasn't it passed? Then the best one, when it is free, plans it once from nothing;
    the better of the two versions stays. (Mending a flat draft chapter by chapter keeps its flat plan: seen on 27 Dec 2026.)"""
    return bool(P.get("chapters")) and not P.get("renewed") and not (P.get("judge") or {}).get("ok") and not ai.TOP_PEN.search(P.get("pen") or "") \
        and not os.environ.get("LOCAL_LLM_URL") and any(ai.TOP_PEN.search(m) for m in ai.models("gemini"))


def main(slug, notes="", parts=""):
    global STORY, PEN
    from studio import doc_plan
    STORY = doc_plan.look_of(slug) == "story"
    ep = os.path.join(ROOT, "episodes", slug)
    R = json.load(open(os.path.join(ep, "research.json"), encoding="utf-8"))
    fx, F, les = D.facts_of(R), facts(R), learned()
    about = f"The film is about {R['subject']} and {R['product']}."
    parts = [p for p in parts.split(",") if p]
    pp = os.path.join(ep, "doc_progress.json")
    old = D.load(slug) if os.path.exists(os.path.join(ep, "doc.json")) else None
    w = os.path.join(ep, "board_wait.json")
    if old and os.path.exists(w):  # everything is written, only the picture list was waiting for a free AI
        x = json.load(open(w))
        if not parts or set(parts) == set(x["parts"]):
            dress(slug, x["parts"], x.get("notes") or "")
            return
    if kind_of(slug) == "doc_short":
        only_short(slug, R, F, les, notes, fx, site_hosts(R), about)
        dress(slug, ["short"], notes)
        return
    if parts and not {"film", "all"} & set(parts) and old:  # only the packaging again
        pages = page_list(R, old["home"])
        pack(R, F, old, pages, les, notes, parts, fx, about)
        finish(slug, old, R, None, les)
        dress(slug, parts, notes)
        return
    P = json.load(open(pp, encoding="utf-8")) if os.path.exists(pp) else {}
    if parts:  # the film again, with the owner's note: a fresh plan
        P = {}
    keep = lambda: D.save(slug, "doc_progress.json", P)  # noqa: E731
    hosts, old_plan = site_hosts(R), None
    if renew(P):
        old_plan, P, PEN = P, {}, "top"
    while "outline" not in P:
        for k in range(3):
            try:
                O = outline(R, F, notes, les, hosts, slug)
            except ai.AIUnavailable:
                if not old_plan:
                    raise
                print("[writer] the best writer isn't free now: the draft we have is worked on", flush=True)
                P, old_plan, PEN = old_plan, None, "best"
                break
            ch = [c for c in O.get("chapters") or [] if isinstance(c, dict) and c.get("title") and c.get("turn")]
            if CHAPTERS[0] <= len(ch) <= CHAPTERS[1] and O.get("title") and O.get("founder"):
                break
        else:
            raise SystemExit("[writer] no usable outline")
        if "outline" in P:  # (the plan we had)
            break
        PEN = "best"
        for c in ch:
            c["time"] = next((t for t in D.TIMES if t in str(c.get("time"))), "morning")
            c["mood"] = next((m for m in D.MOODS if m in str(c.get("mood"))), "lift")
            w = re.search(r"\d+", str(c.get("words")))
            c["words"] = min(450, max(30, int(w.group(0)) if w else 130))
        if not str(O.get("home") or "").startswith("https://") or NO_PAGE.search(O["home"]):
            O["home"] = hosts[0]
        O["chapters"] = ch
        can = looks.choice(ROOT, slug)
        O["look"] = next((k for k in can if str(O.get("look") or "").strip().lower().startswith(k)), next(iter(can)))
        O["slug"] = slug
        P.update(outline=O, chapters={}, rounds=0, pen=ai.last_model)
        if old_plan:
            P.update(renewed=True, earlier=dict(outline=old_plan["outline"], **(old_plan.get("best") or {})))
            print(f"[writer] planned anew by {ai.last_model}: {O['title']}", flush=True)
        keep()
    O = P["outline"]
    pages = page_list(R, O["home"])
    letters = LETTERS

    def write(k, why=""):
        so_far = "\n".join(ln["say"] for i in range(k) for ln in P["chapters"].get(str(i), []))
        trouble, best = why, None
        for t in range(3):
            r = chapter(R, F, O, k, so_far, pages, les, notes, trouble)
            ls, bad = tidy(r.get("lines"), letters[k], pages, fx)
            n = sum(len(x["say"].split()) for x in ls)
            if n < 20:  # (no minimum length: only a chapter that came back all but empty is a fault)
                bad.append(f"only {n} words: the chapter isn't told")
            score = len(bad) + (20 if n < 20 else 0)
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
        return dict(slug=slug, name=R["subject"], product=R["product"], product_url=O["home"], home=O["home"], title=str(O["title"])[:95], question=O["question"], promise=str(O.get("promise") or ""), approach=str(O.get("approach") or "")[:120], length=str(O.get("length") or "")[:200],
                    recap=[str(x) for x in O.get("recap") or []][:4], founder=str(O["founder"]).strip().rstrip("."), look=O.get("look") or looks.OLD,
                    chapters=[dict(id=letters[i], title=str(c["title"])[:40], time=c["time"], mood=c["mood"], lines=P["chapters"][str(i)]) for i, c in enumerate(O["chapters"])])
    if not P["chapters"] and not os.environ.get("LOCAL_LLM_URL"):
        if any(ai.TOP_PEN.search(m) for m in ai.models("gemini")) and P.get("pen_waits", 0) < 3:  # (the first draft decides most of a film: it waits up to three times for the best writer)
            PEN = "top"
        try:
            w = whole(R, F, O, pages, les, notes)
        except ai.AIUnavailable:
            P["pen_waits"] = P.get("pen_waits", 0) + 1
            keep()
            raise
        PEN, P["pen"] = "best", ai.last_model
        w = w.get("chapters") if isinstance(w, dict) else None
        if isinstance(w, list) and len(w) == len(O["chapters"]):
            for k, c in enumerate(w):
                ls, bad = tidy(c.get("lines") if isinstance(c, dict) else None, letters[k], pages, fx)
                n = sum(len(x["say"].split()) for x in ls)
                if n >= 20 and len(bad) <= 1:
                    P["chapters"][str(k)] = tidy(c["lines"], letters[k], pages, fx, keep_bad=True)[0]
                else:
                    P.setdefault("mend", {})[str(k)] = "; ".join(bad[:8]) or f"only {n} words: the chapter isn't told"
                    P["chapters"][str(k)] = tidy(c.get("lines") if isinstance(c, dict) else None, letters[k], pages, fx, keep_bad=True)[0]
            keep()
            print(f"[writer] whole draft: {sum(len(x['say'].split()) for ls in P['chapters'].values() for x in ls)} words in {len(w)} chapters ({ai.last_model}); to mend: {P.get('mend')}", flush=True)
    for k in range(len(O["chapters"])):
        if not P["chapters"].get(str(k)) or str(k) in P.get("mend", {}):
            write(k, P.get("mend", {}).get(str(k), ""))
            P.get("mend", {}).pop(str(k), None)
            keep()
    def mend():
        """The chapters the judge sent back, one by one; what is left when the free AIs end is kept for the next day (it used to be forgotten, and judged half done)."""
        for k in sorted(P.get("todo") or {}, key=int):
            write(int(k), P["todo"][k])
            P["todo"].pop(k)
            keep()

    mend()
    while True:
        # first the sources, then the judge: he hears what will really be spoken (he used to judge lines that were corrected or dropped afterwards)
        checked(slug, [P["chapters"][str(i)] for i in range(len(O["chapters"]))], fx, P, keep, about)
        for i in range(len(O["chapters"])):
            if sum(len(x["say"].split()) for x in P["chapters"][str(i)]) < 20 and P.setdefault("thin", {}).get(str(i), 0) < 2:
                P["thin"][str(i)] = P["thin"].get(str(i), 0) + 1
                write(i, "Most of the last version was not supported by the sources. Tell this chapter with what the facts really say.")
                checked(slug, [P["chapters"][str(i)]], fx, P, keep, about)
        doc = draft()
        J = P.get("judge") if P.get("judged") == D.key([ln["say"] for ln in D.lines(doc)]) else None
        if not J:
            J = settle(judge(doc, F), doc, fx)
            J["ok"] = passes(J)
            P.setdefault("first", J)
            P["objections"] = ((P.get("objections") or []) + [str(w.get("why")) for w in J["weak"]] + [f"unsupported: {x}" for x in J["wrong"]] + [f"left out: {x}" for x in J["missing"]])[-24:]
            P.update(judge=J, judged=D.key([ln["say"] for ln in D.lines(doc)]))
            if average(J) - len(J["wrong"]) > (P.get("best") or {}).get("mark", -99):  # (a new version isn't always a better one)
                P["best"] = dict(mark=average(J) - len(J["wrong"]), chapters=json.loads(json.dumps(P["chapters"])), judge=J, plan=list(O["chapters"]))
            keep()
            print(f"[writer] judge ({J['by']}) {J['scores']} wrong: {J['wrong']} weak: {[w.get('chapter') for w in J['weak']]} lost: {J.get('lost')}", flush=True)
        if J["ok"] or P["rounds"] >= 3:
            b, e = P.get("best"), P.get("earlier") or {}
            if e.get("chapters") and not J["ok"] and (e["judge"] or {}).get("by") != J.get("by"):  # (marks only compare when the same judge gave them)
                now = P["chapters"], O
                P["chapters"], O = e["chapters"], e["outline"]
                was = draft()
                P["chapters"], O = now
                e["judge"] = settle(judge(was, F), was, fx)
                e["mark"] = average(e["judge"]) - len(e["judge"]["wrong"])
                keep()
            if e.get("chapters") and not J["ok"] and e["mark"] > max(average(J) - len(J["wrong"]), (b or {}).get("mark", -99)):
                P.update(outline=e["outline"], chapters=e["chapters"], judge=e["judge"], pen="earlier")
                O, J = P["outline"], P["judge"]
                pages = page_list(R, O["home"])
                keep()
                doc = draft()
                print(f"[writer] the plan from before was better ({average(J):.1f}): that one is kept", flush=True)
                break
            if b and not J["ok"] and b["mark"] > average(J) - len(J["wrong"]) + .01:
                P["chapters"], J = b["chapters"], b["judge"]
                O["chapters"] = b.get("plan") or O["chapters"]  # (a chapter may have been taken out since)
                doc = draft()
                P.update(judge=J, judged=D.key([ln["say"] for ln in D.lines(doc)]))  # (its marks are known: it isn't judged again on the next day)
                keep()
                print(f"[writer] an earlier version was better ({average(J):.1f}): that one is kept", flush=True)
            break
        P["rounds"] += 1
        cut, todo = drop(P, J, letters), {}
        for w in J["weak"]:
            try:
                k = cut[int(w["chapter"]) - 1]
                todo[k] = " ".join(x for x in (todo.get(k), str(w.get("why"))) if x)[:900]
            except (KeyError, TypeError, ValueError):
                pass
        for x in J["wrong"]:
            for m in re.findall(r"\b([A-P])\d\d\b", x):
                if letters.index(m) in cut:
                    todo[cut[letters.index(m)]] = (todo.get(cut[letters.index(m)], "") + f" Not supported by the facts: {x}")[:700]
        for k in sorted({cut[max(i for i in cut if i < d - 1)] for d in J["drop"]}):
            todo[k] = (todo.get(k, "") + " The chapter that came after this one was taken out of the film: end so that it leads over to the next one.").strip()
        if J.get("missing"):  # (each chapter's writer sees what is left out as a whole, and takes only what is his)
            for k in todo:
                todo[k] += " Not told anywhere yet, take it in only if it belongs in this chapter: " + "; ".join(J["missing"])
        P["todo"] = {str(k): todo[k] or "make it livelier" for k in sorted(todo) if 0 <= k < len(O["chapters"])} or {"0": "make the opening more surprising and more human"}
        keep()
        mend()
    if STORY:
        evidence(doc, pages)
    pack(R, F, doc, pages, les, notes, ["short", "title", "thumb", "desc"], fx, about)
    finish(slug, doc, R, J, les)
    study(slug, P, J, notes, O)
    dress(slug, ["film", "short", "thumb"], notes)


def study(slug, P, J, notes, O):
    """What this script teaches the next ones (studio/craft.py). Never stops a script that is done."""
    if slug.startswith("exam-"):
        return
    try:
        changed = [f"the fact checker had to change: {x['was']} -> {x['now'] or 'dropped'}" for x in P.get("audit") or [] if x.get("was")]
        craft.record(slug, P.get("first") or J, J, (P.get("objections") or []) + changed[:5], owner=notes, approach=str(O.get("approach") or ""))
        craft.learn(lambda q: gen(q, best=False, temperature=.3, max_tokens=2000, job="judge"))
    except Exception as e:  # noqa: BLE001
        print(f"[writer] nothing learned this time ({type(e).__name__}: {str(e)[:120]})", flush=True)


def checked(slug, groups, fx, P=None, keep=None, film="", name="audit.json"):
    """The source check (studio/audit.py): every line against the exact words it is based on. What it changed is kept in audit.json."""
    done = [x for g in groups for x in g if x.get("checked") == D.key(x["say"])]
    log = audit.clean(groups, fx, film=film, keep=keep)
    for g in groups:  # the ids stay in order after a line was dropped
        for i, x in enumerate(g):
            x["id"] = f"{x['id'][0]}{i + 1:02d}"
    if P is not None:
        P["audit"] = (P.get("audit") or []) + log
        keep()
        log = P["audit"]
    D.save(slug, name, log)
    print(f"[writer] source check: {sum(len(g) for g in groups) - len(done)} lines checked, {len(log)} changed or dropped", flush=True)


def pack(R, F, doc, pages, les, notes, parts, fx, about=""):
    if "short" in parts:
        doc["short"], _ = make_short(doc["slug"], R, F, pages, les, notes, fx, about, film=doc["title"])
    want = [w for p, w in (("title", "8 TITLES"), ("thumb", "3 THUMBNAIL ideas"), ("desc", "the DESCRIPTION, TAGS and HASHTAGS")) if p in parts]
    if not want:
        return
    for k in range(3):
        r = package(R, F, doc, pages, les, notes, want)
        thumbs = []
        for t in r.get("thumbs") or []:
            e = []
            if STORY and isinstance(t, dict):
                t["show"] = dict(do="desk")  # (the story engine makes the thumbnail's picture itself)
            if isinstance(t, dict) and isinstance(t.get("show"), dict):
                D.check_show(t["show"], "thumb", e)
                if not e and t["show"]["do"] not in ("page", "bars") and 1 <= len(str(t.get("words") or "").replace("|", " ").split()) <= 5:
                    thumbs.append(dict(words=str(t["words"]).upper(), show=t["show"], why=str(t.get("why") or "")[:160]))
        if "thumb" not in parts or len(thumbs) >= 2 or k == 2:
            break
        print(f"[writer] packaging, try {k + 1}: {len(thumbs)} thumbnails", flush=True)
    if "thumb" in parts and len(thumbs) >= 2:
        doc["thumbs"] = thumbs[:3]
        doc.pop("thumbnail_pick", None)
    if "title" in parts:
        t = [str(x).strip() for x in r.get("titles") or [] if 12 <= len(str(x)) <= 90]
        t = [x for x in t if D.numbers(x) <= spoken_figures(doc) and not D.false_money(x, [y["say"] for y in D.lines(doc) or doc["short"]["lines"]])] or [x for x in t if not D.numbers(x)][:1]
        if t:
            t = clicked(doc, t)
            doc["title"], doc["other_titles"] = t[0], t[:4]
    if {"title", "desc"} & set(parts):
        words_around(doc, r)
    paired(doc, "title" in parts, "thumb" in parts)


REAL_FAULTS = ("duplicate", "length", "shouting", "vague", "front-load")  # (the rest are matters of taste)


def paired(doc, title_free=True, thumbs_free=True):
    """Title and thumbnail are read together: the checker (tools/yt_agent, no AI) points out what they do to each other. Another title is taken
    only when the chosen one has a real fault more; a thumbnail that repeats the title goes when two others are left."""
    try:
        from tools.yt_agent import pipeline
        bad = lambda t, w: [i for i in pipeline.title(t, w)["issues"] if i[0] in REAL_FAULTS]  # noqa: E731
        words = [t["words"] for t in doc.get("thumbs") or []]
        if title_free and words:
            n = {t: sum(len(bad(t, w)) for w in words) / len(words) for t in dict.fromkeys([doc["title"], *(doc.get("other_titles") or [])])}
            best = min(n, key=n.get)
            if n[doc["title"]] - n[best] >= 1:
                print(f"[writer] title: \"{best}\" instead of \"{doc['title']}\" ({bad(doc['title'], words[0])[:2]})", flush=True)
                doc["title"] = best
        if thumbs_free:
            good = [t for t in doc.get("thumbs") or [] if not any(i[0] == "duplicate" for i in bad(doc["title"], t["words"]))]
            if len(good) >= 2:
                doc["thumbs"] = good
    except Exception as e:  # noqa: BLE001 (a help, never a hurdle)
        print(f"[writer] title check left out ({type(e).__name__})", flush=True)


def finish(slug, doc, R, J, les):
    fx = D.facts_of(R)
    used = [fx[f]["url"] for ln in D.lines(doc) or doc["short"]["lines"] for f in ln.get("facts") or [] if f in fx and fx[f].get("url")]
    doc["sources"] = list(dict.fromkeys(used))[:14] or doc.get("sources") or []
    doc["playbook_rules"] = les["rules"]
    doc["written"] = datetime.date.today().isoformat()
    bad = D.check(doc, R)
    if J and not J["ok"]:
        avg = sum(J["scores"].values()) / len(J["scores"])
        if avg < 6.4 or min(J["scores"].values()) < 5 or J["wrong"]:  # (a shade under the bar after 3 rounds is let through)
            bad.append(f"the judge isn't satisfied: {J['scores']}, unsupported: {J['wrong'][:2]}")
    v = doc["short"].get("stranger") or {}
    if D.is_short(doc) and v and not v["ok"]:  # (a film isn't held back by its Short: there the owner is told instead)
        bad.append(f"the Short doesn't stand on its own yet: {'; '.join(v['problems'][:4])[:300]}")
    D.save(slug, "doc.json", doc)
    D.save(slug, "storyboard.json", D.storyboard(doc))
    open(os.path.join(ROOT, "episodes", slug, "script.md"), "w", encoding="utf-8").write(D.script_text(doc))
    D.save(slug, "doc_log.json", dict(problems=bad, judge=J, short=v, words=sum(len(x["say"].split()) for x in D.lines(doc) or doc["short"]["lines"])))
    if bad and J:  # the next run works on exactly this
        p = os.path.join(ROOT, "episodes", slug, "doc_progress.json")
        P = json.load(open(p, encoding="utf-8"))
        P["rounds"] = min(P.get("rounds", 0), 1)
        P.pop("thin", None)
        P.pop("judged", None)
        for k in {b[0] for b in bad if re.match(r"[A-P]\d\d\b", b)}:
            P["chapters"].pop(str(LETTERS.index(k)), None)
        json.dump(P, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"[writer] {doc['title']}: " + ("; ".join(bad[:8]) or "ready"), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:4])
