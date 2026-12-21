"""Honest AI-tool Shorts: one real tool, one idea, 30-50 seconds, told by the channel's host in the anime style.

python studio/tool_shorts.py topics                 -> data/tool_topics.json (5 tools worth a Short, with reasons)
python studio/tool_shorts.py research "<tool>" <slug> -> episodes/<slug>/research.json (verified claims only)
python studio/tool_shorts.py write <slug> ["notes"] -> episodes/<slug>/storyboard.json (a ~45 s mini storyboard)

The Short runs through the same studio as the films: Kaggle paints the shots and records the voices, film_cut
cuts it, and the storyboard's "trailer" section (every line, vertical crop) becomes the 9:16 Short. The owner
approves the script and the result on Telegram; then it joins the Shorts calendar (studio/shorts_queue.py).

Rules (docs/SHORTS.md): hook in the first 2 seconds, ONE idea, 110-150 spoken words, a loop-friendly last line,
facts only from verified claims (with today's date: prices change), one honest limitation, never sponsored-sounding,
no "this will make you money", no advice. Formats rotate (studio/formats.json "tool_short" dimensions).
"""
import datetime
import json
import os
import random
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai, search  # noqa: E402

HOST = "mai"  # the channel's recurring host (approved face and voice in char_bank / voices)
FORMATS = {
    "structure": {
        "one_trick": "show ONE thing the tool does unusually well, as a tiny before/after story",
        "hype_vs_reality": "what people claim about it vs what it actually does (from the claims), fair to both",
        "three_facts": "three quick surprising true facts about it, counting down",
        "who_its_for": "who it really helps and who should skip it, with one concrete example each",
    },
    "hook": {
        "question": "open with a question the viewer wants answered",
        "number": "open with the most surprising true number",
        "myth": "open with a common belief, then flip it",
    },
}
RULES = """SHORT RULES (owner, locked):
- 9 to 14 lines, 110 to 150 spoken words in total (about 40-50 seconds). Line 1 is the hook and must work in 2 seconds.
- ONE idea. Plain words a 14-year-old understands. The host speaks most lines to the viewer; the narrator "narr"
  may say at most 2 short lines.
- Only facts from the CLAIMS list; any number in 'sub' must come from a claim. Prices, limits, plans and model
  names change fast: use them ONLY from claims marked RECENT, and say "as of {month}". Never present an OLD claim
  as current. Include ONE honest limitation or downside from the claims.
- ONE idea, told as a tiny story or a clear contrast, not a list of features. Pick the single most surprising
  true thing and build the Short around it.
- No hype words (insane, game-changer, crazy), no "this will make you money", no advice to buy, not sponsored-
  sounding. Never claim we tested it ourselves unless a claim says so; say what reviewers or the makers report.
- The last line loops back to the hook (a viewer re-watching should feel it connect) or asks one honest question.
- Spoken 'text' writes numbers as words; 'sub' may use digits.
FORMAT RULES (locked look):
- 4 to 7 shots. Anime film stills, one moment each, waist-up or closer when a person is in it, hands out of frame,
  no text, no logos, no brand names, no readable screens. The host's talking shots: "{mai}" facing the viewer,
  face clearly visible, different places/poses so it doesn't look static. Other shots: "no people" scenes that
  show the use case (a desk, a city, a document, a studio).
- Every beat uses 1 shot; a line with "talk": "<shot id>" only when the host's face is in that shot.
- Moods: intro lift build hype tension outro. Sound effects: pop ping click whoosh chime."""


EDITOR = """You are the editor of a YouTube Shorts channel. Judge this Short script honestly (score 1-10):
- Would the first line stop a scroll in 2 seconds? (a question, a surprise or a contrast - not a dry fact)
- Is it ONE idea told as a tiny story or contrast, not a list of features?
- Does every line earn its place? Plain words? Does the last line loop back or ask one honest question?
- Honesty: is anything presented as current that comes from an OLD claim? Any hype or advice?
Return JSON {"score": n, "problems": ["specific fix", ...]}. Score 8+ only if you would watch it to the end.
SCRIPT: """


