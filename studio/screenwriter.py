"""Long-video screenwriter v2 (rebuild of 15 Dec 2026, docs/REBUILD_PLAN.md).

python studio/screenwriter.py <slug> [notes]   -> episodes/<slug>/storyboard.json + writer_log.json

No human reads the script before the film (owner, 15 Dec 2026), so the script has to pass the studio's own bar:
  1. spine     : the story plan from the research process sheets (cold open, promise, one main question,
                 7-9 chapters with a dramatic question and a turn each, voice sheets, present day, callback ending)
  2. chapters  : each written as a plain screenplay ("TONY: line [C012]"), checked in code (facts, numbers, dates,
                 banned phrases, viewer address, dialogue share, endings...) and rewritten until it passes
  3. judge     : a different AI scores the whole film on the 8-part rubric and patches weak lines; weak chapters
                 are rewritten; the film must reach an average of 7.5+, nothing below 6, policy 10
  4. layout    : beats, 2-4 shots per beat (wide / medium / close / insert / reaction) with detailed art direction
Progress is saved after every step (episodes/<slug>/writer_progress.json).
"""
import datetime
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai, variety  # noqa: E402
from studio import storyboard as SB  # noqa: E402
from studio.longform import speak_numbers, fix_shot  # noqa: E402
from studio.writer import fix_cast  # noqa: E402

TARGET_LINES = (110, 150)  # about 8-10 minutes with the film's pauses (19 Dec 2026: shorter, tighter films)
CHAPTERS = (5, 7)

CRAFT = """HOW WE WRITE (non-negotiable):
- A film, not notes. Scenes with a place, a time and people doing something. Every event is caused by the one before
  it ("but..." / "so..."), never "and then".
- Exact process: the real steps in order, the tools by name and what each was for, time taken, money spent, prices
  "at the time", what broke and what they changed. Numbers with their month or year.
- Characters speak like real people: short, specific, sometimes funny. Every line shows a want, a fear or a decision.
  The companion is the sceptic who asks "how exactly?", "what did it cost?", "why that tool?" and pushes back.
- The real person's own words: put a line in quotes with (quote) only when it is their exact words from a fact marked
  "their words". Everything else they say is dramatised and must stay true to what they did and said - never give them
  advice, opinions or claims they didn't express.
- Narrator: a storyteller, at most a third of the lines, short sentences, never an expert or adviser.
- Never talk to the viewer: no questions to "you", no "imagine", no instructions, no "you can do this too", no promises
  of money. We show what they did; viewers decide for themselves.
- Banned (sounds AI-written): testament to, pivotal, delve, tapestry, landscape, realm, embark, game-changer,
  revolutionize, unlock, harness, skyrocket, seamless, cutting-edge, supercharge, little did he know, everything
  changed, the rest is history, buckle up, let's dive in, in today's fast-paced world, at the end of the day,
  only time will tell, it's not just X it's Y, moreover, notably.
- Only facts from the FACTS list, each line that uses one cites it [C012]. No invented numbers, names, dates or events.
- Facts about the person's OTHER products stay with those products: never credit them to the film's product.
  Visual ideas are for pictures only, never facts.
- Rhythm: write for the ear. Mix short punchy lines with fuller ones (most lines 8-25 words); lines answer and push
  each other; never a string of fragments. Humour from real moments.
- Keep them watching (19 Dec 2026: viewers found pure talk-and-facts boring):
  * The first 15 seconds: a real moment at its most tense, what's at stake, and the question the film answers.
  * Stakes early: what they could lose (money, a job, years) is clear in chapter 1.
  * Every chapter turns on a "but..." and ends on an open question or a cliffhanger the next chapter pays off.
  * Dialogue only where there is feeling, conflict or a decision. Characters never recite facts to each other;
    facts go in the narration, where the screen shows them.
  * One light, human, funny moment per chapter, from the real story.
  * Never say the same thing twice. Cut any line that repeats a fact or a feeling already given.
STYLE EXAMPLE (fictional people - copy the rhythm, never the content):
NARRATOR: Phoenix, January 2024. Three hours a night, Mara fixed the claims insurers bounced back - one in six. [C001]
DEV: Three hours? For forms?
MARA: For forms that pay the clinic. Every rejected claim is money that doesn't arrive. [C002]
DEV: So what does your script actually do?
MARA: It reads the rejection code and drafts the fix. I check it, I hit send. [C004]
NARRATOR: The first version took eleven evenings. It broke on the very first scanned PDF. [C005]
DEV: And you're telling me this is worth quitting a steady job for.
MARA: I'm telling you it took my three hours down to forty minutes. [C006]"""

BANNED = re.compile(
    r"testament to|pivotal|\bdelve|tapestry|\blandscape\b|\brealm\b|\bembark|game[- ]changer|revolutioni[sz]|"
    r"\bunlock|\bharness|skyrocket|seamless|cutting[- ]edge|supercharge|little did (he|she|they) know|"
    r"everything changed|rest is history|buckle up|dive in|fast[- ]paced world|ever[- ]evolving|at the end of the day|"
    r"only time will tell|one thing is clear|\bmoreover\b|\bnotably\b|it'?s not just .{2,40}, it'?s|"
    r"without further ado|stay tuned|in this video", re.I)
VIEWER = re.compile(r"\bwould you\b|\bwhat would you\b|\bask yourself\b|\bimagine (you|if)\b|\byou (should|could|can) "
                    r"(do|try|start|build|copy)\b|\bif you'?re watching\b|\bfollow these\b|\bhere'?s how you\b|"
                    r"\bwhat will you\b|\bcould you\b.*\?$", re.I)
ADVICE = re.compile(r"\bsteal\b|\bplaybook\b|copy this|get rich|passive income|guarantee|quit your job|"
                    r"you can do (it|this) too", re.I)
VAGUE = re.compile(r"\bcountless\b|\bmassive (growth|success)\b|\ba lot of money\b|\bhuge amounts?\b", re.I)
ASK = re.compile(r"\b(how|why|what did|how much|how long|cost|exactly|which)\b.*\?", re.I)


def as_int(x, default=0):
    """Models sometimes give a number as text, a range ("18-24") or a list: take the sensible number."""
    if isinstance(x, bool):
        return default
    if isinstance(x, (int, float)):
        return int(x)
    if isinstance(x, list):
        return len(x) if x and isinstance(x[0], str) and not x[0].strip().isdigit() else \
            (as_int(x[0], default) if x else default)
    m = re.findall(r"\d+", str(x or ""))
    return int(sum(map(int, m)) / len(m)) if m else default


def as_list(x):
    if isinstance(x, list):
        return [str(i) for i in x if isinstance(i, (str, int))]
    if isinstance(x, str):
        return re.findall(r"C\d{3}", x) or [x]
    return []


def gen(prompt, **k):
    return ai.generate(prompt, strong=not os.environ.get("LOCAL_LLM_URL"), **k)


# ---------------------------------------------------------------------------------------------------------------
# research -> compact text

TAG = """Each fact below comes from {subject}'s own writing or coverage of it. {subject} makes several products;
this film is about {product}. For each fact say what it is about: "{product}", another product's name, or "person"
(their life, money, background, not one product). Facts from a yearly recap often describe other products - read
the words, don't assume. Return JSON {{"C001": "...", ...}} for every id.

{facts}"""


def tag_products(research):
    """Marks every fact with the product it is about, so another product's numbers can't drift into this story."""
    todo = [c for c in research["claims"] if "about" not in c]
    for k in range(0, len(todo), 60):
        part = todo[k:k + 60]
        facts = "\n".join(f"{c['id']} [{c.get('url', '')}]: {c['claim']}" + (f' | "{c["quote"]}"' if c.get("quote") else "")
                          for c in part)
        try:
            r = ai.generate(TAG.format(subject=research["subject"], product=research["product"], facts=facts),
                            want_json=True, max_tokens=3000, job="bulk")
        except Exception as e:
            print(f"[screenwriter] tagging: {type(e).__name__} {e}", flush=True)
            return
        for c in part:
            if isinstance(r, dict) and isinstance(r.get(c["id"]), str):
                c["about"] = r[c["id"]][:40]


def facts_text(research, ids=None, limit=60):
    cl = research["claims"]
    if ids is not None:
        want = set(ids)
        cl = [c for c in cl if c["id"] in want]
    cl = sorted(cl, key=lambda c: (c.get("date") or c.get("page_date") or "9999", c["id"]))[:limit]
    out = []
    for c in cl:
        tag = "their words" if c.get("first_person") else c["source"]
        about = c.get("about") or ""
        if about and about.lower() not in (research["product"].lower(), "person"):
            tag += f", ABOUT {about.upper()} - not {research['product']}"
        line = f"{c['id']} ({c.get('date') or 'undated'}, {tag}): {c['claim']}"
        if c.get("first_person"):
            line += f' | their words: "{c["quote"]}"'
        out.append(line)
    return "\n".join(out)


def sheets_text(research, max_chars=16000):
    parts = []
    for ph, s in research.get("sheets", {}).items():
        p = [f"## {ph.upper()}: {s.get('summary', '')}"]
        for t in s.get("timeline", [])[:10]:
            p.append(f"- {t.get('date', '')} {t.get('what', '')} {t.get('ids', [])}")
        for st in s.get("steps", [])[:10]:
            p.append(f"- step {st.get('order', '')}: {st.get('what', '')} | tool {st.get('tool', '')} "
                     f"({st.get('purpose', '')}) | {st.get('time', '')} {st.get('cost', '')} -> {st.get('result', '')} "
                     f"{st.get('ids', [])}")
        for n in s.get("numbers", [])[:8]:
            p.append(f"- number: {n.get('metric', '')} = {n.get('value', '')} ({n.get('date', '')}) {n.get('ids', [])}")
        for sb in s.get("setbacks", [])[:4]:
            p.append(f"- setback: {sb.get('what', '')} | cost: {sb.get('cost', '')} {sb.get('ids', [])}")
        for q in s.get("quotes", [])[:5]:
            p.append(f'- their words: "{q.get("text", "")}" {q.get("ids", [])}')
        parts.append("\n".join(p))
    return "\n\n".join(parts)[:max_chars]


# ---------------------------------------------------------------------------------------------------------------
# 1. spine

