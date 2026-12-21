"""The channel's self-improvement brain: keep every video different, and learn which choices work.

- `data/videos.json` is the ledger: one entry per published (or finished) video with its recipe, measurable
  features and, once YouTube Analytics is connected, its results.
- `choose(ledger)` picks the next recipe: one option per dimension of studio/formats.json. It uses Thompson
  sampling (each option keeps a success/failure score learned from results), keeps a share of pure exploration so
  the channel never gets stuck on one formula, and refuses picks that are too close to recent videos.
- `too_similar(recipe, features, ledger)` is the gate used by the storyboard checker.
- `learn(ledger)` turns results into option scores (run by the weekly analytics job).

python studio/variety.py next            -> propose the next recipe (with reasons)
python studio/variety.py check <slug>    -> compare a storyboard against the ledger
python studio/variety.py report          -> plain-language summary of what is working
"""
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FORMATS = json.load(open(os.path.join(ROOT, "studio", "formats.json"), encoding="utf-8"))
LEDGER = os.path.join(ROOT, "data", "videos.json")


def load_ledger():
    return json.load(open(LEDGER, encoding="utf-8")) if os.path.exists(LEDGER) else {"videos": []}


def save_ledger(ledger):
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    json.dump(ledger, open(LEDGER, "w", encoding="utf-8"), indent=1, ensure_ascii=False)


def features(sb):
    """Measurable things about a storyboard that make videos feel alike, beyond the recipe."""
    lines = sb["lines"]
    beats = [b for b in sb["beats"] if "lines" in b]
    calls = sum(1 for b in beats if any(s.startswith("call:") for s in b["shots"]))
    narr = sum(1 for l in lines if l["spk"] == "narr")
    chapters = sum(1 for b in sb["beats"] if "chapter" in b)
    return {"call_share": round(calls / max(1, len(beats)), 2), "narrator_share": round(narr / max(1, len(lines)), 2),
            "chapters": chapters, "lines": len(lines), "has_recap": bool(sb.get("recap")),
            "cast": sorted(c for c, v in sb["chars"].items()  # (drawn films: no painted faces, a drawn design)
                           if v.get("face") or (sb.get("style") == "cartoon" and v.get("design")))}


def diff_count(a, b):
    return sum(1 for d in FORMATS["dimensions"] if a.get(d) != b.get(d))


def feature_gap(f1, f2):
    """0 = the same feel, higher = more different (call/narrator share, chapter count, recap)."""
    return (abs(f1["call_share"] - f2["call_share"]) * 3 + abs(f1["narrator_share"] - f2["narrator_share"]) * 3
            + min(abs(f1["chapters"] - f2["chapters"]), 4) * 0.25 + (f1["has_recap"] != f2["has_recap"]))


def too_similar(recipe, feats, ledger, slug=None):
    """Plain-language problems if this video would feel like a recent one. Empty list = different enough."""
    rules = FORMATS["rules"]
    past = [v for v in ledger["videos"] if v.get("kind", "long") == "long" and v["slug"] != slug]
    past = past[-rules["recent_window"]:]
    errs = []
    if not recipe:
        return ["no 'recipe' in the storyboard (run: python studio/variety.py next)"]
    for d, opts in FORMATS["dimensions"].items():
        if recipe.get(d) not in opts:
            errs.append(f"recipe: '{d}' must be one of {', '.join(opts)}")
    if past:
        n = diff_count(recipe, past[-1]["recipe"])
        if n < rules["min_changes_vs_last"]:
            errs.append(f"too close to the last video '{past[-1]['slug']}': only {n} of "
                        f"{len(FORMATS['dimensions'])} format choices differ (need {rules['min_changes_vs_last']})")
        for v in past[:-1]:
            n = diff_count(recipe, v["recipe"])
            if n < rules["min_changes_vs_recent"]:
                errs.append(f"too close to '{v['slug']}': only {n} format choices differ "
                            f"(need {rules['min_changes_vs_recent']})")
        if feats and past[-1].get("features") and not recipe.get("_screenwriter") \
                and feature_gap(feats, past[-1]["features"]) < 0.6:
            # (screenwriter films: every film shares the same on-screen mix by design - its recipe and the
            # judge keep films different; this measure only produced rewrites that couldn't change it)
            errs.append(f"feels like '{past[-1]['slug']}' on screen (same mix of calls, narration and chapters)")
    return errs