def topics(n=5):
    """Find AI tools worth an honest Short: recent, real, useful to ordinary people, creators or founders."""
    seen = set()
    for p in ("data/shorts_queue.json",):
        if os.path.exists(os.path.join(ROOT, p)):
            seen |= {i["title"].lower() for i in json.load(open(os.path.join(ROOT, p)))["items"]}
    hits = []
    for q in ("Show HN AI tool", "AI app launch", "open source AI model release"):
        hits += [f"{h.get('title')} ({h.get('points', 0)} points) {h.get('url', '')}" for h in search.hn(q, 15)]
        time.sleep(1)
    for q in ("new AI tool launched this week", "best new AI tools this month review"):
        hits += [f"{r.get('title')} {r.get('url')}" for r in search.search(q, 8)]
        time.sleep(1)
    r = ai.generate("From these recent links, pick the " + str(n) + " AI tools that would make the best honest "
                    "YouTube Short for a general audience (useful, real, available to try now, not a crypto or "
                    "'make money' scheme). Skip tools already covered: " + json.dumps(sorted(seen)[:40]) +
                    "\nLINKS:\n" + "\n".join(hits[:80]) + "\nReturn JSON {\"tools\": [{\"tool\": \"name\", "
                    "\"hook\": \"why viewers would care, one line\", \"url\": \"source\"}]}",
                    want_json=True, max_tokens=2000)
    tools = (r.get("tools", []) if isinstance(r, dict) else [])[:n]
    json.dump({"made": datetime.date.today().isoformat(), "tools": tools},
              open(os.path.join(ROOT, "data", "tool_topics.json"), "w"), indent=1, ensure_ascii=False)
    return tools


def research(tool, slug, max_pages=10):
    from studio.research import corroborate, norm, rate_sources
    urls = []
    for q in (f"{tool} AI", f"{tool} review", f"{tool} pricing", f"{tool} launch announcement",
              f"{tool} limitations problems"):
        urls += [r["url"] for r in search.search(q, 6)]
        time.sleep(1)
    urls += [h["url"] for h in search.hn(tool, 8) if h.get("url")]
    pages = {}
    key = tool.split()[0].lower()
    for u in dict.fromkeys(urls):
        if len(pages) >= max_pages or re.search(r"youtube\.com|twitter\.com|x\.com|tiktok|instagram|facebook", u):
            continue
        t = search.read(u)
        if len(t) > 600 and key in t.lower():
            pages[u] = t
        time.sleep(1)
    claims, rejected = [], 0
    for url, text in pages.items():
        try:
            r = ai.generate(
                f"Below is a web page about the AI tool {tool}. List useful facts for a short honest explainer: what "
                "it does, who made it, when it launched, price and free tier, key features, limits, complaints, "
                "user numbers, how people use it. Copy an EXACT phrase from the page as 'quote' (max 40 words). "
                "Never add facts not on the page. self_reported=true when the number comes from the makers.\n"
                "Return JSON {\"claims\": [{\"claim\", \"quote\", \"date\", \"kind\" (feature|price|number|limit|"
                f"event|quote), \"self_reported\"}}]}}\n\nPAGE ({url}):\n{text[:40000]}", want_json=True,
                max_tokens=6000)
        except ai.AIUnavailable:
            raise
        except Exception as e:
            print(f"[tool] extract {url[:60]}: {e}", flush=True)
            continue
        nt = norm(text)
        for c in (r.get("claims", []) if isinstance(r, dict) else []):
            if len(norm(c.get("quote", ""))) >= 12 and norm(c.get("quote", "")) in nt:
                c["url"] = url
                claims.append(c)
            else:
                rejected += 1
    tiers = rate_sources(tool, list(pages))
    for i, c in enumerate(claims, 1):
        c["id"], c["source"] = f"C{i:03d}", tiers.get(c["url"], "aggregator")
    corroborate(claims)
    out = {"subject": tool, "product": tool, "kind": "tool_short", "made": datetime.date.today().isoformat(),
           "ai": ai.last_model, "pages": list(pages), "claims": claims, "rejected_unverified": rejected}
    d = os.path.join(ROOT, "episodes", slug)
    os.makedirs(d, exist_ok=True)
    json.dump(out, open(os.path.join(d, "research.json"), "w"), indent=1, ensure_ascii=False)
    print(f"[tool] {len(claims)} verified claims from {len(pages)} pages ({rejected} dropped)", flush=True)
    try:  # official screenshots / demo clips / logo, only if the maker's published terms allow media use
        from studio import press_kit
        press_kit.gather(tool, slug)
    except Exception as e:
        print(f"[tool] press kit: {type(e).__name__} {e}", flush=True)
    try:  # nothing official we may show: our own labelled illustrations of how it is used (studio/demo_cards.py)
        mp = os.path.join(d, "media", "media.json")
        official = [m for m in json.load(open(mp))["items"] if m.get("allowed") and m.get("kind") != "illustration"] \
            if os.path.exists(mp) else []
        if not official:
            from studio import demo_cards
            demo_cards.make(tool, slug)
    except Exception as e:
        print(f"[tool] illustrations: {type(e).__name__} {e}", flush=True)
    return out


