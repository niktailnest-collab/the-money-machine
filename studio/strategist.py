"""The strategist: the studio's employee whose whole job is making this channel better every week.

Owner, 16 Dec 2026: "an actual employee whose life is this channel... watches what others do - hooks, titles,
thumbnails, which script writing really works - and works out how we can do it even better, for ourselves, without
copying, and keeps learning because trends change."

Every week (strategist.yml):
  1. scout   - the niche's best recent videos (views relative to channel size, YouTube Data API) and our own
               published films go into data/study_queue.json; Kaggle ("study" job) reads what is said in their first
               5 minutes (captions, else Whisper on the audio).
  2. study   - for each video, the free AI breaks down HOW it works (never what to copy): the hook in the first 30
               seconds, when the promise comes, pace (words per minute, measured), sentence length, how tools and
               numbers are explained, open loops, the narrator's stance, the title formula and, looking at the
               thumbnail itself, its composition. Our own films get the same breakdown plus their real retention.
  3. decide  - compares their techniques with ours and with what our own viewers did, and updates the PLAYBOOK
               (data/playbook.json): a few concrete rules, each with its evidence and status:
                 trial -> used in the next film; kept or dropped once our results show whether it helped.
               At most 3 new trials a week, so every change can be measured. Identity and YouTube's rules are
               guard-rails: never copy words, titles, characters or branding; never clickbait that the film doesn't
               deliver; never advice or income promises.
  4. memo    - a short weekly memo to the owner (Telegram): what's working out there, what we're trying, what our
               last trials did.

The playbook reaches the work through notes(kind): the script writer (hooks, structure, pacing, explanation),
the title and thumbnail planner, and the voices (energy within safe bounds).

python studio/strategist.py scout      -> refresh the study queue (needs YouTube keys)
python studio/strategist.py decide     -> study the transcripts (data/study/transcripts.json) and update the playbook
python studio/strategist.py show       -> print the playbook
"""
import base64
import datetime
import json
import time
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai  # noqa: E402

PLAYBOOK = os.path.join(ROOT, "data", "playbook.json")
QUEUE = os.path.join(ROOT, "data", "study_queue.json")
STUDY = os.path.join(ROOT, "data", "study")
MAX_TRIALS = 3
AREAS = ("hook", "structure", "script", "title", "thumbnail", "voice", "short", "style")  # short: our Shorts' own scripts

IDENTITY = ("Money & Machines: long, animated, character-driven retellings of REAL people's journeys building with "
            "AI in the present era - exactly how they did it, which tools, what it cost, what broke - from public "
            "sources, labelled as dramatisation. The audience (all ages, many young) should understand everything "
            "and feel it's a real story told by people, not an AI summary. Never advice, never 'copy this', never "
            "income promises, never misleading titles or thumbnails, never another creator's words, characters, "
            "titles or branding. Must stay within YouTube's monetization and AI-content rules.")


def load_playbook():
    if os.path.exists(PLAYBOOK):
        try:
            return json.load(open(PLAYBOOK, encoding="utf-8"))
        except Exception:
            pass
    return {"rules": [], "voice": {"narr_ex": 0.6, "char_ex": 0.75}, "memos": []}


def save_playbook(pb):
    json.dump(pb, open(PLAYBOOK, "w", encoding="utf-8"), indent=1, ensure_ascii=False)