# ------------------------------------------------------------------ not the same words twice (20 Dec 2026)
# Over months, the writers drifted to the same title shapes ("X: The 36-Hour Y"), the same Short hooks, the same
# thumbnail words and the same kinds of places (a dim home office at night, a cosy cafe). Each new film now sees
# what the recent ones used, and a title too close to a recent one is sent back.
STOP = {"the", "a", "an", "of", "to", "and", "in", "on", "for", "with", "how", "his", "her", "their", "from", "by",
        "is", "was", "at", "it", "that", "this", "who", "what", "into", "one", "i", "my", "he", "she", "they"}
RECENT_N = 8


def _words(text):
    import re
    return [w for w in re.findall(r"[a-z0-9$]+", str(text or "").lower()) if w not in STOP]


def _shape(title):
    """The pattern of a title without its subject: 'Tony Dinh: The 36-Hour Interface' -> 'the #-hour interface'."""
    import re
    t = str(title or "").lower()
    t = t.split(":", 1)[1] if ":" in t else t
    return re.sub(r"\d[\d,.]*", "#", t).strip()


def _place_kind(prompt):
    """'A cozy, dimly lit cafe in Ho Chi Minh City, 2022. Wooden tables...' -> 'cozy dimly lit cafe'."""
    import re
    first = str(prompt or "").split(".")[0]
    first = re.split(r"\b(?:in|at|near|on)\b\s+[A-Z]", first)[0]
    first = re.sub(r",?\s*\b(19|20)\d\d\b", "", first)
    first = re.sub(r"^(a|an|the)\s+", "", first.strip(), flags=re.I)
    return " ".join(first.lower().replace(",", " ").split())[:60]


def recent_films(ledger=None, n=RECENT_N, exclude=None, root=None):
    """What the last few films used: title, the Short's hook, thumbnail words and kinds of places."""
    root = root or ROOT
    ledger = ledger if ledger is not None else load_ledger()
    out = []
    for v in [x for x in ledger.get("videos", []) if x.get("kind", "long") in ("long", "film")
              and x.get("slug") != exclude][-n:]:
        f = {"slug": v.get("slug"), "title": v.get("title", ""), "hook": "", "words": [], "places": []}
        d = os.path.join(root, "episodes", str(v.get("slug")))
        try:
            sb = json.load(open(os.path.join(d, "storyboard.json"), encoding="utf-8"))
            f["title"] = f["title"] or sb.get("title", "")
            f["hook"] = ((sb.get("short") or {}).get("hook") if isinstance(sb.get("short"), dict) else "") or \
                ((sb.get("trailer") or {}).get("hook") if isinstance(sb.get("trailer"), dict) else "") or ""
            kinds = [_place_kind(x.get("prompt", "")) for x in (sb.get("shots") or {}).values() if isinstance(x, dict)]
            f["places"] = list(dict.fromkeys(k for k in kinds if k))[:8]
        except (OSError, ValueError):
            pass
        try:
            tc = json.load(open(os.path.join(d, "thumb_choice.json"), encoding="utf-8"))
            f["words"] = list(dict.fromkeys(str(o.get("words", "")).strip() for o in tc.get("options", [])
                                            if str(o.get("words", "")).strip()))
        except (OSError, ValueError):
            pass
        out.append(f)
    return out


def avoid_text(recent):
    """A note for the writers: what the recent films already used (be different, stay true)."""
    if not recent:
        return ""
    parts = ["RECENT FILMS ON OUR CHANNEL - make this one feel different (stay true to the facts; never reuse "
             "their title wording or shape, Short hook, thumbnail words or the same kinds of places when the story "
             "allows other real places):"]
    for f in recent:
        parts.append(f"- \"{f['title']}\"" + (f"; Short hook: \"{f['hook']}\"" if f.get("hook") else "")
                     + (f"; thumbnail words: {', '.join(f['words'][:3])}" if f.get("words") else "")
                     + (f"; places: {', '.join(f['places'][:5])}" if f.get("places") else ""))
    return "\n".join(parts)


def title_problems(title, recent):
    """Plain problems if a title is too close to a recent film's (same words or the same shape)."""
    import difflib
    errs = []
    mine = set(_words(title))
    for f in recent:
        other = set(_words(f.get("title")))
        if mine and other and len(mine & other) / len(mine | other) >= 0.5:
            errs.append(f"title too close to a recent film's \"{f['title']}\" (same words): find a new angle")
        elif _shape(title) and (difflib.SequenceMatcher(None, _shape(title), _shape(f.get("title"))).ratio() >= 0.8
                                or (len(_shape(title).split()) >= 3 and
                                    _shape(title).split()[:-1] == _shape(f.get("title")).split()[:-1])):
            errs.append(f"title has the same shape as a recent film's \"{f['title']}\": use a different pattern")
    return errs


