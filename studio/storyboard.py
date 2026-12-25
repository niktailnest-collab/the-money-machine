"""Storyboard files: one JSON per video (episodes/<slug>/storyboard.json) drives the whole pipeline.

The Kaggle job paints its `shots` and speaks its `lines`; the film cutter follows its `beats`.
`check()` is a quality gate: it returns plain-language problems (empty list = OK) and runs in CI and before every job.

Format (all keys required unless marked optional):
  slug, title, film (output file name), subject, label (small top-left note), disclaimer (end card), seed (int)
  chars:  {id: {name (null for the narrator), color [r,g,b], voice (file in voice_bank/),
                face (file in char_bank/, optional), desc (prompt text, needed when face is set),
                fictional (optional bool)}}
  shots:  {id: {prompt ("{charid}" is replaced by that character's desc), who (char id or null),
                cam (optional: push pull panr panl rise still), fx (optional list), amb (optional: rain waves crowd room)}}
  lines:  [{id, spk (char id), text (spoken, numbers in words), sub (optional subtitle), ex, cfg (voice settings),
            inner (optional: a thought), talk (optional: shot id, or "L"/"R" side of a call), face (optional extras)}]
  beats:  [{lines [ids] or pause (seconds), shots ["id" | "call:LEFT|RIGHT" | "media:<file>" | "end"], mood,
            optional: chapter [num, title], caption, badges [[text, at]], chips [[text, at, note]],
            sfx [[kind, at]], bigtitle, recap (bool), label (bool),
            chat [[char id, text, at 0..1]] (chat bubbles), meter [label, value] (progress counter)}]
  recap:  [short past-tense lines shown in "Looking back"]
  recipe: one choice per dimension of studio/formats.json (picked by studio/variety.py; checked for variety)
  trailer (optional): {hook, end (optional), segments [[[line ids], "call"|"crop"|"full", crop centre, title|null]]}
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
CAMS = {"push", "pull", "panr", "panl", "rise", "still"}
FX = {"glow", "dust", "rain", "flicker", "embers"}
AMBS = {"rain", "waves", "crowd", "room"}
MOODS = {"intro", "low", "lift", "build", "hype", "tension", "grind", "climb", "outro", "title"}
SFX = {"pop", "ring", "ping", "boom", "click", "whoosh", "glitch", "chime", "paper"}
BANNED = [r"\bsteal\b", r"\bplaybook\b", r"\byou can (do|copy) (this|it)\b", r"\bguarantee", r"\bget rich\b"]  # owner's tone rule: no "copy this" or advice framing


def load(slug_or_path):
    p = slug_or_path if slug_or_path.endswith(".json") else os.path.join(ROOT, "episodes", slug_or_path,
                                                                          "storyboard.json")
    return json.load(open(p, encoding="utf-8"))


def prompt(sb, sid):
    pr = sb["shots"][sid]["prompt"]
    for cid, c in sb["chars"].items():
        pr = pr.replace("{" + cid + "}", c.get("desc", cid))
    return pr


def needs_cast(sb, c):
    """Does this character still need casting? Cartoon films only need a voice; the others a face and a voice."""
    if sb.get("style") == "cartoon":
        return bool(c.get("cast")) and not c.get("voice")
    return bool(c.get("cast")) and not (c.get("face") and c.get("voice"))


def check(sb, repo=ROOT, draft=False):
    """Plain-language problems with a storyboard. Empty list = it can go to Kaggle.

    draft=True: characters still waiting for casting (\"cast\" set, no face or voice yet) are allowed."""
    errs = []
    for k in ("slug", "title", "film", "label", "disclaimer", "chars", "shots", "lines", "beats", "recap"):
        if k not in sb:
            errs.append(f"missing '{k}'")
    if errs:
        return errs
    if sb.get("style") == "documentary":  # (its own checks: studio/doc.py; this file is the website's and learners' copy)
        ids = {x["id"] for x in sb["lines"]}
        return [f"chapter line {i} doesn't exist" for b in sb["beats"] for i in b.get("lines", []) if i not in ids]
    chars, shots = sb["chars"], sb["shots"]
    cartoon = sb.get("style") == "cartoon"
    for cid, c in chars.items():
        if cartoon and cid != "narr" and not draft and not c.get("design"):
            errs.append(f"character {cid}: has no cartoon design (run studio/designer.py)")
        if needs_cast(sb, c):
            if not draft:
                errs.append(f"character {cid}: still needs casting ({'a voice' if cartoon else 'face and voice'})")
            if not c.get("desc") and not cartoon:
                errs.append(f"character {cid}: needs a 'desc' for the picture prompts")
            continue
        if not os.path.exists(os.path.join(repo, "voice_bank", c.get("voice") or "")):
            errs.append(f"character {cid}: voice file voice_bank/{c.get('voice')} not found")
        if c.get("face"):
            if not os.path.exists(os.path.join(repo, "char_bank", c["face"])):
                errs.append(f"character {cid}: face char_bank/{c['face']} not found")
            if not c.get("desc"):
                errs.append(f"character {cid}: has a face but no description for the picture prompts")
    for sid, s in shots.items():
        if s.get("who") and s["who"] not in chars:
            errs.append(f"shot {sid}: unknown character '{s['who']}'")
        for m in re.findall(r"\{(\w+)\}", s.get("prompt", "")):
            if m not in chars:
                errs.append(f"shot {sid}: prompt mentions unknown character '{{{m}}}'")
        if s.get("cam", "push") not in CAMS:
            errs.append(f"shot {sid}: unknown camera move '{s['cam']}'")
        for f in s.get("fx", []):
            if f not in FX:
                errs.append(f"shot {sid}: unknown effect '{f}'")
        if s.get("amb", "room") not in AMBS:
            errs.append(f"shot {sid}: unknown background sound '{s['amb']}'")
    ids = [l["id"] for l in sb["lines"]]
    if len(ids) != len(set(ids)):
        errs.append("two lines share the same id")
    lines = {l["id"]: l for l in sb["lines"]}
    used = []
    for i, b in enumerate(sb["beats"], 1):
        if ("lines" in b) == ("pause" in b):
            errs.append(f"beat {i}: needs either 'lines' or 'pause'")
        if b.get("mood") not in MOODS:
            errs.append(f"beat {i}: unknown mood '{b.get('mood')}'")
        for m in b.get("chat", []):
            if len(m) != 3 or m[0] not in chars or not 0 <= m[2] <= 1:
                errs.append(f"beat {i}: chat messages need [character, text, 0..1]")
        if "meter" in b and (len(b["meter"]) != 2 or not re.search(r"\d", b["meter"][1])):
            errs.append(f"beat {i}: meter needs [label, value with a number]")
        for kind, _at in b.get("sfx", []):
            if kind not in SFX:
                errs.append(f"beat {i}: unknown sound effect '{kind}'")
        sides = set()
        for sh in b["shots"]:
            if sh == "end":
                continue
            if sh.startswith("media:"):  # official press-kit material (studio/press_kit.py)
                mp = os.path.join(ROOT, "episodes", sb.get("slug", ""), "media", "media.json")
                ok = os.path.exists(mp) and any(m["file"] == sh[6:] and m.get("allowed")
                                                for m in json.load(open(mp))["items"])
                if not ok:
                    errs.append(f"beat {i}: '{sh}' is not an approved press-kit file in media/media.json")
                continue
            parts = sh[5:].split("|") if sh.startswith("call:") else [sh]
            if sh.startswith("call:"):
                if len(parts) != 2:
                    errs.append(f"beat {i}: a call needs two shots 'call:LEFT|RIGHT'")
                sides = {"L", "R"}
            for p in parts:
                if p not in shots:
                    errs.append(f"beat {i}: shot '{p}' is not in shots")
        for lid in b.get("lines", []):
            if lid not in lines:
                errs.append(f"beat {i}: line '{lid}' does not exist")
                continue
            used.append(lid)
            t = lines[lid].get("talk")
            if t in ("L", "R") and not sides:
                errs.append(f"line {lid}: talks on side {t} of a call, but beat {i} is not a call")
            elif t and t not in ("L", "R") and t not in b["shots"]:
                errs.append(f"line {lid}: talks in shot '{t}', which is not in beat {i}")
    for l in sb["lines"]:
        if l["spk"] not in chars:
            errs.append(f"line {l['id']}: unknown speaker '{l['spk']}'")
        if re.search(r"\d", l["text"]):
            errs.append(f"line {l['id']}: spoken text has digits; write numbers as words (digits go in 'sub')")
        if l.get("talk") and l.get("inner"):
            errs.append(f"line {l['id']}: a thought can't move the mouth")
        if l["spk"] != "narr" and l.get("talk") is None and not l.get("inner"):
            pass  # off-screen or listening shots are allowed
        for pat in BANNED:
            if re.search(pat, (l["text"] + " " + l.get("sub", "")).lower()):
                errs.append(f"line {l['id']}: breaks the tone rule ({pat.strip(chr(92) + 'b')})")
    if cartoon:  # scenes: one set each, real characters on stage, known gestures and faces
        from engine.cartoon_spec import INSERTS, MOOD_NAMES, POSE_NAMES
        for i, b in enumerate(sb["beats"], 1):
            if "lines" not in b:
                continue
            sh = b["shots"][0] if b["shots"] else ""
            if sh not in shots or not shots[sh].get("set"):
                errs.append(f"beat {i}: a cartoon scene needs a painted set, not '{sh}'")
            elif shots[sh].get("who"):
                errs.append(f"set {sh}: sets are empty places (no character in the picture)")
            sc = b.get("scene") or {}
            if not isinstance(sc, dict):
                errs.append(f"beat {i}: scene must be an object")
                continue
            shapes = {"who": dict, "acts": dict, "moods": dict, "react": dict, "enter": list}
            bad = [k for k, t in shapes.items() if k in sc and not isinstance(sc[k], t)]
            bad += [f"acts.{lid}" for lid, ps in (sc.get("acts") if isinstance(sc.get("acts"), dict) else {}).items()
                    if not isinstance(ps, list) or not all(isinstance(p, str) for p in ps)]
            if bad:  # (a hand edit with a string where a list goes: say so, rather than crash this check)
                errs.append(f"beat {i}: scene fields have the wrong shape: {', '.join(bad)}")
                continue
            for a in sc.get("who", {}):
                if a not in chars or a == "narr":
                    errs.append(f"beat {i}: unknown actor '{a}'")
            for lid, ps in sc.get("acts", {}).items():
                for p in ps:
                    if p not in POSE_NAMES:
                        errs.append(f"beat {i}: unknown gesture '{p}'")
            for lid, m in sc.get("moods", {}).items():
                if not isinstance(m, str) or m not in MOOD_NAMES:
                    errs.append(f"beat {i}: unknown face '{m}'")
            ins = sc.get("insert")
            if ins and (not isinstance(ins, dict) or not isinstance(ins.get("kind"), str) or ins["kind"] not in INSERTS):
                errs.append(f"beat {i}: unknown insert {ins}")
            if not sc.get("who") and not ins:
                errs.append(f"beat {i}: nobody on stage")
    missing = [i for i in ids if i not in used]
    if missing:
        errs.append(f"lines never used in a beat: {', '.join(missing)}")
    if used != [i for i in ids if i in used]:
        errs.append("beats use the lines out of order")
    for i, b in enumerate(sb["beats"], 1):  # on-screen text must use characters the Poppins captions can draw
        texts = [x[0] for x in b.get("badges", []) + b.get("chips", [])] + [b.get("caption", ""), b.get("bigtitle", "")]
        for t in texts:
            bad = sorted({ch for ch in t if ord(ch) > 255 and ch not in "·–—‘’“”…"})
            if bad:
                errs.append(f"beat {i}: on-screen text '{t}' has characters the font can't draw: {' '.join(bad)}")
    tr = sb.get("trailer")
    own_short = isinstance(sb.get("short"), dict) and bool(sb["short"].get("lines"))
    if tr and not own_short:  # (a film whose Short has its own script keeps the cut trailer only as a fallback: a
        if not isinstance(tr, dict):  # flaw there must never send a good script back for rewriting)
            tr = {"segments": "?"}
        if not tr.get("hook"):
            errs.append("trailer: needs a 'hook' line")
        segs = tr.get("segments", [])
        for seg in segs if isinstance(segs, list) else ["?"]:
            if not isinstance(seg, list) or len(seg) < 2 or not isinstance(seg[0], list):
                errs.append(f"trailer: a segment isn't [[line ids], layout, ...]: {str(seg)[:60]}")
                continue
            ids, mode = seg[0], seg[1]
            if mode not in ("call", "crop", "full"):
                errs.append(f"trailer: unknown layout '{mode}'")
            for lid in ids:
                if not isinstance(lid, str) or lid not in lines:
                    errs.append(f"trailer: line '{lid}' does not exist")
    # variety gate (YouTube demonetizes "generic, repetitive or template-based" channels): a new video must differ
    # enough from recent ones. Videos already in the ledger (already made) are not re-judged.
    from studio import variety
    ledger = variety.load_ledger()
    if sb["slug"] not in {v["slug"] for v in ledger["videos"]} and sb.get("kind") != "tool_short":
        errs += variety.too_similar(sb.get("recipe"), variety.features(sb), ledger, sb["slug"])
    if not 1 <= len(sb["recap"]) <= 7:
        errs.append("recap needs 1 to 7 items")
    return errs


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    sb = load(args[0])
    problems = check(sb, draft="--draft" in sys.argv)
    print("\n".join(problems) if problems else f"{sb['slug']}: OK ({len(sb['shots'])} shots, {len(sb['lines'])} lines)")
    sys.exit(1 if problems else 0)
