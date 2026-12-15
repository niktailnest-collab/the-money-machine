"""Long videos (12-16 minutes): the whole journey and exactly how they did it, written chapter by chapter.

python studio/longform.py <slug> ["owner notes"]   -> episodes/<slug>/storyboard.json (+ writer_log.json)

Why chapter by chapter: free AI models lose quality and run out of output on one 200-line JSON. So:
  1. OUTLINE   - 7 to 9 chapters across the whole journey: who they were before, the spark, building (the exact
                 process), launch and first users, growth and setbacks, where they are now. Each chapter names the
                 verified claims it will use. Process chapters get the most time.
  2. CAST+SHOTS - the characters and 30-45 reusable shots (places, moments, moods) for the whole film.
  3. CHAPTERS  - each chapter's lines and beats, written with the outline and the previous chapter's ending.
  4. CHECKS    - storyboard checker + fact gate (numbers only from strong verified claims) + depth check
                 (process chapters must use tool/step/number claims); problems go back to that chapter only.
  5. EDITORS   - a chapter editor (depth, specifics, real dialogue) and a whole-film editor (hook, pacing, ending);
                 anything under 8/10 is rewritten.
The rules: only real, verified information; a detailed account of what THEY did, in order, with tools, costs, time
and channels when the sources say so; never instructions to the viewer ("you can", "try this", "follow these
steps"); dialogue dramatised but real quotes only when copied from a claim.
"""
import datetime
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai, storyboard as SB, variety  # noqa: E402
from studio.writer import cast_options, example_storyboard, fact_gate, fix_cast  # noqa: E402

TARGET = {"lines": (150, 215), "shots": (30, 45), "chapters": (7, 9)}

RULES = """STORY RULES (owner, locked):
- A real person's journey, told completely: who they were BEFORE (work, skills, money situation, what they tried),
  the spark, how they built it, how they launched and found the first users, how it grew, setbacks, and where they
  are AFTER. The heart of the film is EXACTLY HOW THEY DID IT: which tools for what, in what order, how long it
  took, what it cost, which channels brought users, prices they charged, what failed and what they changed.
- Only facts from the CLAIMS list. If the sources don't say how a step was done, do not invent it: say less.
  Every number in a 'sub' must come from a strong claim; self-reported numbers get the chip note "self-reported".
- Never speak to the viewer with instructions or advice: no "you can do this", "try this", "follow these steps",
  "steal", "playbook", "here's how you", no promises of money. The characters and narrator describe what
  happened, in the past tense when looking back.
- Characters SPEAK to each other in natural dialogue (dramatised). Lines that are the person's REAL words are copied
  exactly from a claim quote and shown in quotes in 'sub'. One fictional side character (friend) is allowed,
  marked "fictional": true. The narrator only sets time and place and links scenes.
- Clear, plain language a 14-year-old understands; explain any technical term in one short line.
- It must sound like a film, not like notes: NEVER paste or paraphrase a claim word for word; people say things
  the way people talk. A character never says their own name or talks about themselves in the third person. No
  diary or log lines ("Mar 6: ships the MVP"). No line that only repeats the chapter title (a title card shows
  it). No filler mood lines: every line moves the story or explains a step. The narrator says at most a third of
  the lines; the people carry the story in dialogue.
- Spoken 'text' writes numbers as words; 'sub' may use digits. Lines are short and natural (most under 22 words).
- "inner": true for thoughts. "talk" only when that character's face is clearly visible in the shot.
FORMAT RULES (locked look):
- Shots are anime film stills; prompts describe ONE moment, waist-up or closer when a person is in it, hands out of
  frame or resting, no text, no logos, no brand names, no readable screens. "{charid}" stands for a character.
  Shots WITHOUT people must start with "empty scene, no people,". Shots are reused across the film (a room, a
  desk at night, a café...), never in two beats in a row.
- Every beat uses 1 shot (or a call "call:LEFT|RIGHT" with the two people's shots), 1 to 4 lines.
- Moods: intro low lift build hype tension grind climb outro. Sound effects: pop ring ping boom click whoosh chime.
"""



def gen(*a, **k):
    """Every writing call uses only the strongest free models; if they are spent for today, the step waits."""
    return ai.generate(*a, strong=True, **k)

def claims_text(research):
    return "\n".join(f"{c['id']} [{c.get('date') or ''}] ({c.get('kind', '')}) {c['claim']} | quote: \"{c['quote']}\""
                     + (" (self-reported)" if c.get("self_reported") else "")
                     + ("" if c.get("strong", True) else " (WEAK SOURCE: colour only, never its numbers)")
                     for c in research["claims"])


