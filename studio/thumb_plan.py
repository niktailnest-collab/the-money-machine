"""Plan this video's 3 thumbnails: what to paint, where everyone goes, what the words say.

python studio/thumb_plan.py <slug>     -> episodes/<slug>/thumbnail.json (read by kaggle/thumb and studio/thumbnail.py)

1. Picks 3 thumbnail recipes (layout, emotion, text, light, accent) from studio/thumb_formats.json - learning from
   what got clicked before (Thompson sampling on each thumbnail's click-through score), always 3 different layouts,
   and never the same layout + light as the last video's thumbnail.
2. The free AI turns each recipe into a concept for THIS story (scene, object, words), following the rules in
   docs/THUMBNAILS.md and the lessons learned in data/thumb_lessons.json. Words must be true to the film.
3. Turns concepts into paint jobs: characters are painted fresh with their approved faces (posed and lit for a
   thumbnail), backgrounds and objects separately, so the layout puts each one exactly where it belongs.
"""
import json
import os
import random
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
TF = json.load(open(os.path.join(ROOT, "studio", "thumb_formats.json")))
DIM = TF["dimensions"]
LESSONS = os.path.join(ROOT, "data", "thumb_lessons.json")

LIGHT = {"night_glow": "dark blue night mood, warm laptop screen glow on the face, cool blue rim light",
         "golden": "warm golden sunset rim light, rich orange highlights, deep soft shadows",
         "neon": "dark room, vivid teal and magenta accent lights, glowing rim light",
         "clean_bright": "bright even studio light, crisp clean shadows"}


EMO = {"quiet_shock": "shocked surprised face, wide open eyes, open mouth, stunned",
       "proud_grin": "proud confident grin, smirk, chin raised",
       "worried": "worried anxious face, furrowed brows, frowning, stressed",
       "focused": "intense determined focused face, narrowed eyes",
       "doubtful": "skeptical suspicious face, one eyebrow raised, unimpressed",
       "delighted": "overjoyed laughing face, huge happy smile, bright sparkling eyes"}


def char_prompt(who, layout, emotion, light, facing, extra=""):
    frame = ("head and shoulders close-up portrait, face large" if layout in ("face_text_split", "face_only",
                                                                             "before_after")
             else "waist up portrait")
    look = {"left": "head turned three-quarter toward the left", "right": "head turned three-quarter toward the right",
            "viewer": "looking straight at the viewer"}[facing]
    emo = EMO.get(emotion) or EMO.get(emotion.replace(" ", "_")) or emotion  # doctor: handle spaces or unknown emotions safely
    return (f"{emo}, {frame} of {{{who}}}, {emo}, {look}, {extra + ', ' if extra else ''}"
            f"{LIGHT[light]}, plain dark simple background, whole head in frame")


def paint_items(plan):
    """Concepts -> list of things to paint on Kaggle."""
    items = []
    for c in plan["concepts"]:
        cid, lay, light = c["id"], c["layout"], c["light"]
        side = c.get("side", "right")  # where the main character stands
        facing = c.get("facing") or ("viewer" if lay == "face_only" else ("left" if side == "right" else "right"))
        add = lambda iid, kind, pr, **kw: items.append({"id": f"{cid}_{iid}", "kind": kind, "prompt": pr, **kw})  # noqa
        bg_light = LIGHT["night_glow"] + ", cold blue grey" if lay == "before_after" else LIGHT[light]
        add("bg", "bg", f"{c['scene']}, {bg_light}, soft focus, depth of field, empty, no people", w=1344, h=768,
            takes=2)
        if lay == "before_after":
            add("before", "char", char_prompt(c["who"], lay, c.get("emotion_before", "worried"), "night_glow",
                                              "right", c.get("pose_before", "")) + ", cold desaturated blue grey tones",
                who=c["who"])
            add("after", "char", char_prompt(c["who"], lay, c["emotion"], "golden", "left", c.get("pose", "")),
                who=c["who"])
            add("bg2", "bg", f"{c.get('scene_after', c['scene'])}, {LIGHT['golden']}, soft focus, empty, no people",
                w=1344, h=768, takes=2)
        else:
            add("char", "char", char_prompt(c["who"], lay, c["emotion"], light, facing, c.get("pose", "")),
                who=c["who"])
        if lay == "two_characters":
            add("char2", "char", char_prompt(c["who2"], lay, c.get("emotion2", "doubtful"), light,
                                             "right" if side == "right" else "left", c.get("pose2", "")), who=c["who2"])
        if lay == "object_hero" and c.get("object"):
            add("obj", "object", f"still life product shot, {c['object']}, centered, isolated on a plain dark "
                f"background, {LIGHT[light]}, no people, nobody", takes=3,
                neg=", person, people, girl, boy, woman, man, character, face, hands, anime girl")
    return items


