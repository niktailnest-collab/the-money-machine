"""The director: reads a finished script and decides, scene by scene, how to show it.

No house template. Each beat gets the treatment that tells it best, then hard rules (code, not taste) check the plan:
evidence is never faked, money is dated, nothing repeats itself into a formula, and the free GPU can finish in time.
"""
import collections, json, os, re, sys

# what it is · when it wins · proof = may stand as evidence · gpu = Kaggle minutes per second of film (measured 24-25 Dec 2026)
LOOKS = {
 "screen":  dict(what="the real product or web page, captured, camera travelling through it", when="what the product is or does; the strongest opening", proof=True, gpu=0),
 "press":   dict(what="the real article or filing, marker landing on the spoken words", when="a claim someone could doubt: sale, funding, revenue", proof=True, gpu=0),
 "counted": dict(what="filmed-looking 3D where money is physically counted: one token = a fixed sum, exact number of tokens", when="any amount that matters, growth, profit, comparison of sums", proof=False, gpu=.9),
 "system":  dict(what="3D working model of the business: who pays whom, what the AI does", when="how the business or an agent workflow works", proof=False, gpu=.9),
 "inworld": dict(what="licensed real footage with the key words standing inside the place", when="everyday work, customers, cities, a plain idea that needs human warmth", proof=False, gpu=0),
 "collage": dict(what="paper cut-outs of people and objects on flat colour, stop-motion rhythm", when="lists, humour, fast turns, many kinds of people, things going wrong", proof=False, gpu=.3),
 "painted": dict(what="editorial illustration with a camera moving through its depth", when="a moment nobody filmed: doubt, night work, a decision", proof=False, gpu=.4),
 "life":    dict(what="photoreal AI scene of an unnamed person, labelled", when="a short human beat when no licensed clip fits", proof=False, gpu=3),
 "chart":   dict(what="clean animated chart from the facts", when="five or more numbers over time", proof=False, gpu=0),
 "quote":   dict(what="only the person's words, still", when="one line worth silence; once or twice a film", proof=False, gpu=0)}
AIMADE = ("life", "painted", "collage"); MAX_SHARE = .34; GPU_MIN = 420  # minutes a film may use, of about 1,800 a week
MONEY = re.compile(r"(?:\$|₹|€|£)\s?[\d.,]+|\b\d[\d.,]*\s*(?:million|billion|thousand|dollars|users|customers|employees|percent|%)", re.I)

PROMPT = """You direct a modern business documentary about how real people make money with AI. For every beat below choose ONE treatment.

TREATMENTS
{looks}

STORY FACTS (the only numbers and names you may use)
{facts}

RECENT FILMS opened with: {recent}. Do not open the same way and do not reuse their accent colour.

BEATS (id | seconds | narration)
{beats}

Think like a creative director: what would make this exact sentence land? Real things (screen, press) carry proof. Amounts are counted. Doubt and night work are painted. Lists and turns are collage. Contrast neighbours: calm after busy, close after wide, real after made.
Return JSON: {{"accent":"#hex taken from the story's own world","idea":"the one visual idea of this film, in a sentence","shots":[{{"beat":"id","look":"treatment","picture":"what we see, concretely, one sentence","motion":"what moves and what the camera does","words":"at most 5 words on screen, or empty","search":"3-5 word stock search if look is inworld, else empty","figure":"amount with its date if one is shown, else empty","why":"max 12 words"}}]}}"""


def beats(script):
    """script = [{id, text, seconds}] -> beats of 3 to 9 seconds, cut at sentence ends."""
    out = []
    for ln in script:
        ss = [s for s in re.split(r"(?<=[.?!])\s+", ln["text"].strip()) if s]; total = sum(len(s) for s in ss) or 1; cur, n = [], 0
        for s in ss:
            cur.append(s); sec = ln["seconds"] * len(" ".join(cur)) / total
            if sec >= 3.2 or s is ss[-1]: out.append(dict(id=f"{ln['id']}.{n}", text=" ".join(cur), seconds=round(sec, 1))); cur, n = [], n + 1
    merged = []
    for b in out:  # a crumb joins the beat before it in the same line
        if merged and b["seconds"] < 1.6 and merged[-1]["id"].split(".")[0] == b["id"].split(".")[0]: merged[-1]["text"] += " " + b["text"]; merged[-1]["seconds"] = round(merged[-1]["seconds"] + b["seconds"], 1)
        else: merged.append(b)
    return merged


def nums(s): return {re.sub(r"[^\d.]", "", x).strip(".") for x in re.findall(r"\d[\d,.]*", s or "")} - {""}