def repeated_words(words, recent, allow=()):
    """True if these thumbnail words were already used by a recent film (names of this film's people allowed)."""
    import re
    w = re.sub(r"[^a-z0-9$%]+", " ", str(words or "").lower()).strip()
    if not w or w in {re.sub(r"[^a-z0-9$%]+", " ", str(a or "").lower()).strip() for a in allow}:
        return False
    return any(w == re.sub(r"[^a-z0-9$%]+", " ", x.lower()).strip() for f in recent for x in f.get("words", []))


def option_scores(ledger):
    """Beta(success, failure) per option, learned from videos that have a result score (0..1)."""
    sc = {d: {o: [1.0, 1.0] for o in opts} for d, opts in FORMATS["dimensions"].items()}
    for v in ledger["videos"]:
        s = v.get("results", {}).get("score")
        if s is None or v.get("kind", "long") != "long":  # Shorts learn separately (tool_shorts / shorts_plan)
            continue
        for d, o in v.get("recipe", {}).items():
            if d in sc and o in sc[d]:
                sc[d][o][0] += s
                sc[d][o][1] += 1 - s
    return sc


def choose(ledger, seed=None, tries=500):
    rng = random.Random(seed)
    sc = option_scores(ledger)
    explore = FORMATS["rules"]["explore_share"]
    for _ in range(tries):
        recipe = {}
        for d, opts in FORMATS["dimensions"].items():
            if rng.random() < explore:
                recipe[d] = rng.choice(list(opts))
            else:
                recipe[d] = max(opts, key=lambda o: rng.betavariate(*sc[d][o]))
        if not too_similar(recipe, None, ledger):
            return recipe
    raise SystemExit("could not find a recipe different enough from recent videos")


def learn(ledger):
    """Turn raw results into a 0..1 score per video, relative to the channel's own median (needs 2+ videos)."""
    vids = [v for v in ledger["videos"] if v.get("results", {}).get("views", 0) >= 100
            and v.get("kind", "long") == "long"]  # long videos are compared with long videos only
    if len(vids) < 2:
        return ledger

    def med(k):
        xs = sorted(v["results"].get(k, 0) for v in vids)
        return xs[len(xs) // 2] or 1e-9

    m = {k: med(k) for k in ("avg_view_pct", "ctr", "subs_per_1k")}
    for v in vids:
        r = v["results"]
        rel = (0.5 * r.get("avg_view_pct", 0) / m["avg_view_pct"] + 0.3 * r.get("ctr", 0) / m["ctr"]
               + 0.2 * r.get("subs_per_1k", 0) / m["subs_per_1k"])
        r["score"] = round(max(0.0, min(1.0, rel / 2)), 3)  # 1.0 relative = 0.5 (average for this channel)
    return ledger


def report(ledger):
    sc = option_scores(ledger)
    out = []
    for d, opts in sc.items():
        ranked = sorted(opts.items(), key=lambda kv: -kv[1][0] / sum(kv[1]))
        best, (a, b) = ranked[0]
        n = round(a + b - 2, 1)
        out.append(f"{d}: best so far '{best}' ({a / (a + b):.0%} from {n} results)" if n else
                   f"{d}: no results yet")
    lessons = ledger.get("lessons", [])
    if lessons:
        out.append("Lessons from viewer drop-off: " + "; ".join(lessons[-5:]))
    return "\n".join(out)


if __name__ == "__main__":
    led = load_ledger()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "next"
    if cmd == "next":
        r = choose(led)
        print(json.dumps(r, indent=1))
        for d, o in r.items():
            print(f"- {d}: {o}: {FORMATS['dimensions'][d][o]}")
    elif cmd == "check":
        sys.path.insert(0, ROOT)
        from studio import storyboard as SB
        sb = SB.load(sys.argv[2])
        p = too_similar(sb.get("recipe"), features(sb), led, sb["slug"])
        print("\n".join(p) if p else "different enough from recent videos")
        sys.exit(1 if p else 0)
    elif cmd == "report":
        print(report(learn(led)))