SPINE = """You are the head writer of "Money & Machines", premium animated documentaries about real people's journeys in
the AI era. Plan a {mins}-minute film about {name} and {product} from the research below.
{craft}

FORMAT OF THIS EPISODE (each film is built differently; follow it): {recipe}
LESSONS FROM EARLIER FILMS' VIEWERS: {lessons}
{notes}
EPISODE TEMPLATE (adapt to the format above):
cold open inside the most tense real moment (a date and a number) -> the promise of what this film shows and ONE main
question (answered only near the end) -> who they were before (a real scene) -> the trigger and the decision (what
they gave up) -> the first attempt / build, exact steps and tools -> a real setback with what it cost (midpoint jolt)
-> the fix and the build part 2 -> verified results (including something that got worse or stayed hard) -> where
they are now (dated) and what has changed since -> ending: a callback to the cold open, last words theirs if possible.

RESEARCH (process sheets per phase; ids cite facts):
{sheets}

Return JSON:
{{"title": "under 60 characters, true, specific, no clickbait",
 "promise": "one sentence: exactly what this film shows",
 "main_question": "the question the whole film answers",
 "cold_open": {{"scene": "...", "date": "...", "number": "...", "ids": ["C..."]}},
 "characters": [{{"id": "short lowercase id", "name": "Name", "real": true/false,
   "role": "the subject / their sceptical friend (fictional) / ...", "want": "...", "fear": "...",
   "speech": "how they talk: rhythm, words they use, humour", "look": "age, hair, glasses, clothes (for pictures)",
   "voice": "voice brief: age, gender, accent, energy"}}],
 "chapters": [{{"n": 1, "title": "a story beat, not 'Introduction'", "period": "YYYY-MM to YYYY-MM",
   "question": "the dramatic question of this chapter", "turn": "how it ends on 'but...' (last chapter: the payoff)",
   "place": "where the scenes happen", "ids": ["fact ids this chapter must use"], "lines": 18-30}}],
 "present_day": {{"status": "...", "date": "...", "ids": []}},
 "ending": {{"callback": "the cold-open image or line it returns to", "last_line": "..."}}}}
Rules for the plan: {ch_min}-{ch_max} chapters; total lines {l_min}-{l_max}; the build/launch chapters get at least
40% of the lines; every important dated event appears once, in time order (the cold open may jump ahead); the narrator
is "narr" (don't list it); one fictional companion at most, plus real people from the research only."""


def companion():
    """Leo, the channel's regular friend: the same name, look, voice and personality in every film (data/companion.json;
    owner 21 Dec 2026). None if the file is missing or broken (then the writer invents a friend as before)."""
    try:
        c = json.load(open(os.path.join(ROOT, "data", "companion.json"), encoding="utf-8"))
        return c if c.get("id") and c.get("name") and isinstance(c.get("design"), dict) else None
    except Exception:
        return None


def use_companion(sp):
    """The plan's fictional friend becomes Leo (whatever name the model chose); extra fictional people are dropped;
    a real person who happens to have Leo's id gets another id."""
    comp = companion()
    if not comp or not isinstance(sp, dict):
        return sp
    out, have = [], False
    for c in sp.get("characters") or []:
        if not isinstance(c, dict):
            continue
        if c.get("real"):
            if str(c.get("id", "")).lower() == comp["id"]:
                c["id"] = comp["id"] + "_" + re.sub(r"[^a-z]", "", str(c.get("name", "x")).split()[-1].lower())[:6]
            out.append(c)
        elif not have:
            have = True
            c.update(id=comp["id"], name=comp["name"], role=comp["role"], speech=comp["speech"], look=comp["look"])
            c["personality"] = comp["personality"]
            out.append(c)
    sp["characters"] = out
    return sp


def companion_rule():
    """The line added to the plan prompt so the model writes Leo in from the start."""
    c = companion()
    return ("\nThe companion is always LEO (id \"leo\", real: false), the channel's regular friend whom viewers know "
            f"from earlier films: {c['personality']}. Don't invent another friend.") if c else ""


def clean_spine(sp):
    """Make the plan well-formed whatever shape the model returned."""
    if isinstance(sp, list):
        sp = next((x for x in sp if isinstance(x, dict)), {})
    if not isinstance(sp, dict):
        sp = {}
    for k in ("cold_open", "present_day", "ending"):
        if not isinstance(sp.get(k), dict):
            sp[k] = {"scene": str(sp.get(k) or "")}
        sp[k]["ids"] = as_list(sp[k].get("ids"))
    sp["characters"] = [c for c in sp.get("characters", []) if isinstance(c, dict)] \
        if isinstance(sp.get("characters"), list) else []
    chs = [c for c in sp.get("chapters", []) if isinstance(c, dict)] if isinstance(sp.get("chapters"), list) else []
    for i, c in enumerate(chs, 1):
        c["n"] = i
        c["ids"] = as_list(c.get("ids"))
        c["lines"] = 24 if isinstance(c.get("lines"), list) else min(40, max(12, as_int(c.get("lines"), 24)))
        for k in ("title", "period", "question", "turn", "place"):
            c[k] = str(c.get(k) or "")
    sp["chapters"] = chs
    for k in ("title", "promise", "main_question"):
        sp[k] = str(sp.get(k) or "")
    return sp


def spine_problems(sp, research):
    ids = {c["id"] for c in research["claims"]}
    errs = []
    chs = sp.get("chapters", []) if isinstance(sp, dict) else []
    if not CHAPTERS[0] <= len(chs) <= CHAPTERS[1]:
        errs.append(f"{len(chs)} chapters (need {CHAPTERS[0]}-{CHAPTERS[1]})")
    total = sum(as_int(c.get("lines"), 0) for c in chs)
    if not TARGET_LINES[0] <= total <= TARGET_LINES[1] + 20:
        errs.append(f"{total} planned lines (need {TARGET_LINES[0]}-{TARGET_LINES[1]})")
    for c in chs:
        bad = [i for i in c.get("ids", []) if i not in ids]
        if bad:
            errs.append(f"chapter {c.get('n')}: unknown fact ids {bad[:5]}")
        if len([i for i in c.get("ids", []) if i in ids]) < 2:
            errs.append(f"chapter {c.get('n')}: fewer than 2 facts")
        if not c.get("question") or not c.get("turn"):
            errs.append(f"chapter {c.get('n')}: needs a dramatic question and a turn")
        if re.search(r"^(introduction|intro|conclusion|part \d)$", str(c.get("title", "")), re.I):
            errs.append(f"chapter {c.get('n')}: title is a label, not a story beat")
    periods = [str(c.get("period", ""))[:7] for c in chs[1:-1]]
    if any(a and b and b < a for a, b in zip(periods, periods[1:])):
        errs.append("chapters are not in time order")
    co = sp.get("cold_open", {}) if isinstance(sp, dict) else {}
    if not re.search(r"\d", str(co.get("number", ""))) or not co.get("ids"):
        errs.append("cold open needs a real number and its fact ids")
    build_ids = {c["id"] for c in research["claims"] if c.get("phase") in ("build", "launch", "first_product")}
    build_lines = sum(as_int(c.get("lines"), 0) for c in chs if set(c.get("ids", [])) & build_ids)
    if total and build_lines / total < 0.35:
        errs.append(f"the build/launch chapters get only {build_lines * 100 // max(1, total)}% of the lines (need 40%)")
    chars = sp.get("characters", []) if isinstance(sp, dict) else []
    if not any(c.get("real") for c in chars):
        errs.append("the real person must be a character")
    if not any(not c.get("real") for c in chars) and sp.get("_companion", "solo") != "solo":
        errs.append("add the companion: a fictional sceptical friend (with name, look, voice) who asks how exactly, "
                    "what it cost and why - the scenes are conversations with them")
    if not (sp.get("present_day", {}) or {}).get("ids"):
        errs.append("present day needs dated fact ids")
    return errs


def make_spine(research, recipe, lessons, notes):
    fmt = json.load(open(os.path.join(ROOT, "studio", "formats.json")))["dimensions"]
    rtxt = "; ".join(f"{k} = {v}: {fmt.get(k, {}).get(v, '')}" for k, v in recipe.items())
    from studio import variety
    try:  # (20 Dec 2026) what the recent films already used: titles, Short hooks, thumbnail words, places
        recent = variety.recent_films(exclude=research.get("slug"))
    except Exception:
        recent = []
    avoid = variety.avoid_text(recent)
    prompt = SPINE.format(mins=9, name=research["subject"], product=research["product"], craft=CRAFT, recipe=rtxt,
                          lessons=lessons, notes=(f"NOTES FROM THE LAST REVIEW: {notes}\n" if notes else "") + avoid,
                          sheets=sheets_text(research), ch_min=CHAPTERS[0], ch_max=CHAPTERS[1],
                          l_min=TARGET_LINES[0], l_max=TARGET_LINES[1]) + companion_rule()
    best, errs = None, ["no answer"]
    for _ in range(4):
        try:
            sp = clean_spine(gen(prompt + (f"\n\nYOUR LAST PLAN HAD THESE PROBLEMS, FIX THEM: {errs}" if best else ""),
                                 want_json=True, max_tokens=6000))
        except ai.AIUnavailable:
            raise
        except Exception as e:
            print(f"[screenwriter] spine: {type(e).__name__} {e}", flush=True)
            continue
        sp["_companion"] = "in_person" if recipe.get("companion") == "solo" else recipe.get("companion", "video_calls")
        e = spine_problems(sp, research) + variety.title_problems(sp.get("title", ""), recent)
        if best is None or len(e) < len(errs):
            best, errs = sp, e
        if not e:
            break
    if best is None:
        raise RuntimeError("no usable story plan from the model")
    print(f"[screenwriter] spine: {len(best.get('chapters', []))} chapters, problems left: {errs or 'none'}",
          flush=True)
    return best, errs


# ---------------------------------------------------------------------------------------------------------------
# 2. chapters as screenplays

CHAPTER = """{craft}

FILM: "{title}" - {promise}
MAIN QUESTION (answered only at the end): {question}
CHARACTERS (voice sheets - keep each voice consistent):
{voices}
NARRATOR: NARRATOR (storyteller; sets time and place in few words).

THE WHOLE FILM:
{outline}

STORY SO FAR:
{so_far}

WRITE CHAPTER {n}: "{ch_title}" ({period}, {place})
Dramatic question: {ch_question}
It must end on: {turn}
Next chapter will be about: {next}
{special}
Length: about {lines} lines.

FACTS for this chapter (cite them; don't reuse facts already told unless it's a deliberate callback):
{facts}

Write the chapter as a screenplay, one line per row, nothing else:
CAPTION: <date · place>            (only when time or place changes; at most 2)
NARRATOR: <line> [C012]
{example_name}: <line> [C033, C040]
{example_name} (thinking): <line>
{example_name} (quote): "<their exact words>" [C044]
Numbers as digits ($1,400, 2023). Cite the facts each line relies on in [brackets]."""

LINE_RE = re.compile(r"^\s*\**([A-Za-z][A-Za-z .'\-]{0,30}?)\**\s*(?:\((thinking|quote)\))?\s*:\s*(.+?)\s*$")


