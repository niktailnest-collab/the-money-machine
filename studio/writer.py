"""Stage 3 writer: turn a verified fact ledger into a full storyboard, on the free AI services.

python studio/writer.py <slug> ["owner notes"]   -> episodes/<slug>/storyboard.json (+ writer_log.json)

The writer gets: the verified claims (episodes/<slug>/research.json), this video's recipe (studio/variety.py picks
one that differs from recent videos and leans towards what has worked), the locked style and tone rules, lessons
learned from viewer drop-off, the existing cast, and one earlier storyboard as an example of the FILE FORMAT only.
Then it loops: the storyboard checker and the fact gate list problems, the AI fixes them, up to 5 rounds.
"""
import datetime
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai, storyboard as SB, variety  # noqa: E402

RULES = """STORY RULES (owner, locked):
- The story is real and told in a way people of all ages, especially young viewers, enjoy: characters SPEAK to
  each other (dialogue), they are not just described. Specific: exact tools, where they learned, costs, how they
  got users, real numbers with dates.
- Only use facts from the CLAIMS list. Every number shown in a subtitle ('sub') must come from a claim. Numbers the
  person reported themselves are fine but the chips/labels for them should carry note "self-reported".
- Dialogue may be dramatised, but lines that are the person's REAL words must be copied exactly from a claim quote
  and shown in quotes in 'sub'. Never invent quotes and present them as real.
- One fictional side character is allowed (a friend). Mark them "fictional": true.
- NEVER tell viewers to copy anything, no "steal the steps", "playbook", "you can do this too", no advice, no
  get-rich promises. Looking-back lines are in the past tense and describe what HE/SHE did.
- Spoken 'text' writes numbers as words ("twenty-two thousand dollars"); 'sub' may use digits ("$22,000").
- Lines are short and natural (most under 20 words). 50 to 65 lines. About 5 to 6 minutes.
- Mark thoughts with "inner": true (the mouth does not move). Use "talk" only when that character's face is
  clearly visible in the shot: a solo close-up shot id, or "L"/"R" for the left/right side of a call.
FORMAT RULES (locked look):
- Shots are anime film stills. Prompts describe ONE moment, framed waist-up or closer when a person is in it,
  hands out of frame or resting, no text, no logos, no brand names, no screens with readable content. Use
  "{charid}" in prompts for each character (it is replaced by their description). 20 to 30 shots. Shots without
  people say "no people". Talking shots: face clearly visible, looking towards the viewer or three-quarter view.
- Every beat uses 1 shot (or a call "call:LEFT|RIGHT" with two shots of the two people). Do not reuse the same
  shot in two beats in a row.
- Moods: intro low lift build hype tension grind climb outro. Sound effects: pop ring ping boom click whoosh chime.
"""


def example_storyboard():
    p = os.path.join(ROOT, "studio", "examples", "storyboard_format_example.json")  # format only, never content
    sb = json.load(open(p, encoding="utf-8"))
    ex = {k: sb[k] for k in ("slug", "title", "film", "subject", "label", "disclaimer", "seed")}
    ex["chars"] = sb["chars"]
    ex["shots"] = dict(list(sb["shots"].items())[:4])
    ex["lines"] = sb["lines"][:6]
    ex["beats"] = sb["beats"][:5]
    ex["recap"] = sb["recap"][:3]
    ex["trailer"] = {"hook": sb["trailer"]["hook"], "segments": sb["trailer"]["segments"][:2]}
    return json.dumps(ex, ensure_ascii=False)


def cast_options():
    readme = open(os.path.join(ROOT, "voice_bank", "README.md"), encoding="utf-8").read()
    faces = sorted(os.listdir(os.path.join(ROOT, "char_bank")))
    return readme[-3000:], faces


def numbers_in(s):
    s = "" if s is None else str(s)  # AI output sometimes gives a bare number instead of text
    return {re.sub(r"[,$]", "", m).rstrip(".") for m in re.findall(r"\$?\d[\d,]*(?:\.\d+)?", s)}


def fact_gate(sb, research):
    """Numbers in subtitles and on-screen labels must appear in a verified claim (dates and chapter numbers aside)."""
    known = set()
    for c in research["claims"]:
        if not c.get("strong", True):
            continue
        known |= numbers_in(f"{c.get('quote') or ''} {c.get('claim') or ''} {c.get('date') or ''}")
    errs = []
    texts = [(l["id"], l.get("sub") or "") for l in sb["lines"]]
    for i, b in enumerate(sb["beats"], 1):
        texts += [(f"beat {i}", x[0] if isinstance(x, list) and x else x) for x in b.get("chips", []) + b.get("badges", [])]
        if b.get("meter"):
            texts.append((f"beat {i}", b["meter"][1]))
    for where, t in texts:
        for n in numbers_in(t):
            short = n.rstrip("0").rstrip(".") if "." in n else n
            if n not in known and short not in known and not (len(n) == 4 and n.startswith(("19", "20"))) \
                    and n not in {str(k) for k in range(0, 13)}:
                errs.append(f"{where}: the number {n} is not in any strong verified claim (use only numbers from "
                            "CLAIMS that are not marked WEAK SOURCE)")
    return errs