def compact_claims(research, n=110):
    """Strong claims, oldest first, as short one-liners (id, date, kind, claim): enough to plan a film, small
    enough for the free models (no quotes - the chapters get the full quotes for the claims they use)."""
    cs = sorted([c for c in research["claims"] if c.get("strong", True)], key=lambda c: str(c.get("date") or "9999"))
    pri = {"step": 0, "tool": 0, "cost": 0, "channel": 0, "number": 1, "event": 1}
    cs = sorted(cs, key=lambda c: pri.get(c.get("kind"), 2))[:n]
    cs = sorted(cs, key=lambda c: str(c.get("date") or "9999"))
    return "\n".join(f"{c['id']} [{c.get('date') or ''}] ({c.get('kind', '')}) {c['claim'][:110]}" for c in cs)


def outline(research, recipe, notes, lessons):
    fm = variety.FORMATS["dimensions"]
    return gen(
        f"Plan a 12-16 minute animated documentary about {research['subject']} ({research['product']}) for the "
        "YouTube channel Money & Machines.\n" + RULES + "\nTHIS VIDEO'S FORMAT: " +
        "; ".join(f"{d} = {o} ({fm[d][o]})" for d, o in recipe.items()) +
        f"\nLESSONS FROM VIEWERS: {lessons}\nOWNER NOTES: {notes or 'none'}\n\nCLAIMS:\n{compact_claims(research)}\n\n"
        "Return JSON {\"title\": \"...\", \"hook\": \"the opening idea in one sentence\", \"chapters\": [{\"n\": 1, "
        "\"title\", \"period\" (dates), \"place\", \"goal\" (what this chapter shows), \"process\": true if it "
        "explains how they did something, \"claims\": [claim ids it MUST use], \"scenes\": [\"short scene "
        "ideas\"], \"lines\": target number of lines (15-35)}]}. 7 to 9 chapters, total 150-210 lines; process "
        "chapters get at least 45% of the lines. Use every strong claim about tools, steps, costs, channels and "
        "numbers somewhere.", want_json=True, max_tokens=3500)


def cast_and_shots(research, plan, recipe):
    voices, faces = cast_options()
    ex = json.loads(example_storyboard())
    return gen(
        f"For this film plan, define the characters and the reusable shot list.\nPLAN: {json.dumps(plan)}\n"
        f"{RULES}\nCAST: narrator \"narr\" (name null, voice \"narrator_young_male_energetic.wav\", color "
        "[242,232,214]). New people: \"face\": null, \"voice\": null, \"cast\": {\"face_prompt\", \"voice_brief\"}, "
        "and a distinctive simple \"desc\" (age, hair, glasses, clothes) used in prompts.\n"
        f"Companion style: {recipe.get('companion')}.\nFORMAT EXAMPLE: chars {json.dumps(ex['chars'])}, shots "
        f"{json.dumps(ex['shots'])}\nReturn JSON {{\"chars\": {{...}}, \"shots\": {{id: {{\"prompt\", \"who\", "
        "\"cam\", \"fx\"}}}}}} with 30 to 45 shots: talking close-ups of each main character in several places and "
        "moods, places without people, and key objects/moments. Short ids like s01..s45. Prompts under 40 words.",
        want_json=True, max_tokens=5000)