# ------------------------------------------------------------------ learning
def thumb_scores(ledger):
    """Beta(a, b) per option from each video's thumbnail score (click-through vs the channel's median)."""
    sc = {d: {o: [1.0, 1.0] for o in opts} for d, opts in DIM.items()}
    for v in ledger["videos"]:
        s, rec = v.get("results", {}).get("thumb_score"), v.get("thumb")
        if s is None or not rec:
            continue
        for d, o in rec.items():
            if d in sc and o in sc[d]:
                sc[d][o][0] += s
                sc[d][o][1] += 1 - s
    return sc


def learn(ledger):
    """thumb_score 0..1 per video: its CTR relative to the channel median, but only counted as good if people kept
    watching (YouTube's own clickbait sign: high CTR with low view duration)."""
    vids = [v for v in ledger["videos"] if v.get("results", {}).get("impressions", 0) >= 500 and v.get("thumb")]
    if len(vids) < 2:
        return ledger
    xs = sorted(v["results"]["ctr"] for v in vids)
    ys = sorted(v["results"].get("avg_view_pct", 0) for v in vids)
    mc, mv = xs[len(xs) // 2] or 1e-9, ys[len(ys) // 2] or 1e-9
    for v in vids:
        r = v["results"]
        rel = r["ctr"] / mc
        if r.get("avg_view_pct", 0) < 0.8 * mv:  # clicks that didn't stay = the thumbnail over-promised
            rel *= 0.6
        r["thumb_score"] = round(max(0.0, min(1.0, rel / 2)), 3)
    return ledger


def choose(ledger, n=3, seed=None, skip=()):
    rng = random.Random(seed)
    sc = thumb_scores(ledger)
    last = next((v["thumb"] for v in reversed(ledger["videos"]) if v.get("thumb")), None)
    out, used = [], set()
    for _ in range(400):
        r = {}
        for d, opts in DIM.items():
            pool = [o for o in opts if not (d == "layout" and (o in used or o in skip))]
            r[d] = (rng.choice(pool) if rng.random() < TF["rules"]["explore_share"]
                    else max(pool, key=lambda o: rng.betavariate(*sc[d][o])))
        if r["layout"] == "face_only":
            r["text"] = "none"
        elif r["text"] == "none":
            r["text"] = "short"
        if last and sum(r[d] != last.get(d) for d in DIM) < TF["rules"]["min_changes_vs_last"]:
            continue
        if last and r["layout"] == last.get("layout") and r["light"] == last.get("light"):
            continue
        out.append(r)
        used.add(r["layout"])
        if len(out) == n:
            break
    return out


# ------------------------------------------------------------------ concepts
def trend_note():
    from studio import trends
    from studio import strategist
    n = trends.notes("thumbnails")
    out = f"ON SIMILAR CHANNELS THIS MONTH (ours keep our own look; never copy): {n}\n" if n else ""
    pb = strategist.notes("thumbnail")
    return out + (pb + "\n" if pb else "")


def recent_words_note(sb):
    """(20 Dec 2026) Our recent films' thumbnail words, so the channel's thumbnails don't all say the same thing."""
    try:
        from studio import variety
        used = [w for f in variety.recent_films(exclude=sb.get("slug")) for w in f.get("words", [])]
    except Exception:
        used = []
    return (f"OUR LAST FILMS' THUMBNAIL WORDS (don't reuse them): {json.dumps(used[-12:])}\n") if used else ""


def concepts_ai(sb, recipes):
    from studio import ai
    rules = open(os.path.join(ROOT, "docs", "THUMBNAILS.md"), encoding="utf-8").read()[:6000]
    lessons = json.load(open(LESSONS)) if os.path.exists(LESSONS) else []
    lines = " ".join(f"{sb['chars'].get(l.get('spk') or l.get('who'), {}).get('name') or 'Narrator'}: {l.get('sub') or l['text']}"
                     for l in sb["lines"])[:7000]
    chars = {k: c.get("desc", k) for k, c in sb["chars"].items() if c.get("face") or c.get("design")}
    ask = (f"You design YouTube thumbnails for the anime channel Money & Machines.\nRULES:\n{rules}\n"
           f"LESSONS FROM OUR OWN RESULTS: {json.dumps(lessons[-8:])}\n"
           f"{recent_words_note(sb)}"
           f"{trend_note()}"
           f"VIDEO TITLE: {sb['title']}\nCHARACTERS (id: look): {json.dumps(chars)}\nSCRIPT: {lines}\n\n"
           + (f"THE OWNER DIDN'T LIKE THE LAST THUMBNAILS: \"{(sb.get('owner_notes') or {}).get('thumbnail')}\" - "
              "make clearly different ones that fix this.\n" if (sb.get("owner_notes") or {}).get("thumbnail") else "")
           +
           f"Make one concept for each of these recipes, in order: {json.dumps(recipes)}\n"
           "Return JSON {\"concepts\": [...]}, each with: layout, emotion, light, text, accent (copy from the recipe), "
           "who (character id), side (left/right: where the main character stands), scene (background, no people, "
           "10-20 words, a real place from the story), words (thumbnail text in CAPS, obeying the recipe's text "
           "length; must not repeat the title; must be true in the film), and when the layout needs them: number "
           "+ label (number_hero), object (object_hero), who2 + emotion2 (two_characters), labels [before, after] "
           "+ scene_after + emotion_before (before_after). Also 'why': one sentence on why this would make a "
           "viewer curious, honestly.")
    r = ai.generate(ask, want_json=True, max_tokens=2500)
    return r.get("concepts", r) if isinstance(r, dict) else r


def fact_check(sb, concepts):
    """Numbers on a thumbnail must be in the film (the AI double-checks the wording)."""
    from studio import ai
    text = " ".join(l.get("sub") or l["text"] for l in sb["lines"])
    claims = [{"id": c["id"], "text": " ".join(str(c.get(k, "")) for k in ("words", "number", "label"))
               + " " + " ".join(c.get("labels", []))} for c in concepts]
    r = ai.generate("For each thumbnail text, is every fact (numbers, time spans, events) stated in the script? "
                    "Rounding like $22K for twenty-two thousand dollars is fine; inventing or exaggerating is not. "
                    f"Return JSON {{\"bad\": [ids]}}.\nSCRIPT: {text[:9000]}\nTEXTS: {json.dumps(claims)}",
                    want_json=True, max_tokens=300)
    return set(r.get("bad", [])) if isinstance(r, dict) else set()


def plan(slug, seed=None):
    from studio import variety
    sb = json.load(open(os.path.join(ROOT, "episodes", slug, "storyboard.json"), encoding="utf-8"))
    led = learn(variety.load_ledger())
    cartoon = sb.get("style") == "cartoon"
    # (cartoon films: thumbnails use the film's own sets and drawn characters, so no separate object painting)
    recipes = choose(led, seed=seed, skip=("object_hero",) if cartoon else ())
    cs = concepts_ai(sb, recipes)
    drawn = (lambda x: x.get("design")) if cartoon else (lambda x: x.get("face"))
    def canon(v, allowed, default):  # "Quiet Shock" / "quiet-shock" -> "quiet_shock"; unknown -> the recipe's
        v = str(v or "").strip().lower().replace(" ", "_").replace("-", "_")
        return v if v in allowed else default
    for i, c in enumerate(cs):
        c["id"] = "abc"[i]
        c["accent"] = c.get("accent") or recipes[i]["accent"]
        c["emotion"] = canon(c.get("emotion"), EMO, canon(recipes[i].get("emotion"), EMO, "quiet_shock"))
        for k, d in (("emotion_before", "worried"), ("emotion2", "doubtful")):
            if k in c:
                c[k] = canon(c[k], EMO, d)
        c["light"] = canon(c.get("light"), LIGHT, canon(recipes[i].get("light"), LIGHT, next(iter(LIGHT))))
        if not isinstance(c.get("scene"), str) or not c["scene"].strip():  # (the AI sometimes leaves fields out)
            sets = [x.get("prompt", "") for x in sb.get("shots", {}).values() if x.get("set")]
            c["scene"] = (sets[0].split(".")[0] if sets else sb.get("title", "a modern workspace at night"))
        if c.get("layout") == "before_after" and not isinstance(c.get("scene_after"), str):
            c["scene_after"] = c["scene"]
        c["side"] = c.get("side") if c.get("side") in ("left", "right") else "right"
        if cartoon and c.get("layout") == "object_hero":
            c["layout"] = "face_text_split"
        if c.get("who") not in sb["chars"] or not drawn(sb["chars"][c["who"]]):
            c["who"] = next(k for k, x in sb["chars"].items() if drawn(x))
        if c.get("layout") == "two_characters" and (c.get("who2") not in sb["chars"] or c.get("who2") == c["who"]
                                                    or not drawn(sb["chars"][c["who2"]])):
            c["who2"] = next((k for k, x in sb["chars"].items() if drawn(x) and k != c["who"]), None)
            if not c["who2"]:
                c["layout"] = "face_text_split"
        words = re.sub(r"\s+", " ", str(c.get("words", ""))).strip()
        if len(words.split()) > TF["rules"]["max_words"]:
            c["words"] = " ".join(words.split()[:TF["rules"]["max_words"]])
    try:
        bad = fact_check(sb, cs)
    except Exception as e:  # can't check: no numbers or claims on the thumbnail (never risk a misleading one)
        print(f"[thumb_plan] fact check unavailable ({e}): plain thumbnails", flush=True)
        bad = {c["id"] for c in cs}
    try:
        from studio import variety
        recent = variety.recent_films(exclude=slug)
    except Exception:
        recent = []
    names = [x.get("name", "") for x in sb["chars"].values()]
    for c in cs:
        if variety.repeated_words(c.get("words"), recent, allow=names):  # same words as a recent film's thumbnail
            bad.add(c["id"])
    for c in cs:
        if c["id"] in bad:
            c.pop("number", None)
            # a safe, short fallback: the title's first part ("TONY DINH"), never the whole long title over faces
            safe = re.split(r"[:|\-–—]", sb["title"])[0].strip().upper().split()[:TF["rules"]["max_words"]]
            c["words"] = " ".join(safe) if c["layout"] != "face_only" else ""
    out = {"slug": slug, "title": sb["title"], "seed": sb.get("seed", 3100) + 4000,
           "chars": {k: {"desc": x.get("desc", ""), "face": x.get("face"), "design": x.get("design")}
                     for k, x in sb["chars"].items() if drawn(x)},
           "concepts": cs, "style": sb.get("style", "anime")}
    out["paint"] = paint_items(out)
    json.dump(out, open(os.path.join(ROOT, "episodes", slug, "thumbnail.json"), "w", encoding="utf-8"), indent=1,
              ensure_ascii=False)
    return out


if __name__ == "__main__":
    p = plan(sys.argv[1])
    for c in p["concepts"]:
        print(f"{c['id']}: {c['layout']} / {c['emotion']} / {c['light']} - {c.get('words')}  ({c.get('why', '')})")
