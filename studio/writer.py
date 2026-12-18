"""Shared script helpers (the first one-shot script writer that lived here has been retired; long films are written by
studio/screenwriter.py, older-research films by studio/longform.py, AI-tool Shorts by studio/tool_shorts.py).

- fact_gate(sb, research): numbers on screen must come from a strong verified claim
- fix_cast(sb): new people always go through casting
- cast_options() / example_storyboard(): the voice list, face bank and a FILE FORMAT example for the writers
- revise(slug, notes): the owner's /change notes on a finished film -> edits to specific lines and pictures
- script_text(sb): the readable script the owner approves
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai, storyboard as SB  # noqa: E402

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
        if sb.get("style") == "cartoon":  # drawn characters: only a voice is cast (the look comes from designer.py)
            if voice_ok:
                c.pop("cast", None)
            else:
                cast = c.get("cast") or {}
                female = any(w in c.get("desc", "").lower() for w in ("woman", "girl", "female", " she "))
                cast.setdefault("voice_brief", ("young woman" if female else "young man") + ", natural, warm, clear")
                c.update({"voice": None, "cast": cast})
            c["face"] = None
            continue
        if not (face_ok and voice_ok):
            cast = c.get("cast") or {}
            desc = c.get("desc", "")
            female = any(w in desc.lower() for w in ("woman", "girl", "female", " she "))
            cast.setdefault("face_prompt", desc)
            cast.setdefault("voice_brief", ("young woman" if female else "young man") + ", natural, warm, clear")
            c.update({"face": None, "voice": None, "cast": cast})
    return sb


def revise(slug, notes):
    """Owner's notes on a finished film -> concrete edits to lines and shot prompts (and, in drawn films, how the
    characters act). Returns changed ids: (lines, shots, staged beats)."""
    p = os.path.join(ROOT, "episodes", slug, "storyboard.json")
    sb = json.load(open(p, encoding="utf-8"))
    research = json.load(open(os.path.join(ROOT, "episodes", slug, "research.json"), encoding="utf-8"))
    cartoon = sb.get("style") == "cartoon"
    compact = {"lines": [{k: l.get(k) for k in ("id", "spk", "text", "sub")} for l in sb["lines"]],
               "shots": {k: v["prompt"] for k, v in sb["shots"].items() if v.get("prompt")}}
    rules = RULES
    want = 'Return JSON {"lines": {"<id>": {"text": "...", "sub": "..."}}, "shots": {"<id>": {"prompt": "..."}}}'
    if cartoon:  # drawn films: the "shots" are empty painted sets; people and their acting live in each beat's scene
        from engine.cartoon_spec import MOOD_NAMES, POSE_NAMES
        compact["scenes"] = {str(i): {k: b["scene"].get(k) for k in ("who", "moods", "acts") if b["scene"].get(k)}
                             for i, b in enumerate(sb["beats"]) if b.get("scene")}
        rules = RULES.split("FORMAT RULES")[0] + (
            "FORMAT RULES (drawn cartoon film):\n- 'shots' are EMPTY painted places: no people, no character ids, "
            "no posters or photos of people, no readable text or logos. Change one only if the place itself is wrong.\n"
            "- How the characters act is in 'scenes' (by beat number): moods {line id: face} and acts {line id: "
            f"[gestures]}}. Faces: {', '.join(sorted(MOOD_NAMES))}. Gestures: {', '.join(sorted(POSE_NAMES))}.\n")
        want = want[:-1] + ', "scenes": {"<beat number>": {"moods": {...}, "acts": {...}}}}'
    r = ai.generate(
        "The owner watched this film and wants changes. Turn the notes into the SMALLEST set of edits to spoken lines "
        "and picture prompts. Keep line ids and shot ids; do not add or remove lines or shots. Follow the rules.\n"
        f"RULES:\n{rules}\nOWNER NOTES: {notes}\n\nFILM:\n{json.dumps(compact, ensure_ascii=False)}\n\n{want}",
        want_json=True, max_tokens=8000)
    lines = {l["id"]: l for l in sb["lines"]}
    ch_l = [i for i, e in r.get("lines", {}).items() if i in lines]
    ch_s = [i for i, e in r.get("shots", {}).items() if i in sb["shots"]]
    for i in ch_l:
        lines[i].update({k: v for k, v in r["lines"][i].items() if k in ("text", "sub") and v})
    for i in ch_s:
        if r["shots"][i].get("prompt"):
            pr = r["shots"][i]["prompt"]
            if cartoon:  # a set stays an empty place: a "{tony}" would paint a person into it
                from studio.screenwriter import SET_TAIL
                pr = re.sub(r"\{\w+\}", "", str(pr).replace(SET_TAIL.strip(), ""))[:420].rstrip(". ") + "." + SET_TAIL
            sb["shots"][i]["prompt"] = pr
    staged = []
    for i, e in (r.get("scenes") or {}).items() if cartoon and isinstance(r.get("scenes"), dict) else []:
        b = sb["beats"][int(i)] if str(i).isdigit() and int(i) < len(sb["beats"]) else None
        if not b or not b.get("scene") or not isinstance(e, dict):
            continue
        if isinstance(e.get("moods"), dict):  # only acting changes, and only known faces and gestures
            b["scene"]["moods"] = {**b["scene"].get("moods", {}), **{lid: m for lid, m in e["moods"].items()
                                                                       if lid in b["lines"] and m in MOOD_NAMES}}
            staged.append(int(i))
        if isinstance(e.get("acts"), dict):
            b["scene"]["acts"] = {**b["scene"].get("acts", {}), **{  # (lines not mentioned keep their gestures)
                lid: [x for x in (ps if isinstance(ps, list) else [ps]) if x in POSE_NAMES][:3]
                for lid, ps in e["acts"].items() if lid in b["lines"]}}
            staged.append(int(i))
    problems = SB.check(sb) + fact_gate(sb, research)
    if problems:
        print("[writer] revision problems:", problems[:10], flush=True)
        return [], [], []
    json.dump(sb, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return ch_l, ch_s, sorted(set(staged))  # staged: beats whose acting changed (drawn films: a new cut is enough)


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