# ------------------------------------------------------------------ 1. scout
def scout(n=8):
    """Best recent videos in the niche + our own published films -> data/study_queue.json."""
    from studio import trends, variety
    vids = []
    try:
        from studio.analytics import token
        tok = token()
        if tok:
            got = trends.collect(tok)
            vids = [v for v in got if v["minutes"] >= 4][:n]
            # (owner, 19 Dec 2026: Shorts learn too) - the niche's best Shorts, studied the same way
            vids += [dict(v, short=True) for v in got if v["minutes"] <= 1.05][:3]
    except Exception as e:
        print(f"[strategist] scouting failed: {type(e).__name__} {e}", flush=True)
    ours = [{"id": v["youtube_id"], "title": v.get("title", ""), "channel": "ours", "slug": v["slug"]}
            for v in variety.load_ledger()["videos"]
            if v.get("kind", "long") == "long" and v.get("youtube_id")][-3:] + \
        [{"id": v["youtube_id"], "title": v.get("title", ""), "channel": "ours", "slug": v["slug"], "short": True}
         for v in variety.load_ledger()["videos"] if v.get("kind") == "short" and v.get("youtube_id")][-2:]
    q = {"made": datetime.date.today().isoformat(), "videos": [
        {k: v.get(k) for k in ("id", "title", "channel", "views", "subscribers", "minutes", "outlier", "thumb", "short")}
        for v in vids] + ours}
    json.dump(q, open(QUEUE, "w"), indent=1, ensure_ascii=False)
    print(f"[strategist] study queue: {len(vids)} niche videos + {len(ours)} of ours", flush=True)
    return q


# ------------------------------------------------------------------ 2. study
BREAKDOWN = """You study YouTube craft for a channel. Break down HOW this video works - techniques only, never content to
reuse. Be concrete and measurable where you can.

VIDEO: "{title}" by {channel} ({minutes} min, {views} views, {outlier}x its channel's typical reach).
MEASURED: {wpm} words per minute in the opening; average sentence {sent} words.
OPENING (first minutes, with seconds):
{opening}

Return JSON:
{{"hook": "what happens in the first 30 s and why it holds attention (one sentence)",
  "promise_at": seconds when the viewer learns what they'll get (number or null),
  "structure": "how the story/explanation is set up in the opening",
  "explaining": "how tools, steps and numbers are made easy to follow",
  "voice": "narrator stance and delivery (energy, pauses, humour, first or third person)",
  "title_formula": "the title's pattern in general terms (no copying)",
  "thumbnail": "composition: faces, emotion, words (count), colours, what the eye goes to first",
  "weak_spots": "what could be better",
  "why_it_works": "the single biggest reason, in one sentence"}}"""


def measure(lines):
    text = " ".join(x["text"] for x in lines)
    words = len(text.split())
    span = max(1.0, (lines[-1]["t"] - lines[0]["t"]) if len(lines) > 1 else 60.0)
    sents = [s for s in re.split(r"[.!?]+", text) if s.strip()]
    return round(words / span * 60), round(words / max(1, len(sents)), 1), text


WATCH_PER_WEEK = 8  # (about 30 minutes of the free 8 hours a day)
WATCH_BUDGET_S = 40 * 60  # watching never holds the weekly study up longer than this


def study(transcripts):
    q = json.load(open(QUEUE)) if os.path.exists(QUEUE) else {"videos": []}
    notes, watched, watch_fails, started = [], 0, 0, time.time()
    for v in q["videos"]:
        t = transcripts.get(v["id"], {})
        lines = t.get("lines") or []
        if len(lines) < 5:
            continue
        wpm, sent, text = measure(lines)
        opening = "\n".join(f"[{x['t']:.0f}s] {x['text']}" for x in lines)[:6000]
        imgs = []
        if v.get("thumb"):
            try:
                imgs = [urllib.request.urlopen(v["thumb"], timeout=30).read()]
            except Exception:
                pass
        try:
            b = ai.generate(BREAKDOWN.format(title=v.get("title", ""), channel=v.get("channel", ""),
                                             minutes=v.get("minutes", "?"), views=v.get("views", "?"),
                                             outlier=v.get("outlier", "?"), wpm=wpm, sent=sent, opening=opening),
                            want_json=True, max_tokens=1800, images=imgs or None)
        except Exception as e:
            print(f"[strategist] {v['id']}: {type(e).__name__}", flush=True)
            continue
        if isinstance(b, dict):
            b.update(id=v["id"], title=v.get("title"), channel=v.get("channel"), wpm=wpm, sentence_words=sent,
                     outlier=v.get("outlier"), short=bool(v.get("short")))
            if watched < WATCH_PER_WEEK and watch_fails < 3 and time.time() - started < WATCH_BUDGET_S:
                # how it's made, from its picture and sound (studio/watcher.py); a busy day stops early
                try:
                    from studio import watcher
                    prod = watcher.watch(v["id"], short=bool(v.get("short")))
                except Exception as e:
                    prod = None
                    print(f"[strategist] watching {v['id']}: {type(e).__name__}", flush=True)
                if prod:
                    b["production"] = prod
                    watched += 1
                else:
                    watch_fails += 1
            notes.append(b)
    return notes