def parse_screenplay(text, name_to_id):
    rows, captions = [], []
    for raw in text.splitlines():
        m = LINE_RE.match(raw)
        if not m:
            continue
        who, mode, body = m.group(1).strip().upper(), m.group(2), m.group(3)
        if who == "CAPTION":
            captions.append((len(rows), body.strip(" []")))
            continue
        cites = re.findall(r"C\d{3}", " ".join(re.findall(r"\[([^\]]*)\]", body)))
        body = re.sub(r"\s*\[[^\]]*\]\s*", " ", body).strip()
        body = re.sub(r"\s+([.,!?;:])", r"\1", body)
        tail = re.search(r"\s*\((thinking|quote)\)\s*[.!?]?\s*$", body)  # 'Tony: "..." (quote).'
        if tail:
            mode = mode or tail.group(1)
            body = body[:tail.start()].strip()
            if mode == "quote":
                body = body.strip('"“” ')
                body = body if body[-1:] in ".!?" else body + "."
        if not body:
            continue
        rows.append({"who": who, "spk": name_to_id.get(who), "mode": mode, "line": body.strip(), "src": cites})
    return rows, captions


NARR_EX, CHAR_EX = 0.6, 0.75
MULT = {"k": 1e3, "thousand": 1e3, "m": 1e6, "mm": 1e6, "million": 1e6, "b": 1e9, "bn": 1e9, "billion": 1e9}


def numbers_of(text):
    """Numbers that make a claim, normalised so "$1.2M", "1.2 million" and "1,200,000" match. Small bare counts
    (<= 12) and years are skipped; with a currency sign or a multiplier ("$5", "9 thousand") they are kept."""
    out = set()
    for cur, n, mult, cur2 in re.findall(r"([$€£]|\b(?:US|A)\$)?\s?(\d[\d,]*(?:\.\d+)?)\s?(k|thousand|mm|m|million|bn|b|billion)?\b"
                                         r"(\s?(?:dollars|usd|euros|pounds|bucks))?", text or "", re.I):
        cur = cur or cur2
        v = n.replace(",", "")
        try:
            f = float(v)
        except ValueError:
            continue
        if mult:
            f *= MULT[mult.lower()]
        elif not cur and (f <= 12 or (1900 <= f <= 2100 and "." not in v)):
            continue
        out.add(f"{f:.6g}")
    return out


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


REAL_NAMES = {}  # char id -> first name of real people (filled in write())


def chapter_problems(rows, ch, research, used, last, avoid=()):
    """[(weight, text)] - weight 3 = must fix, 1 = should fix. avoid: plan texts that must not be read out."""
    by_id = {c["id"]: c for c in research["claims"]}
    p = []
    target = as_int(ch.get("lines"), 24)
    if len(rows) < 0.7 * target:
        p.append((3, f"too short: {len(rows)} lines, the plan needs about {target}"))
    if len(rows) > 1.5 * target:
        p.append((1, f"too long: {len(rows)} lines for about {target}"))
    unknown = sorted({r["who"] for r in rows if not r["spk"]})
    if unknown:
        p.append((3, f"unknown speakers {unknown}: use only the characters listed"))
    narr = sum(1 for r in rows if r["spk"] == "narr")
    if rows and narr / len(rows) > 0.4:
        p.append((1, f"narrator has {narr} of {len(rows)} lines: let the characters carry the scenes"))
    asks = sum(1 for r in rows if r["spk"] not in ("narr", None) and ASK.search(r["line"]))
    if len(rows) >= 12 and asks < 2:
        p.append((1, "nobody asks how / why / what it cost: the companion should press for specifics"))
    short = sum(1 for r in rows if len(r["line"].split()) < 6)
    if rows and short / len(rows) > 0.35:
        p.append((1, f"{short} of {len(rows)} lines are fragments under 6 words: write fuller lines that flow (8-25 "
                     "words), answer and push each other"))
    years = [int(y) for r in rows for y in re.findall(r"\b(19\d\d|20\d\d)\b", r["line"])]
    per = re.findall(r"(19\d\d|20\d\d)", str(ch.get("period", "")))
    for r in rows:
        ln = r["line"]
        if BANNED.search(ln):
            p.append((3, f'cliché "{BANNED.search(ln).group(0)}" in: {ln[:70]}'))
        if VIEWER.search(ln) or (r["spk"] == "narr" and re.search(r"\byou\b", ln, re.I) and ln.rstrip().endswith("?")):
            p.append((3, f"talks to the viewer: {ln[:70]}"))
        if ADVICE.search(ln):
            p.append((3, f"advice / money-promise framing: {ln[:70]}"))
        if VAGUE.search(ln) and not re.search(r"\d", ln):
            p.append((1, f"vague (give the number): {ln[:70]}"))
        if re.search(r"[Ѐ-ӿ؀-ۿऀ-ॿ぀-ヿ㐀-鿿가-힯]", ln):
            p.append((3, f"not English: {ln[:40]}"))
        if len(ln.split()) > 45:
            p.append((1, f"line too long ({len(ln.split())} words): {ln[:50]}"))
        nums = numbers_of(ln)
        if nums:
            src = " ".join(f"{by_id[i]['claim']} {by_id[i]['quote']}" for i in r["src"] if i in by_id)
            have = numbers_of(src)
            miss = [n for n in nums if n not in have]
            if not r["src"]:
                p.append((3, f"numbers without a cited fact: {ln[:70]}"))
            elif miss:
                p.append((3, f"numbers {miss} are not in the cited facts {r['src']}: {ln[:60]}"))
        bad = [i for i in r["src"] if i not in by_id]
        if bad:
            p.append((3, f"cites facts that don't exist {bad}"))
        if r["mode"] == "quote" or re.match(r'^\s*["“]', ln):
            if re.search(r":\s*[\"”]?\s*$|https?://|\.com\b|[\U0001F300-\U0001FAFF]|\.\.\.", ln):
                p.append((1, f"quote must be a complete spoken sentence (no trailing colon, link or emoji): {ln[:60]} - "
                             "pick a cleaner part of their words or say it as a normal line"))
        real_first = REAL_NAMES.get(r["spk"])
        if real_first and re.search(rf"\b{re.escape(real_first)}\b", ln) and r["mode"] != "quote":
            p.append((1, f"{real_first} talks about himself in the third person: {ln[:60]}"))
        if r["mode"] == "quote":
            said = norm(ln.strip('"“”').rstrip(".!?"))  # every word must be theirs, not just the start
            ok = bool(said) and any(by_id.get(i, {}).get("first_person") and said in norm(by_id[i]["quote"])
                                    for i in r["src"])
            if not ok:
                p.append((3, f"(quote) must be their exact words from a 'their words' fact: {ln[:60]}"))
    if per and years and not last:
        lo, hi = int(per[0]), int(per[-1])
        off = [y for y in years if not lo - 1 <= y <= hi + 1]
        if off:
            p.append((1, f"years {sorted(set(off))} are outside this chapter's period {ch.get('period')}: keep the "
                         "story in time order"))
    reused = sorted({i for r in rows for i in r["src"]} & used)
    if len(reused) > 3:
        p.append((1, f"retells facts from earlier chapters {reused[:6]}: move forward instead"))
    cited = {i for r in rows for i in r["src"]}
    planned = [i for i in ch.get("ids", []) if i in by_id]
    if planned and len(set(planned) & cited) < 0.5 * len(planned):
        p.append((1, f"uses only {len(set(planned) & cited)} of the {len(planned)} planned facts"))
    if not last and rows and not any(re.search(r"\bbut\b|\?|\.\.\.$|—$", r["line"], re.I) for r in rows[-2:]):
        p.append((1, "doesn't end on a turn ('but...' or an open question between the characters)"))
    for a in avoid:
        if a and any(len(norm(a)) > 30 and norm(a)[:60] in norm(r["line"]) for r in rows):
            p.append((3, f"reads the plan out loud ('{a[:50]}...'): show it in a scene instead"))
    seen = set()
    for r in rows:
        k = norm(r["line"])
        if k in seen:
            p.append((1, f"repeated line: {r['line'][:50]}"))
        seen.add(k)
    return p


def score(problems, rows, target):
    s = sum(w for w, _ in problems)
    return s + (100 if len(rows) < 0.5 * target else 0)


LEARNED_CH = ""  # set by write(): what the chapter writer must follow from the playbook and our viewers
KNOBS = None  # set by write(): the style settings this film is made with (engine/style.py), frozen with its plan


def write_chapter(sp, research, ch, so_far, used, voices, outline, name_to_id, last, nxt, notes=""):
    ex_name = next((c["name"].upper() for c in sp["characters"] if c.get("real")), "TONY")
    special = ""
    if ch["n"] == 1:
        co = sp.get("cold_open", {})
        special = (f"This chapter OPENS WITH THE COLD OPEN: {co.get('scene')} ({co.get('date')}, {co.get('number')}, "
                   f"facts {co.get('ids')}). Then let the characters make clear what this story will show (in their own "
                   f"words, never reading this sentence): {sp.get('promise')}")
    if last:
        pdy, end = sp.get("present_day", {}), sp.get("ending", {})
        special = (f"This is the LAST chapter: where they are now ({pdy.get('date')}: {pdy.get('status')}, facts "
                   f"{pdy.get('ids')}), what has changed since, answer the main question, and end on the callback: "
                   f"{end.get('callback')} - last line: {end.get('last_line')}")
    if LEARNED_CH:  # line-level rules learned from viewers and the niche (frozen when the film's plan was made)
        special += f"\n{LEARNED_CH}"
    if notes:
        special += f"\nEDITOR'S NOTES FOR THIS CHAPTER: {notes}"
    ids = list(dict.fromkeys(ch.get("ids", []) + (sp.get("cold_open", {}).get("ids", []) if ch["n"] == 1 else [])
                             + (sp.get("present_day", {}).get("ids", []) if last else [])))
    near = [c["id"] for c in research["claims"] if c["id"] not in used and c["id"] not in ids
            and str(c.get("date", ""))[:4] in str(ch.get("period", ""))][:15]
    prompt = CHAPTER.format(craft=CRAFT, title=sp["title"], promise=sp.get("promise", ""),
                            question=sp.get("main_question", ""), voices=voices, outline=outline,
                            so_far=so_far or "(this is the start)", n=ch["n"], ch_title=ch["title"],
                            period=ch.get("period", ""), place=ch.get("place", ""), ch_question=ch.get("question", ""),
                            turn=ch.get("turn", ""), next=nxt, special=special, lines=ch.get("lines", 24),
                            facts=facts_text(research, ids + near, limit=45), example_name=ex_name)
    target = as_int(ch.get("lines"), 24)
    best, draft, probs = None, None, []
    for rnd in range(4):
        ask = prompt if draft is None else (
            prompt + "\n\nYOUR DRAFT:\n" + draft + "\n\nTHE EDITOR FOUND THESE PROBLEMS. Rewrite the whole chapter "
            "fixing every one of them, keep what works:\n" + "\n".join(f"- {t}" for _, t in probs[:20]))
        try:
            draft = gen(ask, max_tokens=5000)
        except ai.AIUnavailable:
            raise
        except Exception as e:
            print(f"[screenwriter] chapter {ch['n']}: {type(e).__name__}", flush=True)
            continue
        rows, caps = parse_screenplay(draft, name_to_id)
        probs = chapter_problems(rows, ch, research, used, last,
                                 avoid=(sp.get("promise", ""), sp.get("main_question", ""), ch.get("question", "")))
        sc = score(probs, rows, target)
        print(f"[screenwriter] chapter {ch['n']} round {rnd + 1}: {len(rows)} lines, score {sc} "
              f"({sum(1 for w, _ in probs if w == 3)} must-fix) [{ai.last_model}]", flush=True)
        if best is None or sc < best[0]:
            best = (sc, rows, caps, probs, draft)
        if not any(w == 3 for w, _ in probs) and sc <= 3:
            break
    return best