def recipe_for(seed=None):
    """Rotate formats: never the same structure, hook, look or music as the last tool Short.
    Returns (short recipe, film recipe): the film recipe drives the look (palette, music) in the studio."""
    from studio import variety
    rng = random.Random(seed)
    shorts = [v for v in variety.load_ledger()["videos"] if v.get("short_kind") == "tool"]
    last = shorts[-1].get("recipe", {}) if shorts else {}
    # learn from results: Shorts that people watched further (average view %) count as wins for their formats
    scored = [v for v in shorts if v.get("results", {}).get("avg_view_pct") is not None]
    med = sorted(v["results"]["avg_view_pct"] for v in scored)[len(scored) // 2] if scored else None
    beta = {d: {o: [1.0, 1.0] for o in opts} for d, opts in FORMATS.items()}
    for v in scored:
        win = 1.0 if v["results"]["avg_view_pct"] >= med else 0.0
        for d, o in v.get("recipe", {}).items():
            if d in beta and o in beta[d]:
                beta[d][o][0] += win
                beta[d][o][1] += 1 - win
    short = {}
    for d, opts in FORMATS.items():
        pool = [o for o in opts if o != last.get(d)] or list(opts)
        short[d] = rng.choice(pool) if rng.random() < 0.3 else max(pool, key=lambda o: rng.betavariate(*beta[d][o]))
    fm = variety.FORMATS["dimensions"]
    film = {"structure": "chronological", "voice_of_story": "narrator", "companion": "solo",
            "chapter_style": "numbered_cards", "ending": "callback",
            "palette": rng.choice([o for o in fm["palette"] if o != last.get("palette")]),
            "music": rng.choice([o for o in fm["music"] if o != last.get("music")])}
    short.update(palette=film["palette"], music=film["music"])
    return short, film


def finish(sb, slug):
    """Fixed parts every tool Short has: host from char_bank, labels, and the vertical cut of every line."""
    host = json.load(open(os.path.join(ROOT, "char_bank", "hosts.json"), encoding="utf-8"))[HOST]
    sb["chars"] = {"narr": {"name": None, "color": [242, 232, 214], "voice": "narrator_young_male_energetic.wav"},
                   HOST: {**host, "fictional": True}}
    sb["slug"] = slug
    sb.setdefault("film", re.sub(r"[^a-z0-9]+", "_", slug))
    sb["label"] = "Mai is the channel's animated host  ·  facts from public sources  ·  not sponsored"
    sb["disclaimer"] = (f"Not sponsored. Mai is a fictional animated host. Facts are from the tool's public pages and "
                        f"reviews as of {datetime.date.today():%B %Y}; prices and features change.")
    sb["shorts"] = []  # it IS the Short: no extra cut-downs
    from studio.storyboard import FX
    for sh in sb.get("shots", {}).values():  # sound effects sometimes land in the picture effects: drop them
        sh["fx"] = [f for f in sh.get("fx", []) if f in FX]
    if not sb.get("recap"):
        sb["recap"] = [sb.get("title", slug)]  # only used by the 16:9 by-product, never by the Short
    talk = {l["id"]: l.get("talk") for l in sb.get("lines", [])}
    segs = []
    for b in sb.get("beats", []):
        for lid in b.get("lines", []):
            sid = talk.get(lid) if talk.get(lid) not in (None, "L", "R") else b["shots"][0]
            segs.append([[lid], "crop", 0.5, None])
    sb["trailer"] = {"hook": sb.get("hook", sb.get("title", "")), "end": "More honest AI tools on our channel",
                     "segments": segs}
    return sb


def write(slug, notes=""):
    from studio import storyboard as SB, writer
    d = os.path.join(ROOT, "episodes", slug)
    research = json.load(open(os.path.join(d, "research.json"), encoding="utf-8"))
    recipe, film_recipe = recipe_for()
    year = datetime.date.today().year

    def age(c):
        m = re.match(r"(\d{4})", str(c.get("date") or ""))
        return "RECENT" if m and int(m.group(1)) >= year - 1 else ("OLD" if m else "undated")
    claims = "\n".join(f"{c['id']} [{c.get('date') or ''} {age(c)}] {c['claim']} | quote: \"{c['quote']}\""
                       + (" (self-reported)" if c.get("self_reported") else "") for c in research["claims"])
    rules = RULES.replace("{month}", f"{datetime.date.today():%B %Y}")
    ex = json.loads(writer.example_storyboard())
    example = {k: ex[k] for k in ("shots", "lines", "beats")}
    mp = os.path.join(d, "media", "media.json")
    media = [m for m in json.load(open(mp))["items"] if m.get("allowed")] if os.path.exists(mp) else []
    media_txt = ("MEDIA you may show (official files the maker's press kit allows, or our own labelled "
                 "explainer cards of how the tool is used; show the cards in step order, and never call a card the app, its screen or its interface): " + "; ".join(
        f"media:{m['file']} = {m['kind']}: {m.get('what', '')}" for m in media) + ". Use 1 to 3 beats with shots "
        "[\"media:<file>\"] where seeing the real app helps (the host's voice continues over it; no \"talk\" "
        "on those lines). Logos only as a brief identifying shot.") if media else "No official media available."
    prompt = (f"Write a YouTube Short storyboard (JSON) for Money & Machines about the AI tool {research['subject']}."
              f"\nFORMAT: structure = {FORMATS['structure'][recipe['structure']]}; hook = "
              f"{FORMATS['hook'][recipe['hook']]}.\n{rules}\nHOST: \"{HOST}\" (Mai, the channel's host). Narrator: "
              f"\"narr\".\nOWNER NOTES: {notes or 'none'}\n{media_txt}\nCLAIMS (the only facts allowed):\n{claims}\n\n"
              f"JSON STRUCTURE EXAMPLE (from a film; copy the structure, not the content): {json.dumps(example)}\n"
              "Return ONLY JSON with keys: title (under 60 chars, true), hook (top text for the first seconds, max 8 "
              "words), seed (4000-9000), shots, lines, beats, sources (URLs used).")
    sb = ai.generate(prompt, want_json=True, max_tokens=12000)
    log = {"made": datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).isoformat(), "recipe": recipe, "rounds": []}
    edits = 0
    for rnd in range(7):
        sb = finish(sb, slug)
        sb["recipe"], sb["short_recipe"], sb["kind"] = film_recipe, recipe, "tool_short"
        problems = SB.check(sb, draft=True) + writer.fact_gate(sb, research)
        problems = [p for p in problems if "too close" not in p]  # the film variety gate is for long videos
        words = sum(len(l["text"].split()) for l in sb.get("lines", []))
        if not 100 <= words <= 160:
            problems.append(f"{words} spoken words; a Short needs 110-150")
        if not 9 <= len(sb.get("lines", [])) <= 15:
            problems.append(f"{len(sb.get('lines', []))} lines; a Short needs 9-14")
        if re.search(r"insane|game.?changer|crazy|make money|get rich|you should buy", json.dumps(sb["lines"]), re.I):
            problems.append("hype or advice words in the lines (rules forbid them)")
        if not problems and edits < 2:  # mechanically fine: an editor judges it as a Short people would watch
            edits += 1
            try:
                rev = ai.generate(EDITOR + json.dumps({"hook": sb.get("hook"), "lines": [
                    {"spk": l["spk"], "text": l.get("sub") or l["text"]} for l in sb["lines"]]}, ensure_ascii=False)
                    + "\nCLAIMS WITH DATES:\n" + claims[:8000], want_json=True, max_tokens=2000)
                log.setdefault("editor", []).append(rev)
                if rev.get("score", 10) < 8:
                    problems = [f"editor: {p}" for p in rev.get("problems", [])]
            except Exception as e:
                print(f"[tool] editor unavailable: {e}", flush=True)
        log["rounds"].append({"model": ai.last_model, "problems": problems})
        print(f"[tool] round {rnd + 1}: {len(problems)} problems ({ai.last_model})", flush=True)
        if not problems:
            break
        sb = ai.generate("Fix every problem below in this Short storyboard JSON; keep everything else. Return the "
                         "full JSON only.\nPROBLEMS:\n" + "\n".join(f"- {p}" for p in problems[:40]) +
                         f"\nRULES:\n{rules}\nCLAIMS:\n{claims}\nSTORYBOARD:\n{json.dumps(sb, ensure_ascii=False)}",
                         want_json=True, max_tokens=12000)
    json.dump(sb, open(os.path.join(d, "storyboard.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    json.dump(log, open(os.path.join(d, "writer_log.json"), "w"), indent=1)
    return sb, log["rounds"][-1]["problems"]


if __name__ == "__main__":
    a = sys.argv[1]
    if a == "topics":
        for t in topics():
            print(f"- {t.get('tool')}: {t.get('hook')}")
    elif a == "research":
        research(sys.argv[2], sys.argv[3])
    elif a == "write":
        sb, probs = write(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
        print("problems:", probs or "none")