# ------------------------------------------------------------------ 3. decide
DECIDE = """{identity}

You are this channel's strategist. Its success is your whole job. Below: how this week's best videos in our niche
work, how OUR films work and how our viewers responded, and our current playbook with the results of earlier trials.

Decide what to change. Rules for you:
- Learn from WHY things work, then design our OWN better version that fits our identity. Never copy words, titles,
  characters, formats or branding.
- Only concrete, testable rules a writer, voice director or designer can follow (e.g. "open on the moment of highest
  stakes, with a date and a number, then cut back to before" - not "be engaging").
- Prefer what makes real information easy and gripping for a general audience over hype. No clickbait the film
  doesn't deliver, no income promises, no advice, nothing against YouTube's rules.
- At most {max_new} NEW trial rules. Drop trials our results show didn't help; keep ones that did.
- Videos marked "short": true are YouTube Shorts. Rules learned from them go in area "short" (our 45-second
  Shorts each have their own script for viewers who never saw the film: the first 3 seconds, the hook text, which
  lines keep people, where they swipe away, the ending). Don't apply Shorts lessons to the long films or back.
- Breakdowns may carry "production": how the video is MADE, measured by watching its picture and sound (camera
  changes per minute, shot sizes, camera moves, graphics, sound effects and what they land on, music, silences).
  Compare the best videos' production with ours ({ours_style}). If a clear, repeated difference could keep viewers
  watching, propose at most ONE rule in area "style" with "knobs": the setting(s) to change and the new value,
  within these limits: {style_bounds}. Small steps (never more than half-way to a limit at once). Only if no other
  style rule is on trial. Never propose a style rule from one video alone.
- Keep or drop a trial only from the results of the videos that used it ("rules_tried"), compared with ours that
  didn't: films judge film rules and "style" rules (watch time, where viewers leave); Shorts ("kind": "short")
  judge "short" rules (how much of the Short people watched, subscribers per 1,000 views). Too few results yet:
  leave it on trial.
- voice: you may nudge delivery energy within bounds (narrator 0.45-0.8, characters 0.6-0.9; default 0.6/0.75)
  if the evidence says our delivery feels flat or over-acted.

THEIR VIDEOS:
{theirs}

OUR FILMS (with what viewers did):
{ours}

CURRENT PLAYBOOK:
{playbook}

Return JSON:
{{"new_rules": [{{"area": one of {areas}, "rule": "...", "why": "evidence in one sentence", "evidence": [video ids],
                 "knobs": {{"only for area style": "setting: new value"}}}}],
  "keep": [rule ids whose trials worked], "drop": [rule ids that didn't help or no longer fit],
  "voice": {{"narr_ex": number, "char_ex": number}},
  "memo": "4-6 plain sentences for the channel owner: what's working out there right now, what we will try next and
           why, and what our last trials did. No jargon."}}"""


def our_results():
    from studio import variety
    out = []
    for v in variety.load_ledger()["videos"]:
        if v.get("youtube_id"):  # films AND Shorts (20 Dec 2026: "short" rules are judged by Shorts' results)
            r = v.get("results", {})
            out.append({"slug": v["slug"], "kind": v.get("kind", "long"), "title": v.get("title"),
                        "rules_tried": v.get("playbook_rules", []),
                        "views": r.get("views"), "avg_watched_pct": r.get("avg_view_pct"), "ctr": r.get("ctr"),
                        "subs_per_1k": r.get("subs_per_1k"), "score": r.get("score"), "drops": r.get("drops")})
    return [o for o in out if o["kind"] != "short"][-6:] + [o for o in out if o["kind"] == "short"][-6:]