def fix_cast(sb):
    """New people always go through casting: drop face/voice files the writer made up, keep a casting brief."""
    for cid, c in sb.get("chars", {}).items():
        if cid == "narr":
            c.update({"name": None, "voice": "narrator_young_male_energetic.wav"})
            c.pop("face", None)
            continue
        face_ok = c.get("face") and os.path.exists(os.path.join(ROOT, "char_bank", c["face"]))
        voice_ok = c.get("voice") and os.path.exists(os.path.join(ROOT, "voice_bank", c["voice"]))
        if not (face_ok and voice_ok):
            cast = c.get("cast") or {}
            desc = c.get("desc", "")
            female = any(w in desc.lower() for w in ("woman", "girl", "female", " she "))
            cast.setdefault("face_prompt", desc)
            cast.setdefault("voice_brief", ("young woman" if female else "young man") + ", natural, warm, clear")
            c.update({"face": None, "voice": None, "cast": cast})
    return sb


EDITOR = """You are the story editor of an animated YouTube channel. Judge this storyboard honestly on:
1. Hook: do the first 3 lines make a viewer need to keep watching?
2. Dialogue: do characters talk like real people to each other (not reading facts aloud, not speaking about
   themselves in the third person)? Is the narrator only setting time and place?
3. Specifics: exact tools, prices, dates, where they learned, how they got users.
4. Shape: clear low point, turning point, climb, and a satisfying ending that follows the format.
5. Rules: no advice or "copy this", real quotes only where marked, numbers only from claims, 50-65 lines.
Return JSON {"score": 1-10, "problems": ["specific fix, naming line ids", ...]} (at most 12 problems)."""