def check(plan, bs, facts="", names=(), recent=()):
    """Every broken rule, in words the writer model can act on. [] = the plan may be made."""
    bad = []; shots = plan.get("shots", []); by = {s.get("beat"): s for s in shots}; order = [by.get(b["id"]) for b in bs]
    miss = [b["id"] for b in bs if b["id"] not in by]
    if miss: return [f"no shot for beat {', '.join(miss)}"]
    bad += [f"{s['beat']}: unknown treatment {s.get('look')!r}" for s in order if s.get("look") not in LOOKS]
    if bad: return bad
    known = nums(facts) | {n for b in bs for n in nums(b["text"])}; total = sum(b["seconds"] for b in bs); use = collections.Counter()
    for b, s in zip(bs, order):
        use[s["look"]] += b["seconds"]; shown = f"{s.get('words', '')} {s.get('figure', '')}"
        if nums(shown) - known: bad.append(f"{b['id']}: shows {', '.join(sorted(nums(shown) - known))}, which is not in the facts")
        if s.get("figure") and MONEY.search(s["figure"]) and not re.search(r"20\d\d", s["figure"]): bad.append(f"{b['id']}: the figure {s['figure']!r} needs its date")
        if s["look"] in AIMADE + ("inworld",) and any(n.lower() in f"{s.get('picture', '')} {s.get('search', '')}".lower() for n in names): bad.append(f"{b['id']}: a real name in a made-up or stock picture; show an unnamed person or use a real page")
        if s["look"] == "inworld" and not s.get("search"): bad.append(f"{b['id']}: footage needs a search phrase")
        if len((s.get("words") or "").split()) > 5: bad.append(f"{b['id']}: more than 5 words on screen")
    for a, b, c in zip(order, order[1:], order[2:]):
        if a["look"] == b["look"] == c["look"]: bad.append(f"{c['beat']}: third {c['look']} in a row")
    if total >= 45:
        for k, v in use.items():
            if v / total > MAX_SHARE: bad.append(f"{k} fills {v / total:.0%} of the film; at most {MAX_SHARE:.0%}")
        if len(use) < 5: bad.append(f"only {len(use)} kinds of treatment; use at least 5")
        if not any(LOOKS[s["look"]]["proof"] for s in order): bad.append("nothing on screen is real evidence; use screen or press at least once")
    if order[0]["look"] in [r.get("open") for r in recent][-2:]: bad.append(f"the last films also opened with {order[0]['look']}")
    if plan.get("accent", "").lower() in [r.get("accent", "").lower() for r in recent][-4:]: bad.append(f"accent {plan['accent']} was used recently")
    g = sum(LOOKS[s["look"]]["gpu"] * b["seconds"] for b, s in zip(bs, order))
    if g > GPU_MIN: bad.append(f"needs {g:.0f} GPU minutes; at most {GPU_MIN}")
    return bad


def fallback(bs):
    """No AI available: a sound plan from plain rules, so a film is never stuck."""
    shots = []; cycle = ["inworld", "painted", "collage"]; k = 0
    for i, b in enumerate(bs):
        t = b["text"].lower(); amount = MONEY.search(b["text"])
        if i == 0: look = "screen"
        elif re.search(r"\b(bought|sold|acquired|raised|filing|announced|reported)\b", t): look = "press"
        elif amount: look = "counted"
        elif re.search(r"\b(how|works|pays?|every time|model|agent)\b", t): look = "system"
        else: look = cycle[k % 3]; k += 1
        if len(shots) > 1 and shots[-1]["look"] == shots[-2]["look"] == look: look = cycle[k % 3]; k += 1
        shots.append(dict(beat=b["id"], look=look, picture=b["text"], motion="slow push", words="", search="person working laptop" if look == "inworld" else "", figure="", why="rule"))
    return dict(accent="#ff6a13", idea="", shots=shots, by="rules")


def plan(script, facts="", names=(), recent=(), ask=None, rounds=3):
    bs = beats(script); looks = "\n".join(f"- {k}: {v['what']}. Best for {v['when']}." for k, v in LOOKS.items())
    base = PROMPT.format(looks=looks, facts=facts, recent=json.dumps(list(recent)[-3:]) if recent else "none yet", beats="\n".join(f"{b['id']} | {b['seconds']} | {b['text']}" for b in bs)); extra = ""; best = None
    if ask is None:
        from studio import ai; ask = lambda p: ai.generate(p, want_json=True, strong=True)
    for r in range(rounds):
        try: p = ask(base + extra)
        except Exception as e: print("[director] no AI answer:", type(e).__name__, str(e)[:120]); break
        if not isinstance(p, dict): continue
        bad = check(p, bs, facts, names, recent); print(f"[director] round {r + 1}: {len(bad)} problem(s)", bad[:6])
        if not bad: return p | dict(beats=bs, by="ai", rounds=r + 1)
        if best is None or len(bad) < best[0]: best = (len(bad), p, bad)
        extra = "\n\nYour last plan:\n" + json.dumps(p)[:6000] + "\nFix exactly these problems and return the whole plan again:\n- " + "\n- ".join(bad)
    return fallback(bs) | dict(beats=bs, ai_problems=best[2] if best else ["no AI answer"])


if __name__ == "__main__":
    j = json.load(open(sys.argv[1])); r = plan(j["script"], j.get("facts", ""), j.get("names", ()), j.get("recent", ())); json.dump(r, open(sys.argv[2], "w"), indent=1); print(r["by"], r.get("idea")); [print(s["beat"], s["look"], "|", s["picture"], "|", s["words"], "|", s["why"]) for s in r["shots"]]