def decide(transcripts):
    pb = load_playbook()
    notes = study(transcripts)
    theirs = [n for n in notes if n.get("channel") != "ours"]
    ours = [n for n in notes if n.get("channel") == "ours"]
    if not theirs and not ours:
        print("[strategist] nothing could be studied this week", flush=True)
        pb["empty_weeks"] = pb.get("empty_weeks", 0) + 1
        save_playbook(pb)
        if pb["empty_weeks"] in (2, 6):  # nothing readable two weeks running: tell the owner once (and later)
            from studio import notify
            notify.telegram("⚠️ The strategist couldn't read any videos for 2 weeks (YouTube may be blocking the "
                            "free servers, or the YouTube keys stopped working). Films still get made as usual.")
        return pb
    pb["empty_weeks"] = 0
    os.makedirs(STUDY, exist_ok=True)
    week = datetime.date.today().isoformat()
    json.dump(notes, open(os.path.join(STUDY, f"{week}.json"), "w"), indent=1, ensure_ascii=False)
    active = [r for r in pb["rules"] if r.get("status") in ("trial", "kept")]
    from engine import style
    from studio import watcher
    r = ai.generate(capabilities() + "\nEvery new rule must be doable with exactly these.\n\n" +
                    DECIDE.format(identity=IDENTITY, max_new=MAX_TRIALS, areas=list(AREAS),
                                  ours_style=json.dumps(watcher.ours_now()),
                                  style_bounds=json.dumps({k: [style.BOUNDS[k], style.DESCRIBE[k]] for k in style.BOUNDS}),
                                  theirs=json.dumps(theirs, ensure_ascii=False)[:14000],
                                  ours=json.dumps({"breakdowns": ours, "results": our_results()},
                                                  ensure_ascii=False)[:6000],
                                  playbook=json.dumps(active, ensure_ascii=False)[:5000]),
                    want_json=True, max_tokens=3000, strong=True)
    if not isinstance(r, dict):
        return pb
    ids = {x["id"] for x in pb["rules"]}
    for x in pb["rules"]:
        if x["id"] in (r.get("keep") or []) and x.get("status") == "trial" and x.get("tried_in"):
            x["status"] = "kept"  # (only after it was actually used in a film)
        if x["id"] in (r.get("drop") or []) and x.get("status") in ("trial", "kept"):
            x["status"], x["dropped"] = "dropped", week
    n = len(pb["rules"])
    for i, nr in enumerate([x for x in (r.get("new_rules") or []) if isinstance(x, dict)][:MAX_TRIALS]):
        if nr.get("area") not in AREAS or not str(nr.get("rule", "")).strip() or guard(nr["rule"]):
            continue
        rid = f"R{n + i + 1:03d}"
        while rid in ids:
            n += 1
            rid = f"R{n + i + 1:03d}"
        knobs = {}
        if nr["area"] == "style":  # a style trial changes real settings: bounded, small steps, one at a time
            if any(x.get("area") == "style" and x.get("status") == "trial" for x in pb["rules"]):
                continue
            now_s = style.load()
            for k2, v2 in style.bounded(nr.get("knobs")).items():
                lo, hi = style.BOUNDS[k2]
                lim = hi if v2 > now_s[k2] else lo
                knobs[k2] = round(now_s[k2] + max(-abs(lim - now_s[k2]) / 2, min(abs(lim - now_s[k2]) / 2,
                                                                             v2 - now_s[k2])), 2)
            knobs = {k2: v2 for k2, v2 in knobs.items() if v2 != now_s[k2]}
            if not knobs:
                continue
        pb["rules"].append({"id": rid, "area": nr["area"], "rule": str(nr["rule"])[:400],
                            "why": str(nr.get("why", ""))[:300], "evidence": nr.get("evidence", [])[:5],
                            "status": "trial", "added": week, "tried_in": [], **({"knobs": knobs} if knobs else {})})
        ids.add(rid)
    v = r.get("voice") or {}
    try:
        pb["voice"] = {"narr_ex": min(0.8, max(0.45, float(v.get("narr_ex", pb["voice"]["narr_ex"])))),
                       "char_ex": min(0.9, max(0.6, float(v.get("char_ex", pb["voice"]["char_ex"]))))}
    except (TypeError, ValueError):
        pass
    pb["memos"] = (pb.get("memos", []) + [{"week": week, "memo": str(r.get("memo", ""))[:1200]}])[-12:]
    try:  # every new rule must be doable by the engine (rewritten to fit, or set aside as an idea to build)
        pb = fit(pb)
    except Exception as e:
        print(f"[strategist] fit check: {type(e).__name__} {e}", flush=True)
    save_playbook(pb)
    if r.get("memo"):
        from studio import notify
        notify.telegram("🧠 This week's strategy notes: " + str(r["memo"])[:1100])
    return pb


