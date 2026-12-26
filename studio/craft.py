"""The studio's writing gets better from its own work, without waiting for views and without anybody's help.

After every script (studio/doc_write.py) it notes the marks of the FIRST version, what the judge, the newcomer, the source check and the owner
objected to, and what helped. From that the AI proposes at most two lessons, each aimed at one mark. The next writers get them. After three
more scripts code decides, not an AI: did first versions get better at exactly that? Then the lesson stays; if not, it goes and is never
proposed again. Nothing here is a fixed template: guides, lessons and examples all move on with the work.
data/craft.json: {"scripts": [...], "lessons": [...]}
"""
import datetime
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE = os.path.join(ROOT, "data", "craft.json")
AIMS = ("hook", "story", "clarity", "how", "business", "honesty", "voice", "own", "beginner")
TRIAL, MOST, BETTER = 3, 7, .3  # scripts a lesson is tried on; lessons given at once; how much a mark has to rise


def load():
    try:
        d = json.load(open(FILE, encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    return dict(d, scripts=d.get("scripts") or [], lessons=d.get("lessons") or [])


def save(d):
    d["scripts"] = d["scripts"][-40:]
    gone = [x for x in d["lessons"] if x["status"] == "dropped"][-40:]
    d["lessons"] = [x for x in d["lessons"] if x["status"] != "dropped"] + gone
    json.dump(d, open(FILE, "w", encoding="utf-8"), indent=1, ensure_ascii=False)


def active(d=None):
    ls = [x for x in (d or load())["lessons"] if x["status"] in ("trial", "kept")]
    return sorted(ls, key=lambda x: (x["status"] != "kept", x["since"]))[:MOST]


def notes():
    """For the writer: what our own scripts taught us."""
    ls = active()
    return "LESSONS FROM OUR OWN LAST SCRIPTS (they were marked down for these; do better): " + " ".join(f"({i}) {x['lesson']}" for i, x in enumerate(ls, 1)) if ls else ""


def family(by):
    """Marks are only compared when the same kind of judge gave them."""
    m = re.search(r"gemini|gemma|qwen|glm|kimi|deepseek", str(by).lower())
    return m.group(0) if m else str(by or "?")


def decide(d):
    """Lessons that were tried often enough are kept or dropped by the marks of first versions, before against after."""
    for x in d["lessons"]:
        if x["status"] != "trial":
            continue
        used = [s for s in d["scripts"] if x["id"] in s.get("lessons", [])]
        if len(used) < TRIAL:
            continue
        kinds = {family(s["by"]) for s in used}
        mark = lambda ss: [s["first"][x["aim"]] for s in ss if s.get("first", {}).get(x["aim"]) is not None and family(s["by"]) in kinds]  # noqa: E731
        after, before = mark(used), mark([s for s in d["scripts"] if x["id"] not in s.get("lessons", []) and s["on"] <= x["since"]])
        if not before or not after:
            continue  # (nothing to compare with yet)
        rise = sum(after) / len(after) - sum(before) / len(before)
        x.update(rise=round(rise, 1), status="kept" if rise >= BETTER or sum(after) / len(after) >= 8.5 else "dropped", decided=str(datetime.date.today()))
        print(f"[craft] \"{x['lesson'][:80]}\": {x['aim']} {rise:+.1f} -> {x['status']}", flush=True)


def record(slug, first, last, objections, owner="", approach=""):
    """One finished script. first / last: the judge's results of the first and the final version."""
    d = load()
    d["scripts"] = [s for s in d["scripts"] if not (s["slug"] == slug and s["on"] == str(datetime.date.today()))]
    d["scripts"].append(dict(slug=slug, on=str(datetime.date.today()), by=first.get("by") or "", first=first.get("scores") or {}, last=last.get("scores") or {}, passed=bool(last.get("ok")),
                             approach=approach[:120], objections=[str(o)[:300] for o in objections][:14], owner=owner[:400], lessons=[x["id"] for x in active(d)]))
    decide(d)
    save(d)
    return d


def learn(ask):
    """At most two new lessons from the last scripts. ask(prompt) -> JSON. Code checks them: general, aimed at a weak mark, not said before."""
    d = load()
    ls = active(d)
    room = min(2, MOST - len(ls))
    if room < 1 or not d["scripts"]:
        return []
    old = [dict(lesson=x["lesson"], status=x["status"]) for x in d["lessons"]]
    r = ask(f"""You train the writers of a documentary studio. These are its last scripts: the marks of the FIRST version (0 to 10), the final version, and what the judge, a viewer without
previous knowledge, the fact checker and the owner objected to. The owner's words count most.
{json.dumps(d['scripts'][-6:], ensure_ascii=False)}

LESSONS THERE WERE ALREADY (never repeat one, nor a dropped one in other words): {json.dumps(old, ensure_ascii=False)}

What does the writer do wrong again and again, or once so badly that it must not happen again? Propose at most {room} new lessons: a concrete thing to do while writing ANY story, one or two
sentences, with no name, product or figure from these scripts. A craft instruction, not a wish ("be engaging" is worthless), no fixed structure, formula or number of parts: every film is told differently.
No lesson is better than an empty one.
Return JSON: {{"lessons":[{{"lesson":"...","aim":"the one mark it should raise: {' | '.join(AIMS)}","because":"which objections show it, max 20 words"}}]}}""")
    names = {w.lower() for s in d["scripts"] for w in re.findall(r"[a-z]{4,}", s["slug"])} - {"how", "short", "exam", "powered", "apps", "micro", "agent", "brand", "workforce", "driven", "business", "exit"}
    stems = lambda t: {w[:6] for w in re.findall(r"[a-z]{4,}", t.lower())}  # noqa: E731
    new = []
    for x in (r.get("lessons") if isinstance(r, dict) else None) or []:
        t = re.sub(r"\s+", " ", str(x.get("lesson") or "")).strip() if isinstance(x, dict) else ""
        if len(new) >= room or not 30 <= len(t) <= 330 or x.get("aim") not in AIMS or re.search(r"\$\d|\d{3}", t) or names & set(re.findall(r"[a-z]{4,}", t.lower())):
            continue
        if any(len(stems(t) & stems(o["lesson"])) >= .6 * min(len(stems(t)), len(stems(o["lesson"]))) for o in d["lessons"] + new):
            continue
        n = 1 + max([int(o["id"][1:]) for o in d["lessons"] + new] or [0])
        new.append(dict(id=f"L{n:03d}", lesson=t, aim=x["aim"], because=str(x.get("because") or "")[:200], status="trial", since=str(datetime.date.today())))
    d["lessons"] += new
    save(d)
    for x in new:
        print(f"[craft] new lesson {x['id']} ({x['aim']}): {x['lesson']}", flush=True)
    return new