def chapter(research, plan, ch, chars, shots, prev_end, recipe, prefix, fixes=None, old=None):
    """One chapter. Kept under about 6,000 tokens: the free Groq models refuse bigger requests."""
    want = [c for c in research["claims"] if c["id"] in set(ch.get("claims", []))][:(16 if fixes else 26)]
    k = next((i for i, c in enumerate(plan["chapters"]) if c["n"] == ch["n"]), 0)
    near_ids = {x for c in plan["chapters"][max(0, k - 1):k + 2] for x in c.get("claims", [])} - set(ch.get("claims", []))
    near = [] if fixes else [c for c in research["claims"] if c["id"] in near_ids][:8]
    ask = (f"Write chapter {ch['n']} of the film \"{plan['title']}\" about {research['subject']}.\n{RULES}\n"
           f"FORMAT: {json.dumps(recipe)}\nCHAPTER PLAN: {json.dumps(ch)}\nCHAPTERS: "
           f"{' | '.join(str(c['n']) + '. ' + c['title'] for c in plan['chapters'])}\n"
           f"PREVIOUS CHAPTER ENDED WITH: {prev_end or 'this is the opening - start with the hook: ' + plan.get('hook', '')}\n"
           f"CHARACTERS: {json.dumps({k_: v.get('name') for k_, v in chars.items()})}\n"
           f"SHOT IDS: {json.dumps({k_: v['prompt'][:(25 if fixes else 50)] for k_, v in shots.items()})}\n"
           f"CLAIMS THIS CHAPTER MUST USE:\n{claims_text({'claims': want})}\n"
           f"NEARBY CLAIMS (context):\n{claims_text({'claims': near})}\n")
    if fixes and old:
        ask += ("\nYOUR PREVIOUS VERSION had these problems - fix all of them, keep what was good:\n- " +
                "\n- ".join(str(f) for f in fixes[:12]) + "\nPREVIOUS VERSION: " +
                json.dumps({"lines": [{k_: l.get(k_) for k_ in ("id", "spk", "text", "sub", "talk", "inner") if l.get(k_)}
                                      for l in old.get("lines", [])], "beats": old.get("beats", [])},
                           ensure_ascii=False) + "\n")
    else:
        ex = json.loads(example_storyboard())
        ask += f"FORMAT EXAMPLE: {json.dumps({'lines': ex['lines'][:3], 'beats': ex['beats'][:2]})}\n"
    ask += (f"\nReturn JSON {{\"lines\": [...], \"beats\": [...]}} with about {ch.get('lines', 24)} lines. Line ids "
            f"{prefix}01, {prefix}02 ... The first beat of the chapter carries \"chapter\" as the format requires "
            f"(numbered_cards: [{ch['n']}, title]; date_stamps: [\"\", TITLE] + caption \"{ch.get('period', '')} · "
            f"{ch.get('place', '')}\"; progress_meter: [\"\", title] + meter).")
    return gen(ask, want_json=True, max_tokens=3300 if fixes else 3800)


CH_EDITOR = """You are the story editor of a documentary YouTube channel. Score this chapter 1-10 honestly:
- Depth: does it explain exactly what they did (tools, order, time, cost, channels) as far as the claims allow?
- Dialogue: real people talking to each other, not reading facts aloud?
- Clarity: would a 14-year-old follow it? Technical terms explained in one line?
- Honesty: no instructions/advice to the viewer, no invented facts or quotes?
Return JSON {"score": n, "problems": ["specific fix naming line ids", ...]} (at most 8)."""