GUARD = re.compile(r"\bcopy\b|\bsame title\b|guarantee|get rich|passive income|you can (do|make)|\bsteal\b|"
                   r"clickbait|mislead|fake|exaggerate the (numbers|results)|income claim", re.I)


def guard(rule):
    """True if a proposed rule crosses the channel's lines (it's then ignored)."""
    return bool(GUARD.search(rule))


# ------------------------------------------------------------------ 4. use
def capabilities():
    """What our films can actually show and do, read from the engine itself (so it grows as the engine grows)."""
    from engine.cartoon_spec import POSE_NAMES, INSERTS, MOOD_NAMES
    from engine import shows as SH, style, extras
    sfx = sorted(f for f in os.listdir(os.path.join(ROOT, "assets", "sfx")) if "." not in f)
    return ("WHAT OUR FILMS CAN DO (2D cut-out cartoon made in code): characters on painted sets with lip sync; "
            f"gestures: {', '.join(sorted(POSE_NAMES))}; moods: {', '.join(sorted(MOOD_NAMES))}; "
            f"full-screen inserts: {', '.join(INSERTS)}; animated explainer graphics: {', '.join(SH.KINDS)} "
            f"(icons: {', '.join(SH.ICONS)}); captions with the speaker's name; chapter cards; "
            f"automatic camera (wide, medium, close, two-shot, moves) tuned by: {', '.join(style.DESCRIBE.values())}; "
            f"sound effects: {', '.join(sfx)}; music moods per scene; narration and character voices; a separate "
            "45-second Short with its own script."
            + (f" Built by the studio itself: {extras.describe()}." if extras.describe() else "") +
            " Anything else (a new graphic, gesture, prop, effect or sound drawn in code) the studio's builder can "
            "BUILD (owner, 20 Dec 2026: no limits) - say what it needs. Never: real footage of real people, real "
            "logos or app screenshots, famous characters, anything that breaks YouTube's rules.")


def features():
    """Every feature name the engine has (a rule may only use these)."""
    from engine.cartoon_spec import POSE_NAMES, INSERTS, MOOD_NAMES
    from engine import shows as SH, style
    sfx = [f for f in os.listdir(os.path.join(ROOT, "assets", "sfx")) if "." not in f]
    from engine import extras
    x = extras.load()
    return (set(POSE_NAMES) | set(INSERTS) | set(MOOD_NAMES) | set(SH.KINDS) | set(SH.ICONS) | set(sfx) |
            set(x["effects"]) | set(x["sounds"]) |
            set(style.DESCRIBE) | {"caption", "chapter card", "narration", "dialogue", "music", "camera", "close-up",
                                   "wide shot", "two-shot", "camera move", "set", "title", "thumbnail", "short",
                                   "hook text", "end card", "pause", "voice"})