def write(slug, notes=""):
    research = json.load(open(os.path.join(ROOT, "episodes", slug, "research.json"), encoding="utf-8"))
    led = variety.load_ledger()
    recipe = variety.choose(led)
    fm = variety.FORMATS["dimensions"]
    recipe_text = "\n".join(f"- {d}: {o}: {fm[d][o]}" for d, o in recipe.items())
    lessons = "\n".join(f"- {x}" for x in led.get("lessons", [])[-8:]) or "- none yet"
    voices, faces = cast_options()
    claims = "\n".join(f"{c['id']} [{c.get('date', '')}] {c['claim']} | quote: \"{c['quote']}\"" +
                       (" (self-reported)" if c.get("self_reported") else "") +
                       ("" if c.get("strong", True) else " (WEAK SOURCE: story color only, never its numbers)")
                       for c in research["claims"])
    prompt = f"""You write storyboards for "Money & Machines", an animated YouTube channel. Write the complete
storyboard JSON for a video about {research['subject']} ({research['product']}).

THIS VIDEO'S FORMAT (must be followed; it was chosen so this video differs from earlier ones):
{recipe_text}
How to apply it: structure decides the order of scenes; voice_of_story decides who speaks the framing lines
(narrator speaker "narr"; with minimal_narration use NO narr lines and put time/place in beat "caption";
with friend_tells_it the friend speaks the framing lines); companion decides how the friend appears
(video_calls -> call beats; in_person -> both people in one shot; chat_messages -> beat "chat" bubbles
[[charid, text, 0..1]] instead of calls; solo -> no friend); chapter_style: numbered_cards -> "chapter": [num, title];
date_stamps -> "chapter": ["", "TITLE"] plus "caption": "Month Year · Place"; progress_meter -> "chapter": ["", title]
plus "meter": [label, value] with a real number from the claims; ending decides the last beats.

{RULES}
LESSONS FROM VIEWERS (follow them):
{lessons}

OWNER NOTES: {notes or "none"}

CAST: the narrator is "narr" (voice "narrator_young_male_energetic.wav", name null, color [242,232,214]).
New characters need casting (you never invent face or voice files): give them "face": null, "voice": null and a "cast" object
{{"face_prompt": "close-up portrait description", "voice_brief": "age, gender, personality, accent"}} and a
"desc" (appearance used in shot prompts: age, hair, glasses, clothes; keep it distinctive and simple).
Existing voices (reuse ONLY the narrator; new people get new voices): {voices[:600]}

CLAIMS (verified, the ONLY facts you may use):
{claims}

FILE FORMAT EXAMPLE (an earlier video; copy the structure of the JSON, NOT its story, wording or format):
{example_storyboard()}

Return ONLY the JSON object with keys: slug ("{slug}"), title, film (snake_case file name), subject, label,
disclaimer, seed (integer 4000-9000), recipe (exactly this object: {json.dumps(recipe)}), chars, shots, lines,
beats, recap (3-6 past-tense items about what the person did), trailer (hook + 5-8 segments of the most gripping
lines; layout "call" for call beats, else "crop" with crop centre 0.3-0.7), sources (list of the URLs used).
"""
    log = {"made": datetime.datetime.utcnow().isoformat(), "recipe": recipe, "rounds": []}
    sb = ai.generate(prompt, want_json=True, max_tokens=60000)
    edits = 0
    for rnd in range(7):
        sb["slug"], sb["recipe"] = slug, recipe
        fix_cast(sb)
        problems = SB.check(sb, draft=True) + fact_gate(sb, research)
        n = len(sb.get("lines", []))
        if not 50 <= n <= 70:
            problems.append(f"the film has {n} lines; it needs 50 to 65 (about 5-6 minutes)")
        if not problems and edits < 2:  # mechanically fine: now the editor judges the story itself
            edits += 1
            try:
                rev = ai.generate(EDITOR + "\n\nSTORYBOARD:\n" + json.dumps(
                    {k: sb[k] for k in ("recipe", "lines", "beats")}, ensure_ascii=False), want_json=True,
                    max_tokens=3000)
                log.setdefault("editor", []).append(rev)
                if rev.get("score", 10) < 8:
                    problems = [f"story editor: {p}" for p in rev.get("problems", [])]
            except Exception as e:
                print(f"[writer] editor unavailable: {e}", flush=True)
        log["rounds"].append({"model": ai.last_model, "problems": problems})
        print(f"[writer] round {rnd + 1}: {len(problems)} problems ({ai.last_model})", flush=True)
        if not problems:
            break
        sb = ai.generate(
            "Fix every problem listed below in this storyboard JSON. Keep everything else the same. Return the full "
            "corrected JSON only.\n\nPROBLEMS:\n" + "\n".join(f"- {p}" for p in problems[:60]) +
            "\n\nRULES REMINDER:\n" + RULES + "\nCLAIMS:\n" + claims + "\n\nSTORYBOARD:\n" +
            json.dumps(sb, ensure_ascii=False), want_json=True, max_tokens=60000)
    d = os.path.join(ROOT, "episodes", slug)
    json.dump(sb, open(os.path.join(d, "storyboard.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    json.dump(log, open(os.path.join(d, "writer_log.json"), "w"), indent=1)
    return sb, log["rounds"][-1]["problems"]


def revise(slug, notes):
    """Owner's notes on a finished film -> concrete edits to lines and shot prompts. Returns changed ids."""
    p = os.path.join(ROOT, "episodes", slug, "storyboard.json")
    sb = json.load(open(p, encoding="utf-8"))
    research = json.load(open(os.path.join(ROOT, "episodes", slug, "research.json"), encoding="utf-8"))
    compact = {"lines": [{k: l.get(k) for k in ("id", "spk", "text", "sub")} for l in sb["lines"]],
               "shots": {k: v["prompt"] for k, v in sb["shots"].items()}}
    r = ai.generate(
        "The owner watched this film and wants changes. Turn the notes into the SMALLEST set of edits to spoken lines "
        "and picture prompts. Keep line ids and shot ids; do not add or remove lines or shots. Follow the rules.\n"
        f"RULES:\n{RULES}\nOWNER NOTES: {notes}\n\nFILM:\n{json.dumps(compact, ensure_ascii=False)}\n\n"
        'Return JSON {"lines": {"<id>": {"text": "...", "sub": "..."}}, "shots": {"<id>": {"prompt": "..."}}}',
        want_json=True, max_tokens=8000)
    lines = {l["id"]: l for l in sb["lines"]}
    ch_l = [i for i, e in r.get("lines", {}).items() if i in lines]
    ch_s = [i for i, e in r.get("shots", {}).items() if i in sb["shots"]]
    for i in ch_l:
        lines[i].update({k: v for k, v in r["lines"][i].items() if k in ("text", "sub") and v})
    for i in ch_s:
        if r["shots"][i].get("prompt"):
            sb["shots"][i]["prompt"] = r["shots"][i]["prompt"]
    problems = SB.check(sb) + fact_gate(sb, research)
    if problems:
        print("[writer] revision problems:", problems[:10], flush=True)
        return [], []
    json.dump(sb, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return ch_l, ch_s


def script_text(sb):
    """Readable script for the owner to approve (Telegram / markdown)."""
    chars = sb["chars"]
    out = [f"# {sb['title']}", f"Format: " + ", ".join(f"{k} = {v}" for k, v in sb["recipe"].items()), ""]
    lines = {l["id"]: l for l in sb["lines"]}
    for b in sb["beats"]:
        if "chapter" in b:
            out.append(f"\n## {b['chapter'][1]}" + (f" ({b['caption']})" if b.get("caption") else ""))
        for lid in b.get("lines", []):
            l = lines[lid]
            who = chars[l["spk"]].get("name") or "Narrator"
            out.append(f"- **{who}**{' (thinking)' if l.get('inner') else ''}: {l.get('sub') or l['text']}")
        for m in b.get("chat", []):
            out.append(f"  [chat] {chars[m[0]].get('name')}: {m[1]}")
    return "\n".join(out)


if __name__ == "__main__":
    s, left = write(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "")
    print(script_text(s))
    print("\nproblems left:", left or "none")