FILM_EDITOR = """You are the head editor. This is the whole film's script (chapter titles and lines). Score 1-10:
- Do the first 4 lines hook a viewer? Does every chapter make you want the next one?
- Is the journey complete (before, spark, building, launch, growth, setbacks, after)?
- Is it the right pace for 12-16 minutes: no padding, no repetition?
- Does the ending land (follows the format's ending)?
Return JSON {"score": n, "problems": [{"chapter": n, "fix": "..."}]} (at most 10)."""


ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen " \
       "seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def words(n):
    """Integer to English words (spoken lines must not contain digits)."""
    n = int(n)
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("-" + ONES[n % 10] if n % 10 else "")
    if n < 1000:
        return ONES[n // 100] + " hundred" + (" " + words(n % 100) if n % 100 else "")
    for size, name in ((10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand")):
        if n >= size:
            return words(n // size) + " " + name + (" " + words(n % size) if n % size else "")
    return str(n)


def ordinal(n):
    w = words(n)
    last = w.split("-")[-1].split(" ")[-1]
    special = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth",
               "twelve": "twelfth"}
    new = special.get(last, last[:-1] + "ieth" if last.endswith("y") else last + "th")
    return w[: len(w) - len(last)] + new


SAY = {"n8n": "n-eight-n", "gpt-4o": "G P T four-oh", "gpt-4": "G P T four", "gpt-5": "G P T five", "gpt-3.5":
       "G P T three point five", "soc2": "sock two", "soc 2": "sock two", "b2b": "B to B", "b2c": "B to C",
       "1password": "one password", "mp4": "M P four", "mp3": "M P three", "web3": "web three", "24/7": "twenty-four seven"}
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|" \
         "Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec"


def speak_numbers(t):
    """'$22,000 in 2023, 95%' -> 'twenty-two thousand dollars in twenty twenty-three, ninety-five percent'.
    Names with digits inside (n8n, GPT-4o, Qwen3) are read as names, not as numbers."""
    for k, v in SAY.items():
        t = re.sub(r"(?<![\w-])" + re.escape(k) + r"(?![\w-])", v, t, flags=re.I)
    t = re.sub(r"\b(?:US|A|C|NZ|S|HK)\$", "$", t)
    t = t.replace("~", "about ").replace("≈", "about ")
    t = re.sub(r"\b(" + MONTHS + r")\.? (\d{1,2})\b(?!,? ?\d{3})", lambda m: m.group(1) + " " + ordinal(int(m.group(2))), t)
    t = re.sub(r"\b(" + MONTHS + r")\.? (\d{1,2}), (\d{4})", lambda m: f"{m.group(1)} {ordinal(int(m.group(2)))}, {m.group(3)}", t)
    # letters+digits tokens (Qwen3, GPT4, M2): keep the letters, read the digits one by one
    t = re.sub(r"\b([A-Za-z]+)[-]?(\d+)([A-Za-z]*)\b",
               lambda m: m.group(1) + " " + " ".join(ONES[int(d)] for d in m.group(2)) + (" " + m.group(3) if m.group(3) else ""), t)
    t = t.replace("€", "$EUR").replace("£", "$GBP")
    def year(m):
        y = int(m.group(0))
        return words(y // 100) + " " + (words(y % 100) if y % 100 >= 10 else "oh " + words(y % 100)
                                         if y % 100 else "hundred")

    def money(m):
        v = float(m.group(1).replace(",", ""))
        cur = "dollars"
        mult = {"k": 1000, "m": 10 ** 6, "b": 10 ** 9}.get((m.group(2) or "").lower(), 1)
        v *= mult
        return (words(v) if v == int(v) else words(int(v)) + " point " + " ".join(ONES[int(d)] for d in
                                                                                  str(v).split(".")[1][:2])) + " dollars"
    t = re.sub(r"\$EUR(\d(?:[\d,]*\d)?(?:\.\d+)?)", lambda m: speak_numbers(m.group(1)) + " euros", t)
    t = re.sub(r"\$GBP(\d(?:[\d,]*\d)?(?:\.\d+)?)", lambda m: speak_numbers(m.group(1)) + " pounds", t)
    t = re.sub(r"\$(\d(?:[\d,]*\d)?(?:\.\d+)?)\s+(thousand|million|billion)\b",
               lambda m: speak_numbers(m.group(1)) + " " + m.group(2) + " dollars", t)
    t = re.sub(r"\$(\d(?:[\d,]*\d)?(?:\.\d+)?)(?:\s?([kKmMbB])\b)?", money, t)
    t = re.sub(r"\b(\d+)(st|nd|rd|th)\b", lambda m: ordinal(int(m.group(1))), t)
    t = re.sub(r"\b(19|20)\d\d\b", year, t)
    t = re.sub(r"(\d(?:[\d,]*\d)?)\s*%", lambda m: words(m.group(1).replace(",", "")) + " percent", t)
    t = re.sub(r"\b(\d+)\.(\d+)\b", lambda m: words(m.group(1)) + " point " + " ".join(ONES[int(d)] for d in
                                                                                    m.group(2)), t)
    t = re.sub(r"\d(?:[\d,]*\d)?", lambda m: words(m.group(0).replace(",", "")), t)
    return t


def fix_shot(sh):
    """Unknown camera moves and effects from the AI become the nearest allowed ones (mechanical, no AI needed)."""
    cam = str(sh.get("cam", "push"))
    sh["cam"] = cam if cam in SB.CAMS else {"static": "still", "tiltup": "rise", "tilt": "rise", "zoom": "push",
                                            "zoomin": "push", "zoomout": "pull", "pan": "panr"}.get(cam, "push")
    sh["fx"] = [f for f in (sh.get("fx") or []) if f in SB.FX]
    return sh


def tidy(part):
    """Free AI models sometimes return odd shapes (a number where text belongs, a missing id or list): make the
    chapter well-formed before checking it, so one odd answer never crashes the whole script."""
    if not isinstance(part, dict):
        part = {}
    lines = [l for l in part.get("lines", []) if isinstance(l, dict) and (l.get("text") or l.get("sub"))
             and l.get("spk") not in ("sfx", "music", "sound")]  # sound cues belong in beats, not lines
    for i, l in enumerate(lines, 1):
        l.setdefault("id", f"X{i:02d}")
        l["id"] = str(l["id"])
        for k in ("text", "sub"):
            if k in l and l[k] is not None:
                l[k] = str(l[k])
        l.setdefault("text", l.get("sub", ""))
    for l in lines:
        if re.search(r"\d", l["text"]):
            l["text"] = speak_numbers(l["text"])
    beats = []
    for b in part.get("beats", []):
        if not isinstance(b, dict):
            continue
        b["lines"] = [str(x) for x in (b.get("lines") or []) if x is not None]
        shots_ = b.get("shots") or b.get("shot") or []  # some models write "shot": "s01"
        b.pop("shot", None)
        b["shots"] = [str(x) for x in (shots_ if isinstance(shots_, list) else [shots_])]
        if b.get("mood") not in SB.MOODS:
            b["mood"] = "build"
        sfx = b.get("sfx") if isinstance(b.get("sfx"), list) else []
        b["sfx"] = [x if isinstance(x, list) else [x, 0.0] for x in sfx
                    if (x[0] if isinstance(x, list) and x else x) in SB.SFX]  # format: [[name, seconds]]
        if not b["sfx"]:
            b.pop("sfx")
        for k in ("chips", "badges"):
            b[k] = [x if isinstance(x, list) else [str(x), 0.2] for x in b.get(k, [])]
            for x in b[k]:
                x[0] = str(x[0])
        beats.append(b)
    return {"lines": lines, "beats": beats}


def chapter_name(b):
    c = b.get("chapter")
    if isinstance(c, (list, tuple)) and len(c) > 1:
        return str(c[1])
    return str(c) if c else ""


def renumber(lines, beats, prefix):
    m = {}
    for i, l in enumerate(lines, 1):
        new = f"{prefix}{i:02d}"
        m[l["id"]] = new
        l["id"] = new
    for b in beats:
        b["lines"] = [m.get(x, x) for x in b.get("lines", [])]
    return lines, beats


def autofix(part):
    """Fixes that need no AI (saves the free daily allowance): drop spoken chapter titles, drop unknown line ids
    from beats, and put any line that is in no beat into the beat of the line before it (story order kept)."""
    part["lines"] = [l for l in part["lines"]
                     if not re.match(r"\s*(chapter|part)\b", l.get("sub") or l.get("text") or "", re.I)]
    order = [l["id"] for l in part["lines"]]
    ids = set(order)
    for b in part["beats"]:
        b["lines"] = [x for x in b.get("lines", []) if x in ids]
    beats = [b for b in part["beats"] if b.get("shots")]
    if not beats:
        return part
    where = {x: n for n, b in enumerate(beats) for x in b["lines"]}
    cur = None
    for x in order:
        if x in where:
            cur = where[x]
            continue
        target = cur if cur is not None else next((where[y] for y in order if y in where), 0)
        beats[target]["lines"].append(x)
        where[x] = cur = target
    for b in beats:  # keep each beat's lines in story order
        b["lines"].sort(key=order.index)
    part["beats"] = [b for b in beats if b["lines"]]
    return part


def chapter_problems(sb_part, research, ch, chars, shots):
    probs = []
    ids = {l["id"] for l in sb_part["lines"]}
    used = [x for b in sb_part["beats"] for x in b.get("lines", [])]
    if len(sb_part["lines"]) < 0.6 * ch.get("lines", 20):
        probs.append(f"only {len(sb_part['lines'])} lines; this chapter needs about {ch.get('lines', 20)}")
    missing = [i for i in ids if i not in used]
    if missing:
        probs.append(f"lines not placed in any beat: {', '.join(sorted(missing)[:15])} - every line must be in a "
                     "beat (\"beats\": [{\"shots\": [\"s01\"], \"mood\": \"build\", \"lines\": [ids]}])")
    for i, b in enumerate(sb_part["beats"]):
        if not b.get("shots"):
            probs.append(f"beat {i + 1} has no \"shots\" list")
    for b in sb_part["beats"]:
        for x in b.get("lines", []):
            if x not in ids:
                probs.append(f"beat uses unknown line id {x}")
        for s in b.get("shots", []):
            for one in (s[5:].split("|") if s.startswith("call:") else [s]):
                if one not in shots:
                    probs.append(f"beat uses unknown shot {one}; use only the listed shot ids")
    for l in sb_part["lines"]:
        if l.get("spk") not in chars:
            probs.append(f"{l['id']}: unknown speaker {l.get('spk')}")
        if re.search(r"\byou (can|could|should|need to|have to)\b|\btry this\b|follow (these|this)|playbook|"
                     r"steal the|here'?s how you", (l.get("text") or "") + " " + (l.get("sub") or ""), re.I):
            probs.append(f"{l['id']}: speaks to the viewer with instructions/advice - describe what they did instead")
    claim_words = [set(re.findall(r"[a-z]{3,}", (c.get("claim") or "").lower())) for c in research["claims"]]
    names = {k: (v.get("name") or "").split()[0].lower() for k, v in chars.items() if v.get("name")}
    narr = 0
    for l in sb_part["lines"]:
        t = (l.get("sub") or l.get("text") or "")
        w = set(re.findall(r"[a-z]{3,}", t.lower()))
        if len(w) >= 6 and any(len(w & cw) / len(w) >= 0.7 for cw in claim_words if cw):
            probs.append(f"{l['id']}: reads a research note aloud - rewrite it as natural speech")
        own = names.get(l.get("spk"))
        if own and re.search(rf"\b{re.escape(own)}\b", t.lower()):
            probs.append(f"{l['id']}: the speaker says their own name / talks about themselves in the third person")
        if re.match(r"\s*(chapter|part)\b", t, re.I):
            probs.append(f"{l['id']}: reads the chapter title (the title card shows it) - remove this line")
        if re.match(r"\s*(day \d+|[A-Z][a-z]{2}\.? \d{1,2}):", t):
            probs.append(f"{l['id']}: a diary/log line - say it as a person would")
        narr += l.get("spk") == "narr"
    if sb_part["lines"] and narr / len(sb_part["lines"]) > 0.4:
        probs.append(f"the narrator has {narr} of {len(sb_part['lines'])} lines; give most of the story to the "
                     "people in dialogue (narrator at most a third)")
    used = " ".join((l.get("sub") or "") + " " + l.get("text", "") for l in sb_part["lines"]).lower()
    if ch.get("process") and not re.search(r"\d", used):
        probs.append("this process chapter has no concrete numbers (time, cost, users...) although claims have them")
    return probs


def write(slug, notes=""):
    research = json.load(open(os.path.join(ROOT, "episodes", slug, "research.json"), encoding="utf-8"))
    led = variety.load_ledger()
    recipe = variety.choose(led)
    lessons = "; ".join(led.get("lessons", [])[-8:]) or "none yet"
    log = {"made": datetime.datetime.now(datetime.timezone.utc).isoformat(), "recipe": recipe, "steps": []}
    # progress is saved after every stage, so a retry (free AI limits) continues instead of starting over
    prog_p = os.path.join(ROOT, "episodes", slug, "writer_progress.json")
    progress = json.load(open(prog_p, encoding="utf-8")) if os.path.exists(prog_p) else {}
    if progress.get("notes", notes) != notes:
        progress = {}
    progress["notes"] = notes
    if progress.get("recipe"):
        recipe = progress["recipe"]
    progress["recipe"] = recipe
    log["recipe"] = recipe

    for attempt in range(0 if progress.get("plan") else 3):  # outline and cast must come back well-formed
        plan = outline(research, recipe, notes, lessons)
        if isinstance(plan, dict) and isinstance(plan.get("chapters"), list) and len(plan["chapters"]) >= 5:
            break
    else:
        if not progress.get("plan"):
            raise RuntimeError("no usable outline after 3 tries")
    plan = progress.get("plan") or plan
    plan.setdefault("title", research["subject"])
    plan.setdefault("hook", "")
    for i, c in enumerate(plan["chapters"], 1):
        c["n"] = i
        c.setdefault("title", f"Part {i}")
        c["claims"] = [str(x) for x in c.get("claims", [])]
    plan["chapters"] = plan["chapters"][:TARGET["chapters"][1]]
    log["outline"] = plan
    progress["plan"] = plan
    json.dump(progress, open(prog_p, "w", encoding="utf-8"), ensure_ascii=False)
    for attempt in range(0 if progress.get("cast") else 3):
        cs = cast_and_shots(research, plan, recipe)
        if isinstance(cs, dict) and isinstance(cs.get("chars"), dict) and isinstance(cs.get("shots"), dict) \
                and len(cs["shots"]) >= 15:
            break
    else:
        if not progress.get("cast"):
            raise RuntimeError("no usable cast and shot list after 3 tries")
    cs = progress.get("cast") or cs
    progress["cast"] = cs
    json.dump(progress, open(prog_p, "w", encoding="utf-8"), ensure_ascii=False)
    chars = cs["chars"]
    chars.setdefault("narr", {})
    shots = {k: fix_shot(v) for k, v in cs["shots"].items() if isinstance(v, dict) and v.get("prompt")}
    sb = {"slug": slug, "title": plan["title"], "subject": research["subject"], "kind": "long", "recipe": recipe,
          "film": re.sub(r"[^a-z0-9]+", "_", plan["title"].lower()).strip("_"), "chars": chars, "shots": shots}
    fix_cast(sb)

    lines, beats, prev_end = [], [], ""
    for i, ch in enumerate(plan["chapters"]):
        prefix = chr(ord("A") + i)
        reuse = progress.get("done", {}).get(str(i))
        settled = progress.get("settled", {}).get(str(i))  # problems left when this chapter was last finished
        old_part, old_fixes = None, None
        if reuse:  # finished in an earlier run: reuse it if it still passes today's checks
            reuse = autofix(tidy(reuse))
            probs = chapter_problems(reuse, research, ch, chars, shots)
            if probs and settled is not None and len(probs) <= min(settled, 3):  # only small leftovers may stay
                print(f"[longform] chapter {ch['n']}: kept (already given its rewrite rounds; {len(probs)} small "
                      f"problems left, the film editor looks again)", flush=True)
            elif probs:
                # don't start over: fix the saved version (starting from scratch wasted the day's free AI)
                print(f"[longform] chapter {ch['n']}: earlier version has {len(probs)} problems; fixing it", flush=True)
                old_part, old_fixes, reuse = reuse, probs, None
        if reuse:
            part = reuse
            lines += part["lines"]
            beats += part["beats"]
            prev_end = " / ".join((l.get("sub") or l["text"]) for l in part["lines"][-3:])
            print(f"[longform] chapter {ch['n']}: reused from the earlier run", flush=True)
            continue
        part, fixes, edits, best = old_part, old_fixes, 0, None
        if old_part:
            best = (len(old_fixes), json.loads(json.dumps(old_part)))
        start = progress.get("rounds", {}).get(str(i), 0) if old_part else 0
        if start >= 4:  # it had its rounds and is still not good enough: another full set of rounds today
            start = 0
        for rnd in range(start, 4):
            try:
                part = tidy(chapter(research, plan, ch, chars, shots, prev_end, recipe, prefix, fixes, part))
            except ai.AIUnavailable:
                raise
            except Exception as e:  # an unreadable answer: ask again
                print(f"[longform] chapter {ch['n']}: unreadable answer ({type(e).__name__}); asking again", flush=True)
                fixes = ["your previous answer was not valid JSON with lines and beats"]
                part = part or {"lines": [], "beats": []}
                continue
            part = autofix(part)
            part["lines"], part["beats"] = renumber(part["lines"], part["beats"], prefix)
            fixes = chapter_problems(part, research, ch, chars, shots)
            fixes += [p for p in fact_gate({"lines": part["lines"], "beats": part["beats"]}, research)]
            if not fixes and edits < 1:
                edits += 1
                try:
                    rev = gen(CH_EDITOR + "\nCHAPTER: " + json.dumps(
                        [{"id": l["id"], "spk": l["spk"], "line": l.get("sub") or l["text"]} for l in part["lines"]],
                        ensure_ascii=False) + "\nCLAIMS IT SHOULD USE:\n" + claims_text(
                        {"claims": [c for c in research["claims"] if c["id"] in set(ch.get("claims", []))]}),
                        want_json=True, max_tokens=1200)
                    log["steps"].append({"chapter": ch["n"], "editor": rev})
                    if rev.get("score", 10) < 8:
                        fixes = [f"editor: {p}" for p in rev.get("problems", [])]
                except Exception as e:
                    print(f"[longform] chapter editor unavailable: {e}", flush=True)
            if best is None or len(fixes) < best[0]:
                best = (len(fixes), json.loads(json.dumps(part)))  # never end on a worse version than one we had
            # save after every round, so a free-AI cut-off mid-chapter loses nothing
            progress.setdefault("done", {})[str(i)] = best[1]
            progress.setdefault("rounds", {})[str(i)] = rnd + 1
            json.dump(progress, open(prog_p, "w", encoding="utf-8"), ensure_ascii=False)
            log["steps"].append({"chapter": ch["n"], "round": rnd + 1, "model": ai.last_model, "problems": fixes})
            print(f"[longform] chapter {ch['n']} round {rnd + 1}: {len(fixes)} problems ({ai.last_model})",
                  flush=True)
            if not fixes:
                break
        if best and best[0] < len(fixes or []):
            part = best[1]
        lines += part["lines"]
        beats += part["beats"]
        prev_end = " / ".join((l.get("sub") or l["text"]) for l in part["lines"][-3:])
        progress.setdefault("done", {})[str(i)] = part
        progress.setdefault("settled", {})[str(i)] = len(chapter_problems(part, research, ch, chars, shots))
        json.dump(progress, open(prog_p, "w", encoding="utf-8"), ensure_ascii=False)

    sb.update(lines=lines, beats=beats)
    # whole-film editor: rewrite the chapters it flags (once)
    try:
        rev = gen(FILM_EDITOR + "\n" + "\n".join(
            f"[{chapter_name(b)}] " + " ".join(
                (next((l for l in lines if l["id"] == x), {}).get("sub") or "") for x in b.get("lines", []))
            for b in beats)[:16000], want_json=True, max_tokens=1500)
        if isinstance(rev, list):
            rev = rev[0] if rev and isinstance(rev[0], dict) else {}
        log["film_editor"] = rev
        if rev.get("score", 10) < 8:
            for p in rev.get("problems", [])[:4]:
                try:
                    n = int(p.get("chapter", 0)) if isinstance(p, dict) else 0
                except (TypeError, ValueError):
                    n = 0
                if 1 <= n <= len(plan["chapters"]):
                    prefix = chr(ord("A") + n - 1)
                    old = {"lines": [l for l in lines if l["id"].startswith(prefix)],
                           "beats": [b for b in beats if b.get("lines") and b["lines"][0].startswith(prefix)]}
                    new = tidy(chapter(research, plan, plan["chapters"][n - 1], chars, shots, "", recipe, prefix,
                                       [p.get("fix", "") if isinstance(p, dict) else str(p)], old))
                    new["lines"], new["beats"] = renumber(new.get("lines", []), new.get("beats", []), prefix)
                    if not chapter_problems(new, research, plan["chapters"][n - 1], chars, shots) and \
                            not fact_gate(new, research):
                        lines = [l for l in lines if not l["id"].startswith(prefix)]
                        beats = [b for b in beats if not (b.get("lines") and b["lines"][0].startswith(prefix))]
                        # put the chapter back in order
                        lines = sorted(lines + new["lines"], key=lambda l: l["id"])
                        beats = sorted(beats + new["beats"], key=lambda b: b["lines"][0] if b.get("lines") else "")
            sb.update(lines=lines, beats=beats)
    except Exception as e:
        print(f"[longform] film editor unavailable: {e}", flush=True)

    # recap, trailer, labels
    extra = gen(
        "For this film, return JSON {\"recap\": [3-6 short past-tense items about what the person did], "
        "\"trailer\": {\"hook\": \"top text, max 9 words\", \"segments\": [[[line ids], \"crop\", 0.5, null], ...]} "
        "(5-8 segments of the most gripping lines), \"label\": \"short on-screen note, e.g. 'Dramatised · real "
        "story · facts from public sources'\", \"disclaimer\": \"one sentence: dramatised, real people shown as "
        "generic animated characters, facts from public sources\", \"seed\": 4000-9000, \"sources\": [urls]}.\n"
        "LINES: " + json.dumps([{"id": l["id"], "line": (l.get("sub") or l["text"])[:70]} for l in sb["lines"]],
                               ensure_ascii=False)[:15000], want_json=True, max_tokens=1500)
    if isinstance(extra, list):  # some models wrap the answer in a list
        extra = next((x for x in extra if isinstance(x, dict)), {})
    sb.update({k: extra[k] for k in ("recap", "trailer", "label", "disclaimer", "seed", "sources") if k in extra})
    sb.setdefault("recap", [f"{research['subject']} built {research['product']}"])
    sb.setdefault("label", "Dramatised · real story · facts from public sources")
    sb.setdefault("disclaimer", "Dramatised retelling: real people are shown as generic animated characters; facts "
                                "come from public sources.")
    sb.setdefault("seed", 5100)
    problems = SB.check(sb, draft=True) + fact_gate(sb, research)
    n = len(sb["lines"])
    if not TARGET["lines"][0] <= n <= TARGET["lines"][1] + 15:
        problems.append(f"{n} lines (target {TARGET['lines'][0]}-{TARGET['lines'][1]})")
    log["final_problems"] = problems
    d = os.path.join(ROOT, "episodes", slug)
    json.dump(sb, open(os.path.join(d, "storyboard.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    json.dump(log, open(os.path.join(d, "writer_log.json"), "w"), indent=1, ensure_ascii=False)
    print(f"[longform] {n} lines, {len(sb['shots'])} shots, {len(plan['chapters'])} chapters; "
          f"problems left: {problems[:10] or 'none'}", flush=True)
    return sb, problems


if __name__ == "__main__":
    s, left = write(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "")
    from studio.writer import script_text
    print(script_text(s))