def fit(pb=None):
    """Each untried rule must be doable with what the engine can do (20 Dec 2026: rules like "an animated receipt"
    or "pulls the AI out of a drawer" would silently never happen). Every rule is said again in the engine's own
    feature names, and the code checks those names exist; otherwise it is set aside in "needs_build" (ideas for
    building the engine further, listed for the owner, never tried by accident)."""
    from studio import ai
    pb = pb or load_playbook()
    todo = [r for r in pb["rules"] if r.get("status") == "trial" and not r.get("tried_in") and not r.get("fit")]
    if not todo:
        return pb
    names = features()
    r = ai.generate(capabilities() + "\n\nThese are new rules for our next films. Be strict. For each rule, either "
                    "say it again using ONLY the features above (same purpose; name each feature exactly as listed) "
                    "and list the features it uses, or, if its idea needs anything not listed (a new object, prop, "
                    "gesture, graphic, effect, live footage...), mark it 'build' and say what would need building. "
                    "Rules about titles, thumbnails, the script's words or its structure use no special features: "
                    "uses = []. JSON {\"rules\": [{\"id\": \"...\", \"verdict\": \"fits|build\", \"rule\": \"the rule in "
                    "our features' words\", \"uses\": [\"exact feature names\"], \"needs\": \"what to build\"}]}\nRULES: " +
                    json.dumps([{"id": x["id"], "area": x["area"], "rule": x["rule"]} for x in todo]),
                    want_json=True, max_tokens=2500, strong=True)
    by = {x["id"]: x for x in todo}
    for v in r.get("rules", []) if isinstance(r, dict) else []:
        x = by.get(v.get("id"))
        if not x:
            continue
        uses = [str(u).strip().lower() for u in (v.get("uses") or []) if str(u).strip()]
        unknown = [u for u in uses if u not in {n.lower() for n in names}]
        if v.get("verdict") == "fits" and not unknown and isinstance(v.get("rule"), str) and v["rule"].strip():
            if v["rule"].strip() != x["rule"]:
                x["was"], x["rule"] = x.get("was") or x["rule"], v["rule"].strip()[:400]
            x["fit"], x["uses"] = "fits", uses
        else:
            x["status"], x["fit"] = "needs_build", "build"
            pb.setdefault("needs_build", []).append({"id": x["id"], "idea": x.get("was") or x["rule"], "state": "open",
                                                    "needs": str(v.get("needs") or ", ".join(unknown))[:300]})
    return pb


def notes(kind):
    """Playbook rules for one consumer ('' if none). kind: writer | title | thumbnail."""
    try:
        pb = load_playbook()
        rules = shown(pb, kind)
        if not rules:
            return ""
        return "OUR PLAYBOOK (learned from what works; follow these): " + " ".join(
            f"[{r['id']}] {r['rule']}" for r in rules[-8:])
    except Exception as e:
        print(f"[strategist] notes unavailable: {type(e).__name__}", flush=True)
        return ""


def shown(pb, kind):
    """The rules a consumer actually gets (the newest 8 of its areas) - also what a film is credited with."""
    areas = {"writer": ("hook", "structure", "script", "voice"), "title": ("title",), "thumbnail": ("thumbnail",),
             "short": ("short",), "style": ("style",)}[kind]
    return [r for r in pb["rules"] if r.get("status") in ("trial", "kept") and r.get("area") in areas][-8:]


def shown_ids():
    pb = load_playbook()
    return [r["id"] for k in ("writer", "title", "thumbnail", "short", "style") for r in shown(pb, k)]


def voice_energy():
    try:
        v = load_playbook().get("voice", {})
        return float(v.get("narr_ex", 0.6)), float(v.get("char_ex", 0.75))
    except Exception:
        return 0.6, 0.75


def record_use(slug):
    """Called when a film is approved: which trial/kept rules it was written with (so results can judge them)."""
    pb = load_playbook()
    p = os.path.join(ROOT, "episodes", slug, "storyboard.json")
    used = json.load(open(p, encoding="utf-8")).get("playbook_rules", []) if os.path.exists(p) else []
    for r in pb["rules"]:
        if r["id"] in used and slug not in r.setdefault("tried_in", []):
            r["tried_in"].append(slug)
    save_playbook(pb)
    return used


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "show"
    if a == "scout":
        scout()
    elif a == "fit":  # check the rules on trial against what the engine can do (also run after every decide)
        save_playbook(fit())
    elif a == "decide":
        p = os.path.join(STUDY, "transcripts.json")
        decide(json.load(open(p)) if os.path.exists(p) else {})
    else:
        print(json.dumps(load_playbook(), indent=1, ensure_ascii=False))