# ---------------------------------------------------------------------------------------------------------------
# 3. judge (a different model family scores and patches)

RUBRIC = """You are the executive producer of a premium documentary YouTube channel. Judge this film script hard.
The facts were researched from real, dated sources (the person's own posts, changelogs, interviews) and verified;
some are newer than your training data (products and model names from the last two years, up to {today}, are real). Each line shows the
facts it cites. Judge grounding ONLY against those facts: flag a line if it says more than or differently from its
cited facts, mixes in facts about a different product, or contradicts another line - never because a product or
model name is unfamiliar to you.
Score 1-10 each:
1 factual grounding (numbers sourced & dated, nothing invented, real quotes)
2 hook and promise (cold open in a real scene, promise delivered)
3 causality and tension (but/therefore, a real low point, chapters turn, the main question is answered)
4 process specificity (tools, steps, costs, times: you could follow the decisions)
5 character and scene (wants, fears, real dialogue, humour, scenes not summaries)
6 voice and originality (no clichés, nothing generic, distinct voices)
7 present-era relevance (dated present day, what changed since)
8 pull (would a viewer keep watching to the end: a fast start, open questions, cliffhangers, no repeated
  information, no stretch of people just trading facts)
9 policy (no advice or money promises to viewers, no words put in the real person's mouth they wouldn't say, narrator
  not an expert) - 10 or fail
Then give up to 15 line patches that would most improve it (rewrite a line, keep its meaning true to the facts; you
may not add numbers), and name the weakest chapters with concrete notes.
Return JSON {"scores": {"grounding": n, "hook": n, "causality": n, "process": n, "character": n, "voice": n,
"present": n, "pull": n, "policy": n}, "patches": [{"id": "B07", "line": "new line", "why": "..."}],
"weak_chapters": [{"n": 3, "notes": "..."}], "verdict": "one paragraph"}"""


def rubric(today=None):
    """The judge's brief with today's date (never a fixed year: the judge must accept products newer than itself)."""
    return RUBRIC.replace("{today}", (today or datetime.date.today()).strftime("%B %Y"))


def script_for_judge(chapters, chars, research=None):
    out = []
    by_id = {c["id"]: c for c in (research or {}).get("claims", [])}
    cited = []
    for ch, rows in chapters:
        out.append(f"\n## Chapter {ch['n']}: {ch['title']}")
        for r in rows:
            who = (chars.get(r["spk"], {}) or {}).get("name") or "Narrator"
            mark = {"thinking": " (thinking)", "quote": " (real quote, shown as such on screen)"}.get(r["mode"], "")
            out.append(f"{r['id']} {who}{mark}: {r['line']}"
                       + (f" [{', '.join(r['src'])}]" if r.get("src") else ""))
            cited += [i for i in r.get("src", []) if i in by_id and i not in cited]
    if cited:
        out.append("\n## FACTS CITED (verified research)")
        main = (research or {}).get("product", "")
        for i in cited:
            c = by_id[i]
            about = c.get("about") or ""
            out.append(f"{i} ({c.get('date') or c.get('page_date') or 'undated'}"
                       + (f", about {about}" if about and about.lower() != main.lower() else "") + f"): {c['claim']}"
                       + (f' | their words: "{c["quote"]}"' if c.get("quote") else ""))
    return "\n".join(out)


def judge(text):
    try:
        r = ai.generate(rubric() + "\n\nSCRIPT:\n" + text[:60000], want_json=True, max_tokens=4000, job="judge")
    except ai.AIUnavailable:
        raise
    except Exception as e:
        print(f"[screenwriter] judge: {type(e).__name__} {e}", flush=True)
        return None
    if isinstance(r, list):
        r = next((x for x in r if isinstance(x, dict)), {})
    sc = r.get("scores", {}) if isinstance(r, dict) else {}
    vals = []
    for v in sc.values():
        try:
            vals.append(float(v))
        except (TypeError, ValueError):
            pass
    r["average"] = round(sum(vals) / len(vals), 2) if vals else 0
    r["min"] = min(vals) if vals else 0
    r["judge_model"] = ai.last_model
    return r


def passes(j):
    try:
        return j and j["average"] >= 7.5 and j["min"] >= 6 and float(j["scores"].get("policy", 0)) >= 10
    except (TypeError, ValueError, KeyError):
        return False


# ---------------------------------------------------------------------------------------------------------------
# 4. layout: beats and shots

LAYOUT = """You are the director and storyboard artist of a premium anime documentary (polished modern anime
illustration, cinematic). Turn this chapter's lines into beats and shots.
- A beat = 1-4 consecutive lines in one place/moment. Every line is in exactly one beat, in order.
- Each beat has 1-3 shots that cut on the lines: an establishing wide when a place first appears, medium shots, close-ups
  for emotion, inserts (hands on a keyboard, a screen glow, a receipt, a coffee cup), and reaction shots of the
  listener. Average about one new picture every 3-4 seconds (a line is about 4 seconds). Vary angles; never the same
  shot twice in a row.
- Reuse a shot id from the LIBRARY when the same place and framing returns; otherwise define a new one. Define AT MOST
  {cap} new shots for this chapter (pictures are costly to paint): reuse your own new shots across beats and use
  the library.
- New shot prompts: 40-80 words of concrete art direction: who (as {{charid}}) doing what, pose and expression matching
  the line, setting details, time of day and light, colour mood, camera angle and lens (low angle, over-the-shoulder,
  35mm wide, close-up), generous headroom. Screens and signs show no readable text. No real logos.
- "who": the character id in the shot, or null for places/objects. "cam": push, pull, panr, panl, rise or still.
- mood per beat: intro, low, lift, build, hype, tension, grind, climb, outro.
CHARACTERS: {chars}
LIBRARY (existing shots): {library}
LINES:
{lines}
CAPTIONS (time/place cards, show on the first beat after them): {captions}
Use exactly the line ids above (they start with {first}) and new shot ids starting with "{sp}".
Return JSON {{"beats": [{{"lines": ["{first}", "{second}"], "shots": ["{sp}01", "{sp}02"], "mood": "build",
"caption": "optional"}}], "new_shots": {{"{sp}01": {{"prompt": "...", "who": "<char id or null>", "cam": "push"}}}}}}"""


def layout(ch, rows, caps, chars, library, prefix, size=10):
    """Lays out a chapter in batches of up to `size` lines (the fast model drops lines from long batches)."""
    beats, new_all = [], {}
    for k in range(0, len(rows), size):
        part = rows[k:k + size]
        cap_part = [(i - k, c) for i, c in caps if k <= i < k + size or (k == 0 and i == 0)]
        b, n = _layout(ch, part, cap_part, chars, dict(library, **new_all), prefix,
                       cap=max(3, round(len(part) / 2.6)))
        beats += b
        new_all.update(n)
    return beats, new_all


def _layout(ch, rows, caps, chars, library, prefix, cap):
    lines = "\n".join(f"{r['id']} {(chars.get(r['spk'], {}) or {}).get('name') or 'Narrator'}: {r['line']}" for r in rows)
    capt = "; ".join(f"before {rows[i]['id'] if i < len(rows) else 'end'}: {c}" for i, c in caps) or "none"
    lib = "; ".join(f"{k}: {v['prompt'][:70]}" for k, v in list(library.items())[-40:]) or "empty"
    ch_desc = "; ".join(f"{k} = {v.get('name') or 'Narrator'} ({v.get('desc', '')[:60]})" for k, v in chars.items())
    ids = [r["id"] for r in rows]
    for attempt in range(4):
        try:
            r = gen(LAYOUT.format(chars=ch_desc, library=lib, lines=lines, captions=capt, cap=cap, first=ids[0],
                                  second=ids[1] if len(ids) > 1 else ids[0], sp=prefix.lower()), want_json=True,
                    max_tokens=6000, job="layout")
        except ai.AIUnavailable:
            raise
        except Exception as e:
            print(f"[screenwriter] layout {ch['n']}: {type(e).__name__}", flush=True)
            continue
        if isinstance(r, list):
            r = next((x for x in r if isinstance(x, dict)), {})
        new, rename = {}, {}
        for k, v in list((r.get("new_shots") or {}).items())[:cap + 2]:
            if isinstance(v, dict) and v.get("prompt"):
                kid = k
                if not k.startswith(prefix.lower()) or k in library or k in new:  # never overwrite an existing shot
                    n = len(library) + len(new) + 1
                    while f"{prefix.lower()}{n:02d}" in library or f"{prefix.lower()}{n:02d}" in new:
                        n += 1
                    kid = f"{prefix.lower()}{n:02d}"
                    rename[k] = kid
                v["who"] = v.get("who") if v.get("who") in chars else None
                new[kid] = fix_shot({"prompt": str(v["prompt"]), "who": v["who"], "cam": v.get("cam", "push"),
                                     "fx": v.get("fx", [])})
        known = set(library) | set(new)
        raw_beats = [b for b in (r.get("beats") or []) if isinstance(b, dict)] if isinstance(r.get("beats"), list) else []
        if raw_beats and not any(x in ids for b in raw_beats for x in b.get("lines", [])) and \
                sum(len(b.get("lines", [])) for b in raw_beats) == len(ids):
            k = 0  # the model used made-up line ids but the right number of lines: map them in order
            for b in raw_beats:
                n = len(b.get("lines", []))
                b["lines"] = ids[k:k + n]
                k += n
        beats, placed = [], []
        for b in raw_beats:
            bl = [x for x in b.get("lines", []) if x in ids and x not in placed]
            bs = [rename.get(x, x) for x in b.get("shots", [])]
            bs = [x for x in bs if x in known or x in new][:3]
            if not bl or not bs:
                continue
            placed += bl
            beat = {"lines": bl, "shots": bs, "mood": b.get("mood") if b.get("mood") in SB.MOODS else "build"}
            if b.get("caption"):
                beat["caption"] = str(b["caption"])[:60]
            beats.append(beat)
        missing = [x for x in ids if x not in placed]
        if beats and (len(missing) <= max(2, len(ids) // 4) or attempt == 3):  # a few forgotten lines join the beat before them
            for x in missing:
                i = ids.index(x)
                prev = next((b for b in reversed(beats) if any(ids.index(y) < i for y in b["lines"])), beats[0])
                prev["lines"] = sorted(prev["lines"] + [x], key=ids.index)
            placed = [x for b in beats for x in b["lines"]]
        if sorted(placed, key=ids.index) == ids:
            for b in beats:
                b["lines"] = sorted(b["lines"], key=ids.index)
            beats.sort(key=lambda b: ids.index(b["lines"][0]))
            return beats, new
        print(f"[screenwriter] layout {ch['n']} try {attempt + 1}: placed {len(placed)}/{len(ids)} lines", flush=True)
    raise RuntimeError(f"chapter {ch['n']}: no complete layout")


# ---------------------------------------------------------------------------------------------------------------
# 4b. layout for the cartoon style (owner, 18 Dec 2026): scenes on painted empty sets, acted by drawn characters

LAYOUT_CARTOON = """You are the director of an animated documentary drawn as a 2D cartoon: the characters are
drawn cut-out figures who act on painted, EMPTY sets (the sets never contain people). Stage this chapter's lines.
- A scene = 1-6 consecutive lines in one place and moment. Every line is in exactly one scene, in order.
- "set": a set id from the LIBRARY when the story is in the same place again (same room, same time of day),
  otherwise a NEW set. At most {cap} new sets for this chapter. A new set's prompt: 25-50 words describing the EMPTY
  place, its era and objects, time of day and light; wide view at standing eye level with open floor space in the
  middle; no people, no posters or photos of people, screens blank, no readable text, no logos or brand names.
  The characters' desk, chair and laptop are DRAWN separately: never put a desk, laptop or chair in the middle of
  a new set (describe the room around them). Make each place clearly different: whose place it is, the era, the
  city, the furniture and colours (a cramped student bedroom, a glossy corporate office, a cafe). Never make a
  second set for a place already in the LIBRARY: reuse its id. Keep the eye fresh: aim for 2-3 different places per
  chapter. Conversations can happen in believable everyday places (a cafe, a co-working space, a street, a park
  bench, a kitchen) as long as nothing pretends a real event happened that didn't. "light": night, evening, day, dim or office.
- "who": the characters on stage and where: left, right, centre, back_left, back_right, desk (seated at a desk with a
  laptop), desk_left, desk_right. Add " young" for a younger version of them (a flashback). The person the narrator
  talks about should usually be on stage, doing what is described. Everyone who SPEAKS in the scene must be on
  stage (a friend who talks is there, standing or at a desk). At most 3 people. Show what is happening with clear
  actions the viewer can read at a glance: typing when building, call when on the phone, read when studying
  something, celebrate at a win, slump when exhausted, scratch when puzzled.
- "acts": for each line, 1-3 gestures for the SPEAKER (for narration: for the first person in "who"), from: {poses}.
  Match the words: explain/explain2/open while explaining, point at something or someone, think while unsure,
  shrug at doubt, cross for scepticism, worried/facepalm at trouble, celebrate at a win, type at a desk, phone,
  wave to greet.
- "moods": the speaker's face for each line, from: {moods}. "react": a listener's face when it matters,
  e.g. {{"{first}": {{"<char id>": "worried"}}}}.
- "enter": characters who walk into the scene at its start (optional). "screen": what desk laptops show: chart,
  code, blank, or phone (a person holds a phone).
- "insert" (optional, only for a scene of 1-2 lines): a full-screen object instead of the actors, when a number, a
  date or a message is the point: {{"kind": "number"|"date"|"text"|"phone"|"chart"|"code", "value": "short text"}}.
  The value must come from those lines (same numbers). Use it rarely (at most 2 per chapter).
- "shows": SHOW what the narration says, so the screen keeps changing (viewers leave when people only talk). For
  most narration lines (at least {gshare}% of them) and for dialogue lines where a number, a plan or a result is
  the point, add an animated graphic: {{"kind": ..., "value": "...", "label": "...", "items": [...]}}. Kinds:
  chart_up / chart_down (value = the number it reaches, label = what it measures), counter (a big number counting
  up: value = "$22,000", label = "in 7 days"), timeline (items = 2-4 dated steps), versus (items = the two sides),
  steps (items = 2-4 things done, in order), app (a generic chat-app window while someone builds or uses an AI tool),
  map (items = from place, to place), icon (value = one of: {icons}; label = 1-4 words) for metaphors: rocket for
  a launch, coins/cash for money, fire for stress or burning cash, bug for something broken, idea, clock for time
  pressure, storm for a setback, trophy for a win, deal for a sale or partnership, mail for launches/emails, warning,
  heart for fans, users for customers, laptop for building, down for a drop. Numbers only from that line. Words
  short (labels up to 5 words, items up to 4 words). Never the same kind twice in a row.
{extras}- "music" per scene: intro, low, lift, build, hype, tension, grind, climb, outro. "caption" (optional): a time/place
  card such as "Singapore, 2019".
CHARACTERS: {chars}
LIBRARY (existing sets): {library}
LINES:
{lines}
CAPTIONS (time/place cards, show on the first scene after them): {captions}
Use exactly the line ids above (they start with {first}) and new set ids starting with "{sp}".
Return JSON {{"scenes": [{{"lines": ["{first}", "{second}"], "set": "{sp}01", "who": {{"<char id>": "desk"}},
"acts": {{"{first}": ["type", "think"]}}, "moods": {{"{first}": "focused"}}, "react": {{}}, "enter": [],
"shows": {{"{first}": {{"kind": "counter", "value": "$1,000", "label": "first month"}}}},
"screen": "chart", "insert": null, "effects": {{}}, "props": {{}}, "transition": "", "music": "build",
"caption": ""}}],
"new_sets": {{"{sp}01": {{"prompt": "...", "light": "night"}}}}}}"""
LAYOUT_VERSION = "4"  # (a change here re-stages every film's scenes on its next draft)
SET_TAIL = (" Wide view at standing eye level with open floor space in the middle. Nobody in the scene: no people, "
            "no posters or photos of people. Screens blank, no readable text, no logos.")
STOP_SET = set(re.findall(r"[a-z]{4,}", SET_TAIL.lower())) | {
    "empty", "with", "room", "there", "that", "light", "view", "level", "floor", "space", "middle", "nobody"}


def similar(a, b, cut=0.5):
    """Two set descriptions of (nearly) the same place?"""
    wa = set(re.findall(r"[a-z]{4,}", a.lower())) - STOP_SET
    wb = set(re.findall(r"[a-z]{4,}", b.lower())) - STOP_SET
    return bool(wa and wb) and len(wa & wb) / len(wa | wb) >= cut


def place_of(prompt):
    """The place a set shows: its first sentence (\"A cramped student bedroom in Ho Chi Minh City, 2021.\")."""
    return re.sub(r"[^a-z0-9 ]", "", prompt.split(".")[0].lower()).strip()


def usable_trailer(tr, ids):
    """A trailer section the cutter can use: a hook and segments of known line ids in a known layout."""
    if not isinstance(tr, dict) or not isinstance(tr.get("hook"), str) or not tr["hook"].strip():
        return False
    segs = tr.get("segments")
    return isinstance(segs, list) and bool(segs) and all(
        isinstance(g, list) and len(g) >= 2 and isinstance(g[0], list) and g[0] and g[1] in ("call", "crop", "full")
        and all(isinstance(i, str) and i in ids for i in g[0]) for g in segs)


def merge_same_places(sb):
    """Sets that describe the same place (same first sentence) become one set, so a room looks the same every time
    we return to it (lit as it was painted)."""
    first, remap = {}, {}
    for sid, s in sb["shots"].items():
        if not s.get("set"):
            continue
        key = place_of(str(s.get("prompt") or ""))
        if not key:  # (no description: we can't tell where it is, so it is never merged with another such set)
            continue
        if key in first:
            remap[sid] = first[key]
        else:
            first[key] = sid
    short = sb.get("short") if isinstance(sb.get("short"), dict) else {}
    for b in sb["beats"] + [x for x in short.get("beats") or [] if isinstance(x, dict)]:  # (the Short's own scenes
        if b.get("shots") and b["shots"][0] in remap:                                  #  use the same sets)
            b["shots"] = [remap[b["shots"][0]]] + b["shots"][1:]
    for sid in remap:
        sb["shots"].pop(sid, None)
    return sb


def digits(text):
    return set(re.findall(r"\d[\d,.]*\d|\d", text or ""))


def layout_cartoon(ch, rows, caps, chars, library, prefix, size=10):
    """Like layout(), for the cartoon style: returns (beats with a "scene" each, new sets as shots)."""
    beats, new_all = [], {}
    for k in range(0, len(rows), size):
        part = rows[k:k + size]
        cap_part = [(i - k, c) for i, c in caps if k <= i < k + size or (k == 0 and i == 0)]
        b, n = _layout_cartoon(ch, part, cap_part, chars, dict(library, **new_all), prefix,
                               cap=2 if len(part) > 4 else 1)
        beats += b
        new_all.update(n)
    return beats, new_all


def name_in(x, names):
    """x is one of these names (a list or dict from the model is never a name, and would crash a set lookup)."""
    return isinstance(x, str) and x in names


def _layout_cartoon(ch, rows, caps, chars, library, prefix, cap):
    from engine.cartoon_spec import INSERTS, MOOD_NAMES, POSE_NAMES, SPOTS, LIGHTS
    from engine import shows as SH
    lines = "\n".join(f"{r['id']} {(chars.get(r['spk'], {}) or {}).get('name') or 'Narrator'}: {r['line']}" for r in rows)
    capt = "; ".join(f"before {rows[i]['id'] if i < len(rows) else 'end'}: {c}" for i, c in caps) or "none"
    lib = "; ".join(f"{k}: {v['prompt'][:90]}" for k, v in list(library.items())[-40:]) or "empty"
    ch_desc = "; ".join(f"{k} = {v.get('name')} ({v.get('desc', '')[:50]})" for k, v in chars.items() if k != "narr")
    ids = [r["id"] for r in rows]
    by_id = {r["id"]: r for r in rows}
    actors = [k for k in chars if k != "narr"]
    for attempt in range(4):
        try:
            r = gen(LAYOUT_CARTOON.format(chars=ch_desc, library=lib, lines=lines, captions=capt, cap=cap,
                                          first=ids[0], second=ids[1] if len(ids) > 1 else ids[0],
                                          sp=prefix.lower(), poses=", ".join(sorted(POSE_NAMES)),
                                          icons=", ".join(SH.ICONS),
                                          extras=workshop_text(),
                                          gshare=int((KNOBS or __import__("engine.style", fromlist=["load"]).load())["graphics_share"] * 100),
                                          moods=", ".join(sorted(MOOD_NAMES))),
                    want_json=True, max_tokens=6000, job="layout")
        except ai.AIUnavailable:
            raise
        except Exception as e:
            print(f"[screenwriter] layout {ch['n']}: {type(e).__name__}", flush=True)
            continue
        if isinstance(r, list):
            r = next((x for x in r if isinstance(x, dict)), {})
        if not isinstance(r, dict):  # (a bare string or number: ask again)
            print(f"[screenwriter] layout {ch['n']}: answer is not JSON object", flush=True)
            continue
        new, rename = {}, {}
        ns = r.get("new_sets") if isinstance(r.get("new_sets"), dict) else {}
        for k, v in list(ns.items())[:cap + 1]:
            if not isinstance(v, dict) or not v.get("prompt"):
                continue
            k = k.lower()  # ("B01" for "b01": line ids are upper case and the model mixes them up)
            kid = k
            if not k.startswith(prefix.lower()) or k in library or k in new:  # never overwrite an existing set
                n = len(library) + len(new) + 1
                while f"{prefix.lower()}{n:02d}" in library or f"{prefix.lower()}{n:02d}" in new:
                    n += 1
                kid = f"{prefix.lower()}{n:02d}"
                rename[k] = kid
            prompt = re.sub(r"\{\w+\}", "", str(v["prompt"]))[:420].rstrip(". ") + "." + SET_TAIL
            same = next((lk for lk, lv in {**library, **new}.items() if similar(lv.get("prompt", ""), prompt)), None)
            if same:  # (the same place described again: use the set we already have)
                rename[k] = same
                continue
            new[kid] = {"prompt": prompt, "who": None, "set": True, "cam": "still",
                        "light": v["light"] if name_in(v.get("light"), LIGHTS) else "day"}
        known = set(library) | set(new)
        raw = r.get("scenes")
        raw = [raw] if isinstance(raw, dict) else raw  # (one scene sent bare, not in a list)
        raw = [b for b in raw if isinstance(b, dict)] if isinstance(raw, list) else []
        for b in raw:  # the model sometimes sends one line id as a string, or other junk: keep only line ids
            ls = b.get("lines")
            ls = [ls] if isinstance(ls, str) else ls if isinstance(ls, list) else []
            b["lines"] = [x for x in ls if isinstance(x, str)]
        if raw and not any(x in ids for b in raw for x in (b.get("lines") or [])) and \
                sum(len(b.get("lines") or []) for b in raw) == len(ids):
            k = 0  # made-up line ids but the right number of lines: map them in order
            for b in raw:
                n = len(b.get("lines") or [])
                b["lines"] = ids[k:k + n]
                k += n
        beats, placed = [], []
        last_set = None
        for b in raw:
            bl = list(dict.fromkeys(x for x in b["lines"] if x in ids and x not in placed))  # (each line once)
            st = b.get("set") if isinstance(b.get("set"), str) else None  # (a list or dict here is junk)
            st = st.lower() if st else st
            st = rename.get(st, st)
            if st not in known:  # an unknown set: the scene before's, else this answer's new set, else (last try)
                st = last_set or next(iter(new), None) or (list(library)[-1] if library and attempt == 3 else None)
            if not bl or not st:
                continue
            placed += bl
            last_set = st
            who = {a: str(p) for a, p in (b.get("who") or {}).items() if a in actors} if isinstance(b.get("who"), dict) else {}
            who = {a: p if any(w in SPOTS for w in p.lower().replace("-", "_").split()) else "centre" for a, p in who.items()}
            for l in bl:  # whoever speaks is on stage
                sp_ = by_id[l]["spk"]
                if sp_ in actors and sp_ not in who:
                    taken = " ".join(who.values())
                    who[sp_] = next((p for p in ("right", "left", "back_right") if p not in taken), "centre")
            spk_ = {by_id[l]["spk"] for l in bl}  # (at most 3 people: the speakers are the ones kept)
            scene = {"who": dict(sorted(who.items(), key=lambda kv: kv[0] not in spk_)[:3])}
            acts = b.get("acts") if isinstance(b.get("acts"), dict) else {}
            scene["acts"] = {l: [p for p in (acts.get(l) if isinstance(acts.get(l), list) else [acts.get(l)])
                                 if name_in(p, POSE_NAMES)][:3] for l in bl if acts.get(l)}
            scene["acts"] = {l: v for l, v in scene["acts"].items() if v}  # (no known gesture left: none)
            moods = b.get("moods") if isinstance(b.get("moods"), dict) else {}
            scene["moods"] = {l: moods[l] for l in bl if name_in(moods.get(l), MOOD_NAMES)}
            react = b.get("react") if isinstance(b.get("react"), dict) else {}
            scene["react"] = {l: {a: m for a, m in v.items() if a in who and name_in(m, MOOD_NAMES)}
                              for l, v in react.items() if l in bl and isinstance(v, dict)}
            scene["enter"] = [a for a in b["enter"] if name_in(a, who)] if isinstance(b.get("enter"), list) else []
            if name_in(b.get("screen"), ("chart", "code", "blank", "phone", "none")):
                scene["screen"] = b["screen"]
            ins = b.get("insert")
            if isinstance(ins, dict) and name_in(ins.get("kind"), INSERTS) and ins.get("value") and len(bl) <= 2:
                said = set().union(*(digits(by_id[l]["line"]) for l in bl))
                short = ins["kind"] != "text" or len(str(ins["value"]).split()) <= 6  # (a long quote just repeats the caption)
                if digits(str(ins["value"])) <= said and short:  # an insert never shows a number the lines don't say
                    scene["insert"] = {"kind": ins["kind"], "value": str(ins["value"])[:60]}
            scene["shows"] = clean_shows(b.get("shows"), bl, by_id)
            scene.update(clean_workshop(b, bl, scene["who"]))
            if not scene["who"] and "insert" not in scene:  # never an empty room for long: the story's person is there
                main = next((by_id[l]["spk"] for l in bl if by_id[l]["spk"] in actors), actors[0] if actors else None)
                if main:
                    scene["who"] = {main: "centre"}
            beat = {"lines": bl, "shots": [st], "scene": {k: v for k, v in scene.items() if v},
                    "mood": b["music"] if name_in(b.get("music"), SB.MOODS) else "build"}
            if b.get("caption"):
                beat["caption"] = str(b["caption"])[:60]
            beats.append(beat)
        missing = [x for x in ids if x not in placed]
        if beats and (len(missing) <= max(2, len(ids) // 4) or attempt == 3):
            for x in missing:  # a few forgotten lines join the scene before them
                i = ids.index(x)
                prev = next((b for b in reversed(beats) if any(ids.index(y) < i for y in b["lines"])), beats[0])
                prev["lines"] = sorted(prev["lines"] + [x], key=ids.index)
            placed = [x for b in beats for x in b["lines"]]
        if sorted(placed, key=ids.index) == ids:
            for b in beats:
                b["lines"] = sorted(b["lines"], key=ids.index)
            beats.sort(key=lambda b: ids.index(b["lines"][0]))
            used = {b["shots"][0] for b in beats}
            return beats, {k: v for k, v in new.items() if k in used}
        print(f"[screenwriter] layout {ch['n']} try {attempt + 1}: placed {len(placed)}/{len(ids)} lines", flush=True)
    raise RuntimeError(f"chapter {ch['n']}: no complete layout")


def workshop_text():
    """The layout prompt's lines about the workshop's features (engine/extras): what each is and where it goes."""
    from engine import extras
    d = extras.describe()
    if not d:
        return ""
    return ("- WORKSHOP features the studio built for itself. Use them where they truly fit the words (a few per "
            "chapter, never on every line):\n  " + d.replace("\n", "\n  ") +
            "\n  At most one effect per scene; a transition on at most a third of the scenes; a prop for the "
            "speaker by default, or {\"name\": ..., \"who\": \"<char id>\"}.\n")


def clean_workshop(b, bl, who):
    """A scene's workshop effects, props and transition, kept only when they name real features (and lines and
    people of this scene)."""
    from engine import extras
    x = extras.load()
    out = {}
    fx = b.get("effects") if isinstance(b.get("effects"), dict) else {}
    eff = {}
    for l in bl:
        v = fx.get(l)
        if name_in(v, x["effects"]):
            eff[l] = v
        elif isinstance(v, dict) and name_in(v.get("name"), x["effects"]):
            lab = str(v.get("label") or "").strip()[:40]
            eff[l] = {"name": v["name"], "label": lab} if lab else v["name"]
    if eff:
        out["effects"] = dict(list(eff.items())[:2])
    pr = b.get("props") if isinstance(b.get("props"), dict) else {}
    props = {}
    for l in bl:
        v = pr.get(l)
        if name_in(v, x["props"]):
            props[l] = v
        elif isinstance(v, dict) and name_in(v.get("name"), x["props"]):
            props[l] = {"name": v["name"], **({"who": v["who"]} if name_in(v.get("who"), who) else {})}
    if props:
        out["props"] = props
    if name_in(b.get("transition"), x["transitions"]):
        out["transition"] = b["transition"]
    return out


def clean_shows(raw, bl, by_id):
    """The scene's explainer graphics (engine/shows.py), kept only when they are sound: a known kind and icon,
    short words, and no number the line doesn't say (a graphic never invents a fact)."""
    from engine import shows as SH
    out, last = {}, None
    raw = raw if isinstance(raw, dict) else {}
    for l in bl:
        sh = raw.get(l)
        if not isinstance(sh, dict) or sh.get("kind") not in SH.KINDS:
            continue
        clean = {"kind": sh["kind"]}
        long_value = sh["kind"] in ("quote_card", "search_bar")  # (workshop graphics whose value is a sentence)
        for k, n in (("value", 100 if long_value else 30), ("label", 40)):
            if isinstance(sh.get(k), (str, int, float)) and str(sh[k]).strip():
                clean[k] = str(sh[k]).strip()[:n]
        items = [str(x).strip()[:32] for x in sh.get("items", []) if isinstance(x, (str, int, float)) and str(x).strip()] \
            if isinstance(sh.get("items"), list) else []
        if items:
            clean["items"] = items[:4]
        if clean["kind"] == "icon" and clean.get("value") not in SH.ICONS:
            continue
        if clean["kind"] in ("timeline", "versus", "steps", "map") and len(SH.items_of(clean)) < 2:
            continue
        if clean["kind"] in ("counter", "chart_up", "chart_down") and not digits(clean.get("value", "")):
            continue
        said = digits(by_id[l]["line"])
        shown = set().union(*(digits(str(v)) for v in [clean.get("value", ""), clean.get("label", "")] + items))
        if not shown <= said or (clean["kind"] == last and clean["kind"] != "icon"):
            continue
        out[l] = clean
        last = clean["kind"]
    return out


# ---------------------------------------------------------------------------------------------------------------

def to_line(r, chars):
    sub = r["line"].strip()
    line = {"id": r["id"], "spk": r["spk"], "text": speak_numbers(sub.strip('"“”')), "sub": sub,
            "ex": CHAR_EX if r["spk"] != "narr" else NARR_EX, "cfg": 0.35, "src": r["src"]}
    if r["mode"] == "thinking":
        line["inner"] = True
    if r["mode"] == "quote":
        line["quote"] = True
    return line


def learned_now(led):
    """Everything the studio has learned that the writer must use, gathered once per film:
    spine: viewers' drop-off lessons (studio/analytics.py), title tests (studio/abtest.py), trend notes
           (studio/trends.py) and the playbook's writer + title rules (studio/strategist.py);
    chapter: the line-level part (playbook script/voice rules and the viewers' lessons) for every chapter;
    rules / style_knobs: what the film is credited with, so its results keep or drop exactly those."""
    from studio import trends, strategist
    from engine import style
    viewers = "; ".join(led.get("lessons", [])[-8:])
    lessons = viewers or "none yet"
    try:  # what our own title tests showed (studio/abtest.py)
        tl = json.load(open(os.path.join(ROOT, "data", "title_lessons.json")))
        if tl:
            lessons += ". Title tests on our own films: " + " | ".join(str(x) for x in tl[-5:])
    except (OSError, ValueError):
        pass
    for extra in (trends.notes("writer"), strategist.notes("writer"), strategist.notes("title")):
        if extra:
            lessons += ". " + extra
    chapter = " ".join(x for x in (strategist.notes("chapter"),
                                   f"LESSONS FROM OUR VIEWERS (where they left before): {viewers}" if viewers else "")
                       if x)
    from studio import short_plan
    return {"spine": lessons, "chapter": chapter, "short": short_plan.learned_text(), "rules": strategist.shown_ids(),
            "style_knobs": style.load()}


def write(slug, notes="", judge_mode="inline"):
    global NARR_EX, CHAR_EX
    from studio import strategist
    NARR_EX, CHAR_EX = strategist.voice_energy()  # delivery energy, tuned weekly by the strategist (bounded)
    # (long films always have a companion: with "solo" the narrator turned into a pushy interviewer, 15 Dec 2026)
    """judge_mode: "inline" (draft and judge here), "skip" (draft only: on Kaggle, where only our own model runs),
    "only" (judge an existing draft here, patch it, and if it fails mark the weak chapters for a rewrite)."""
    d = os.path.join(ROOT, "episodes", slug)
    research = json.load(open(os.path.join(d, "research.json"), encoding="utf-8"))
    if any("about" not in c for c in research["claims"]):
        tag_products(research)
        with open(os.path.join(d, "research.json"), "w", encoding="utf-8") as f:
            json.dump(research, f, ensure_ascii=False, indent=1)
    if research.get("version") != 2:
        raise SystemExit("research.json is from the old research; run research again")
    prog_p = os.path.join(d, "writer_progress.json")
    prog = json.load(open(prog_p, encoding="utf-8")) if os.path.exists(prog_p) else {}
    if prog.get("version") != 2 or prog.get("notes", notes) != notes:
        prog = {"version": 2, "notes": notes}
    save = lambda: json.dump(prog, open(prog_p, "w", encoding="utf-8"), ensure_ascii=False)  # noqa: E731
    led = variety.load_ledger()
    prog.setdefault("recipe", variety.choose(led))
    if prog["recipe"].get("companion") == "solo":
        prog["recipe"]["companion"] = "in_person"
    prog["recipe"]["_screenwriter"] = True
    prog.setdefault("style", "cartoon")  # (18 Dec 2026: every new film is drawn in the cartoon style)
    global LEARNED_CH, KNOBS
    if not prog.get("learned") or not prog.get("spine"):  # (frozen with the plan: a resumed or re-judged film
        prog["learned"] = learned_now(led)               #  keeps the rules it was written with, and is credited
    LEARNED_CH, KNOBS = prog["learned"]["chapter"], prog["learned"]["style_knobs"]  # with exactly those)
    lessons = prog["learned"]["spine"]
    log = {"made": datetime.datetime.now(datetime.timezone.utc).isoformat(), "recipe": prog["recipe"]}

    if not prog.get("spine"):
        prog["spine"], prog["spine_problems"] = make_spine(research, prog["recipe"], lessons, notes)
        save()
    sp = prog["spine"]
    if len(prog.get("spine_problems", [])) > 2:
        raise RuntimeError(f"the story plan doesn't hold together: {prog['spine_problems']}")
    for i, c in enumerate(sp["chapters"], 1):
        c["n"] = i
    sp = use_companion(sp)  # (the friend is always Leo: same look, voice and personality)
    comp = companion()
    # characters
    chars = {"narr": {"name": None, "color": [242, 232, 214], "voice": "narrator_young_male_energetic.wav"}}
    palette = [[255, 205, 140], [150, 210, 255], [200, 170, 255], [170, 235, 180], [255, 170, 190]]
    name_to_id = {"NARRATOR": "narr"}
    for k, c in enumerate(sp.get("characters", [])):
        cid = re.sub(r"[^a-z0-9]", "", str(c.get("id") or c.get("name", "x")).lower())[:12] or f"c{k}"
        if cid == "narr":
            continue
        chars[cid] = {"name": c.get("name", cid.title()), "color": palette[k % len(palette)], "desc": c.get("look", ""),
                      "fictional": not c.get("real"), "face": None, "voice": None,
                      "cast": {"face_prompt": c.get("look", ""), "voice_brief": c.get("voice", "")}}
        name_to_id[str(c.get("name", cid)).upper()] = cid
        if c.get("real"):
            REAL_NAMES[cid] = str(c.get("name", cid)).split()[0]
        name_to_id[str(c.get("name", cid)).split()[0].upper()] = cid
    if comp and comp["id"] in chars and os.path.exists(os.path.join(ROOT, "voice_bank", comp["voice"])):
        chars[comp["id"]].update(name=comp["name"], desc=comp["look"], voice=comp["voice"], color=comp["color"],
                                 design=dict(comp["design"]), fictional=True, companion=True)
        chars[comp["id"]].pop("cast", None)  # (never cast again: Leo has his one voice)
    for f in os.listdir(os.path.join(ROOT, "char_bank")):  # people cast before keep their face and voice
        cid = os.path.splitext(f)[0]
        if cid in chars and not chars[cid].get("fictional", True) \
                and os.path.exists(os.path.join(ROOT, "voice_bank", cid + ".wav")):  # (real people only)
            chars[cid].update(face=f, voice=cid + ".wav")
            chars[cid].pop("cast", None)
    for cid in chars:  # this film's own people, cast on an earlier try (a remake keeps their voices)
        if cid != "narr" and not chars[cid].get("companion") \
                and os.path.exists(os.path.join(ROOT, "voice_bank", f"{slug}_{cid}.wav")):
            face = f"{slug}_{cid}.png"
            chars[cid].update(voice=f"{slug}_{cid}.wav",
                              face=face if os.path.exists(os.path.join(ROOT, "char_bank", face)) else None)
            chars[cid].pop("cast", None)
    voices = "\n".join(f"{(c.get('name') or '').upper()} ({c.get('role', '')}; {'real person' if c.get('real') else 'fictional'})"
                       f": wants {c.get('want', '')}; fears {c.get('fear', '')}; speaks: {c.get('speech', '')}"
                       for c in sp.get("characters", []))
    outline = "\n".join(f"{c['n']}. {c['title']} ({c.get('period', '')}): {c.get('question', '')}"
                        for c in sp["chapters"])

    # chapters
    chapters, used = [], set()
    done = prog.setdefault("chapters", {})
    rewrite = prog.pop("rewrite", {}) if judge_mode != "only" else {}
    for k, why in rewrite.items():  # the last judge asked for these chapters to be rewritten
        if k in done:
            done[k]["notes"] = why
            done[k]["old_score"] = done[k]["score"]
            del done[k]["rows"]
    for i, ch in enumerate(sp["chapters"]):
        prefix = chr(ord("A") + i)
        last = i == len(sp["chapters"]) - 1
        if str(i) not in done or "rows" not in done[str(i)]:
            if judge_mode == "only":
                raise SystemExit(f"chapter {i + 1} isn't written yet")
            so_far = "\n".join(f"{c['n']}. {c['title']}: {done[str(j)]['summary']}" for j, c in enumerate(sp["chapters"][:i])
                               if str(j) in done)
            nxt = sp["chapters"][i + 1]["title"] + ": " + sp["chapters"][i + 1].get("question", "") if not last else "(end)"
            best = write_chapter(sp, research, ch, so_far, used, voices, outline, name_to_id, last, nxt,
                                 notes=done.get(str(i), {}).get("notes", ""))
            if not best:
                raise RuntimeError(f"chapter {ch['n']}: no draft")
            sc, rows, caps, probs, _ = best
            for k, r in enumerate(rows, 1):
                r["id"] = f"{prefix}{k:02d}"
            summary = " ".join(r["line"] for r in rows[-4:])[:300]
            done[str(i)] = {"rows": rows, "caps": caps, "score": sc, "problems": [t for _, t in probs],
                            "summary": summary}
            save()
        rows = done[str(i)]["rows"]
        used |= {x for r in rows for x in r["src"]}
        chapters.append((ch, rows))

    # judge and improve (at most 2 rounds of chapter rewrites)
    for rnd in range(3 if judge_mode == "inline" else (1 if judge_mode == "only" else 0)):
        text = script_for_judge(chapters, chars, research)
        key = hashlib.sha1(text.encode()).hexdigest()[:12]
        if prog.get("judge", {}).get("round") == rnd + 1 and prog["judge"].get("key") == key:
            j = prog["judge"]  # same script as last time (resumed run)
        else:
            j = judge(text)
            if j:
                j["round"], j["key"] = rnd + 1, key
                prog["judge"] = j
                save()
        if not j:
            break
        print(f"[screenwriter] judge round {rnd + 1}: average {j['average']}, lowest {j['min']} "
              f"({j.get('judge_model')}): {j.get('scores')}", flush=True)
        # apply line patches (numbers must still be in the cited facts)
        rows_by_id = {r["id"]: (ch, r) for ch, rows in chapters for r in rows}
        for ptch in (j.get("patches") or [])[:15]:
            if not isinstance(ptch, dict) or ptch.get("id") not in rows_by_id or not ptch.get("line"):
                continue
            ch, r = rows_by_id[ptch["id"]]
            txt = re.sub(r"\s*\[[^\]]*\]\s*", " ", str(ptch["line"])).strip()
            while re.match(r"^[A-Z][A-Za-z .'\-]{0,30}(?:\s*\((?:thinking|quote)\))?\s*:\s", txt):  # "Leo: ..." -> "..."
                txt = txt.split(":", 1)[1].strip()
            new = dict(r, line=txt, src=r.get("src") or re.findall(r"C\d{3}", str(ptch["line"])))
            if not any(w == 3 for w, _ in chapter_problems([new], dict(ch, lines=1), research, set(), True)):
                r["line"] = new["line"]
        if passes(j) or rnd == 2:
            break
        weak = [w for w in (j.get("weak_chapters") or []) if isinstance(w, dict)][:2]
        if judge_mode == "only":  # the rewrite happens on Kaggle: leave the notes for the next writing run
            for w in weak:
                try:
                    prog.setdefault("rewrite", {})[str(int(w.get("n", 0)) - 1)] = str(w.get("notes", ""))
                except (TypeError, ValueError):
                    pass
            prog["judge_rounds"] = prog.get("judge_rounds", 0) + 1
            save()
            break
        for w in weak:
            try:
                n = int(w.get("n", 0))
            except (TypeError, ValueError):
                continue
            if not 1 <= n <= len(chapters):
                continue
            i = n - 1
            ch = sp["chapters"][i]
            prefix = chr(ord("A") + i)
            used_before = {x for c2, rows in chapters[:i] for r in rows for x in r["src"]}
            so_far = "\n".join(f"{c['n']}. {c['title']}: {done[str(k)]['summary']}" for k, c in enumerate(sp["chapters"][:i]))
            nxt = sp["chapters"][i + 1]["title"] if i + 1 < len(sp["chapters"]) else "(end)"
            best = write_chapter(sp, research, ch, so_far, used_before, voices, outline, name_to_id,
                                 i == len(sp["chapters"]) - 1, nxt, notes=w.get("notes", ""))
            if best and best[0] <= done[str(i)]["score"] + 2:
                sc, rows, caps, probs, _ = best
                for k, r in enumerate(rows, 1):
                    r["id"] = f"{prefix}{k:02d}"
                done[str(i)].update(rows=rows, caps=caps, score=sc, problems=[t for _, t in probs])
                chapters[i] = (ch, rows)
        save()
    log["judge"] = prog.get("judge")

    # layout
    library = {}
    beats = []
    lay = prog.setdefault("layout", {})
    every_set = prog.setdefault("all_sets", {})  # every set ever laid out, so a kept chapter's references survive
    for v in lay.values():
        every_set.update({k: x for k, x in v.get("shots", {}).items() if k not in every_set})
    for i, (ch, rows) in enumerate(chapters):
        prefix = chr(ord("A") + i)
        key = [r["id"] + " " + r["spk"] for r in rows] + [prog["style"] + LAYOUT_VERSION]  # same lines, speakers, style -> still fits
        if str(i) in lay and lay[str(i)].get("ids") == key:
            # 20 Dec 2026: a kept chapter may use a set that an earlier chapter laid out before that chapter was
            # rewritten (its sets got new names). Bring such a set back from the record; if it's lost, lay out again.
            own = set(lay[str(i)]["shots"]) | set(library)
            for b in lay[str(i)]["beats"]:
                for sid in b.get("shots", [])[:1]:
                    if sid not in own and sid in every_set:
                        library[sid] = every_set[sid]
                        own.add(sid)
            if any(b.get("shots") and b["shots"][0] not in own for b in lay[str(i)]["beats"]):
                print(f"[screenwriter] chapter {i + 1}: its layout uses a set that no longer exists: laid out again",
                      flush=True)
                lay.pop(str(i))
        if str(i) not in lay or lay[str(i)].get("ids") != key:
            if judge_mode == "only":  # layout is done on the Kaggle GPU; the judge only patches lines
                raise SystemExit(f"chapter {i + 1} has no layout yet")
            lay_fn = layout_cartoon if prog["style"] == "cartoon" else layout
            bts, new = lay_fn(ch, rows, done[str(i)]["caps"], chars, library, prefix)
            lay[str(i)] = {"beats": bts, "shots": new, "ids": key}
            every_set.update(new)
            save()
        library.update(lay[str(i)]["shots"])
        bts = json.loads(json.dumps(lay[str(i)]["beats"]))
        bts[0]["chapter"] = [ch["n"], ch["title"]]
        beats += bts
    beats[0]["label"] = True

    lines = [to_line(r, chars) for _, rows in chapters for r in rows]
    sb = {"slug": slug, "title": sp["title"][:90], "film": re.sub(r"[^a-z0-9]+", "_", slug.lower()).strip("_"),
          "subject": f"{research['subject']} / {research['product']}", "kind": "long", "recipe": prog["recipe"],
          "chars": chars, "shots": library, "lines": lines, "beats": beats, "promise": sp.get("promise", ""),
          "style": prog["style"],
          "main_question": sp.get("main_question", ""),
          "label": "Dramatised · real story · facts from public sources",
          "playbook_rules": prog["learned"]["rules"],  # (frozen with the plan: what this film was written with)
          "style_knobs": prog["learned"]["style_knobs"],
          "disclaimer": (f"Dramatised retelling of {research['subject']}'s public story: people are shown as animated "
                         "characters; lines marked as quotes are their own words, other dialogue is dramatised. "
                         "Figures are as reported at the time. Not financial advice."),
          "seed": 4000 + sum(map(ord, slug)) % 5000,
          "sources": [u for u, t in research.get("pages", {}).items() if t in ("primary", "reputable")]}
    extra = gen("For this film, return JSON {\"recap\": [4-6 short past-tense items about what they did], "
                "\"trailer\": {\"hook\": \"top text, max 9 words, true\", \"segments\": [[[line ids], \"crop\", 0.5, "
                "null], ...]} (2-3 runs of consecutive lines that tell a tiny story: who and what, the trouble, the "
                "payoff; 40-55 seconds in total)}.\nLINES: " + json.dumps([{"id": l["id"], "line": l["sub"][:80]} for l in lines],
                                                 ensure_ascii=False)[:14000], want_json=True, max_tokens=2000)
    if isinstance(extra, list):
        extra = next((x for x in extra if isinstance(x, dict)), {})
    sb["recap"] = [str(x) for x in extra.get("recap", [])][:6] or [f"Built {research['product']}"]
    if usable_trailer(extra.get("trailer"), {l["id"] for l in lines}):  # (a fallback: the planner below replaces it)
        sb["trailer"] = extra["trailer"]
    from studio import short_plan
    if sb.get("style") == "cartoon":  # the Short as its own little film, for people who never saw the film - first,
        try:                          # so a problem with the old cut-from-the-film plan can never stop it
            own = short_plan.write_story(sb, learned=prog["learned"].get("short"))
            if own:
                sb["short"] = own
        except ai.AIUnavailable:
            raise
        except Exception as e:
            print(f"[screenwriter] the Short's own script: {type(e).__name__} {e}", flush=True)
    try:  # a Short a stranger can follow, checked by a cold read (studio/short_plan.py)
        tr = short_plan.plan(sb)  # (the fallback Short, cut from the film)
        if tr:
            sb["trailer"] = tr
    except ai.AIUnavailable:
        if not sb.get("short"):  # (the fallback only matters when there is no Short of its own)
            raise
    except Exception as e:
        print(f"[screenwriter] short plan: {type(e).__name__} {e}", flush=True)
    sb = fix_cast(sb)
    if sb["style"] == "cartoon":
        sb = merge_same_places(sb)
        from studio import designer
        sb = designer.design_cast(sb)
    problems = SB.check(sb, draft=True)
    j = prog.get("judge")
    if judge_mode == "skip":
        prog["needs_judge"] = True
        save()
    elif not passes(j):
        problems.append(f"the script didn't reach the quality bar (judge average {j and j.get('average')}, lowest "
                        f"{j and j.get('min')}, policy {j and j.get('scores', {}).get('policy')})")
    # 20 Dec 2026: a good script was stopped after 3 rewrites over ONE line with an unsourced price ("Why $49?").
    # A chapter rewrite kept missing it, so such lines are fixed one by one: said again without the number.
    for i, (ch, rows) in enumerate(chapters):
        bad = [t for t in done[str(i)]["problems"] if t.startswith(("numbers without a cited fact", "numbers ["))]
        if not bad or len(bad) > 3:
            continue
        for r in rows:
            if not any(r["line"][:40] in t for t in bad):
                continue
            try:
                new_line = gen("Say this line from a documentary script again with the same meaning and tone, "
                               "but WITHOUT any number, price, amount, percentage or date (we can't source them). "
                               "Return JSON {\"line\": \"...\"}.\nLINE: " + r["line"], want_json=True,
                               max_tokens=300).get("line", "")
            except ai.AIUnavailable:
                raise
            except Exception:
                new_line = ""
            new = dict(r, line=str(new_line).strip())
            if new["line"] and not numbers_of(new["line"]) and \
                    not any(w == 3 for w, _ in chapter_problems([new], dict(ch, lines=1), research, set(), True)):
                print(f"[screenwriter] unsourced number taken out: {r['line'][:60]} -> {new['line'][:60]}", flush=True)
                r["line"] = new["line"]
        done[str(i)]["problems"] = [t for t in done[str(i)]["problems"]
                                    if not (t in bad and not any(r["line"][:40] in t for r in rows))]
    sb["lines"] = [to_line(r, chars) for _, rows in chapters for r in rows]
    must = [t for k in done for t in done[k]["problems"] if not t.startswith(("too long", "line too long"))]
    hard = [f"chapter {int(k) + 1}: {t}" for k in done for w, t in
            [(3, x) for x in done[k]["problems"]] if re.search(r"numbers|talks to the viewer|advice|not English|"
                                                                r"unknown speakers|exact words|cliché|too short", t)]
    problems += hard
    log.update(problems=problems, chapter_problems={k: v["problems"] for k, v in done.items()}, notes=must[:50])
    json.dump(sb, open(os.path.join(d, "storyboard.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    json.dump(log, open(os.path.join(d, "writer_log.json"), "w"), indent=1, ensure_ascii=False)
    print(f"[screenwriter] {len(lines)} lines, {len(library)} pictures, {len(chapters)} chapters; judge "
          f"{j and j.get('average')}; problems: {problems[:8] or 'none'}", flush=True)
    return sb, problems


if __name__ == "__main__":
    mode = "inline"
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--draft-only" in sys.argv:
        mode = "skip"
    if "--judge-only" in sys.argv:
        mode = "only"
    s, left = write(args[0], args[1] if len(args) > 1 else "", judge_mode=mode)
    from studio.writer import script_text
    print(script_text(s))
    print("\nproblems left:", left or "none")
