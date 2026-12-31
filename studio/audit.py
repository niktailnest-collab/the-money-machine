"""The source check: every spoken line of a script against the exact words it is based on.

python studio/audit.py <slug>          reports only
Used by studio/doc_write.py before a script is accepted. The rule book is docs/skills/SOURCE_CHECK.md (given to the AI word for word).
A line that says more than its sources is reworded with the checker's own proposal, checked again, and dropped if it still fails.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai  # noqa: E402
from studio import doc as D  # noqa: E402

GUIDE = os.path.join(ROOT, "docs", "skills", "SOURCE_CHECK.md")
BATCH = 6  # (small enough for Groq's free 8,000 tokens a minute, so there is a second checker when Google's allowance is used up)


def guide(name):
    p = os.path.join(ROOT, "docs", "skills", name + ".md")
    return open(p, encoding="utf-8").read() if os.path.exists(p) else ""


DECIDE = 14  # marks decided at once: a whole film takes about four questions to the scarce strong model
HARD = ("place", "time", "often", "feeling", "quote", "figure", "name", "event", "cause")  # statements about the real world that need a source
SOFT = ("question", "comment", "explanation", "link", "said_before")                       # a storyteller's own words


def day(c):
    """When it happened; a report's own date is not the event's (31 Dec 2026: two remarks months apart became "the very same day", because both facts only carried the date
    of the one article that told them)."""
    return c.get("date") or (f"day not known, told in a report of {c['page_date']}" if c.get("page_date") else "undated")


def house(c):
    """The outlet a fact comes from: "CNBC reported" is no invention when the page is CNBC's."""
    return re.sub(r"^https?://(?:[^/@]*@)?(?:www\.)?([^/]+).*", r"\1", str(c.get("url") or ""))


def pool(lines, fx):
    """Everything the lines around may be based on: a line often tells what the line before it already named the source for."""
    out, seen = [], set()
    for x in lines:
        for f in x.get("facts") or []:
            c = fx.get(f)
            if c and f not in seen:
                seen.add(f)
                out.append(dict(id=f, date=day(c), source=c.get("source"), published_by=house(c), says=c["claim"], exact_words=str(c.get("quote") or "")[:450]))
    return out


def ask(lines, facts, before=""):
    """The first look. {line id: [{"words", "kind", "why"}]}; a line the AI forgot is missing from the answer."""
    items = [dict(id=x["id"], line=x["say"], names=x.get("facts") or []) for x in lines]
    r = ai.generate(f"""{guide('SOURCE_CHECK')}

THE SOURCES (all that is known):
{json.dumps(facts, ensure_ascii=False)}

THE LINES JUST BEFORE (already checked): {before or 'none'}

LINES TO CHECK ("names" = the sources the writer says it is from; any other source above counts as well):
{json.dumps(items, ensure_ascii=False)}

For every line, list each thing it says that is in NO source above, with its kind. Copy the exact words from the line.
Return JSON: {{"lines":[{{"id":"A01","extra":[{{"words":"exact words from the line","kind":"one of: {', '.join(HARD + SOFT)}","why":"max 12 words"}}]}}]}} - one entry for every line, "extra" empty when nothing is added.""",
                    want_json=True, strong=True, max_tokens=2600, temperature=0, retries=3, job="check")
    out = {}
    for x in (r.get("lines") if isinstance(r, dict) else None) or []:
        if isinstance(x, dict) and x.get("id"):
            out[str(x["id"])] = [dict(words=str(e.get("words") or "")[:160], kind=str(e.get("kind") or "").strip().lower(), why=str(e.get("why") or "")[:120]) for e in x.get("extra") or [] if isinstance(e, dict)]
    return out


def confirm(items, facts):
    """The second look at what was reported, told that the first reader is overcautious. {(id, n): {"false", "fix"}}"""
    r = ai.generate(f"""You are the senior fact checker of a documentary studio. A junior checker, who is far too literal, marked words in a finished script. Decide about each mark.

THE SOURCES (all that is known):
{json.dumps(facts, ensure_ascii=False)}

THE MARKED LINES:
{json.dumps(items, ensure_ascii=False)}

A mark is RIGHT only if the words state something specific about the real person, company or event (a place, an object, a habit, how often, when exactly, an order of events, a feeling or thought, somebody's words, a figure) AND no source says it, in any wording, AND it doesn't simply follow from the sources (dates may be subtracted: started in January, sold in June = about six months).
A mark is WRONG when: a source says the same in other words; it follows from the sources; it is the narrator's question, joke, comment or opinion; it explains how something works in general; it only leads over to the next line; it describes possibilities ("maybe", "he could").
Return JSON: {{"marks":[{{"id":"A01","n":0,"nearest_source":"id and its words, or none","right":true or false,"fix":"only if right: the WHOLE line again, only these words made true or left out, as a natural spoken sentence with nothing broken"}}]}}""",
                    want_json=True, strong="best", job="facts", max_tokens=20000, temperature=0, retries=3)
    out = {}
    for x in (r.get("marks") if isinstance(r, dict) else None) or []:
        if isinstance(x, dict) and x.get("id") is not None:
            try:
                out[(str(x["id"]), int(x.get("n") or 0))] = dict(right=bool(x.get("right")), fix=str(x.get("fix") or "").strip())
            except (TypeError, ValueError):
                continue
    return out


def check(lines, fx, around=None, film="", keep=None):
    """Every line's verdict {id: {"ok", "extra", "fix", "by"}}. Raises when the AI leaves lines out twice: an unchecked line never
    counts as checked. around: the whole script, for the sources named nearby. keep: saves the work after every question: what an AI said is
    noted on its line ("look"), so a check that stops when the free questions run out goes on where it was (until 27 Dec 2026 it began anew)."""
    keep = keep or (lambda: None)
    around = around or lines
    where = {x["id"]: i for i, x in enumerate(around)}
    res, marks = {}, []
    for i in range(0, len(lines), BATCH):  # first look: any good free AI; it notices nearly everything, and far too much
        b = lines[i:i + BATCH]
        at = [where.get(x["id"], 0) for x in b]
        near = around[max(0, min(at) - 7):max(at) + 5]
        facts = ([dict(id="FILM", says=film)] if film else []) + pool(b + near, fx)[:16]
        before = " ".join(x["say"] for x in around[max(0, min(at) - 3):min(at)])
        got = {x["id"]: x["look"]["extra"] for x in b if (x.get("look") or {}).get("key") == D.key(x["say"])}
        for size in (BATCH, 2, 1):  # (lines an AI forgot are asked for again in smaller portions)
            todo = [x for x in b if x["id"] not in got]
            for j in range(0, len(todo), size):
                part = todo[j:j + size]
                new = {k: v for k, v in ask(part, facts, before).items() if k in {x["id"] for x in part}}
                if size == 1 and not new:  # the first reader has nothing to say about it even alone: the senior checker decides about the whole line
                    new = {part[0]["id"]: [dict(words=part[0]["say"], kind="not looked at", why="no answer from the first reader")]}
                got.update(new)
                for x in part:
                    if x["id"] in new:
                        x["look"] = dict(key=D.key(x["say"]), extra=new[x["id"]])
                keep()
        for x in b:
            res[x["id"]] = dict(ok=True, extra=[], fix="", by=ai.last_model, first=[e["words"] for e in got[x["id"]]])
            marks += [(dict(id=x["id"], n=n, line=x["say"], marked=e["words"], said_to_be=e["kind"]), facts, e) for n, e in enumerate(got[x["id"]]) if e["kind"] not in SOFT]

    def verdict(m, v):
        if v["right"]:
            r = res[m["id"]]
            r["ok"] = False
            r["extra"].append(m["marked"])
            if v["fix"] and (not r["fix"] or len(v["fix"].split()) < len(r["fix"].split())):
                r["fix"] = v["fix"]
            r["by"] = f"{str(r['by'] or '').split('+')[0]}+{ai.last_model}"
    for m, _, e in marks:  # (decided before the last stop)
        if e.get("verdict"):
            verdict(m, e["verdict"])
    marks = [x for x in marks if not x[2].get("verdict")]
    for i in range(0, len(marks), DECIDE):  # second look: the strongest model only. In the exam of 26 Dec 2026 a weaker one let half the
        part = marks[i:i + DECIDE]          # mistakes through again; better to wait for tomorrow's allowance than to decide badly
        facts = list({f["id"]: f for _, fs, _ in part for f in fs}.values())
        sure = confirm([m for m, _, _ in part], facts)
        for m, _, e in part:
            v = sure.get((m["id"], m["n"]))
            if v is None:
                raise RuntimeError(f"source check: no decision about {m['id']}")
            e["verdict"] = v
            verdict(m, v)
        keep()
    return res


BROKEN = re.compile(r"\s[.,!?]|[.,!?]\s*[.,!?](?!\.)|\b(and|or|the|a|an|to|of|on|in|with|his|her|then|suddenly)\s*[.!?]?$", re.I)


def reword(items, facts, film=""):
    """New wordings for lines whose quick fix was clumsy: {id: line}. (Taking words out of a sentence is not the same as writing one.)"""
    r = ai.generate(f"""{film}
You write the narration of a documentary: one narrator telling a friend a true story, short spoken sentences, plain words, contractions.
These lines say more than the sources do. Write each one again so that it is true, sounds just as good, keeps its job in the story and flows
from the line before to the line after. About the same length. No new facts, numbers or names. Not a summary: a spoken line.

THE SOURCES: {json.dumps(facts, ensure_ascii=False)}
THE LINES ("not_supported" = what has to go): {json.dumps(items, ensure_ascii=False)}
Return JSON: {{"lines":[{{"id":"A01","line":"..."}}]}}""", want_json=True, strong="best", job="facts", max_tokens=4000, temperature=.5, retries=3)
    return {str(x["id"]): str(x.get("line") or "").strip() for x in (r.get("lines") if isinstance(r, dict) else None) or [] if isinstance(x, dict) and x.get("id")}


def usable(new, old, line, fx):
    """A proposed wording is only taken when it brings no new number and no worn-out phrase, and is still a line."""
    if not 2 <= len(new.split()) <= 34 or BROKEN.search(new) or len(new.split()) < .5 * len(old.split()) or D.BANNED.search(new) or D.ADVICE.search(new):
        return False
    have = D.numbers(old)
    for f in line.get("facts") or []:
        c = fx.get(f) or {}
        have |= D.numbers(f"{c.get('claim', '')} {c.get('quote', '')} {c.get('date', '')}")
    return all(D._near(v, have) for v in D.numbers(new))


def clean(groups, fx, rounds=2, log=None, film="", keep=None):
    """groups: lists of lines (chapters, Short), changed in place. Returns what was changed or dropped, in plain words."""
    log = log if log is not None else []
    lines = [x for g in groups for x in g]
    todo = [x for x in lines if not x.get("checked") == D.key(x["say"])]
    for r in range(rounds + 1):
        if not todo:
            break
        v = check(todo, fx, around=lines, film=film, keep=keep)
        for x in todo:
            if v[x["id"]]["ok"]:
                x["checked"] = D.key(x["say"])
                x.pop("look", None)
        if keep:
            keep()
        again = []
        clumsy = [x for x in todo if not v[x["id"]]["ok"] and r < rounds]  # (every changed line is written, not patched)
        for i in range(0, len(clumsy), BATCH):
            b, at = clumsy[i:i + BATCH], {id(x): n for n, x in enumerate(lines)}
            say = lambda n: lines[n]["say"] if 0 <= n < len(lines) else ""  # noqa: E731
            facts = pool([y for x in b for y in lines[max(0, at[id(x)] - 4):at[id(x)] + 4]], fx)[:16]
            got = reword([dict(id=x["id"], line=x["say"], not_supported=v[x["id"]]["extra"], before=say(at[id(x)] - 1), after=say(at[id(x)] + 1)) for x in b], facts, film)
            for x in b:
                if usable(got.get(x["id"], ""), x["say"], x, fx):
                    v[x["id"]]["fix"] = got[x["id"]]
        for x in todo:
            a = v[x["id"]]
            if a["ok"]:
                x["checked"] = D.key(x["say"])
                continue
            if r < rounds and usable(a["fix"], x["say"], x, fx) and a["fix"] != x["say"]:
                log.append(dict(id=x["id"], was=x["say"], now=a["fix"], why=a["extra"][:3]))
                x.pop("look", None)
                x["say"] = a["fix"]
                x.pop("words", None) if x.get("words") and not all(w in a["fix"].lower() for w in re.findall(r"[a-z]+", str(x["words"]).lower())) else None
                again.append(x)
            else:
                log.append(dict(id=x["id"], was=x["say"], now="", why=a["extra"][:3] or ["not supported"]))
                x["_drop"] = True
        todo = again
    for g in groups:
        g[:] = [x for x in g if not x.get("_drop")]
    return log


if __name__ == "__main__":
    s = sys.argv[1]
    d = D.load(s)
    rs = json.load(open(os.path.join(ROOT, "episodes", s, "research.json"), encoding="utf-8"))
    al = D.lines(d) + ((d.get("short") or {}).get("lines") or [])
    for k, a in check(al, D.facts_of(rs)).items():
        if not a["ok"]:
            print(k, "|", next(x["say"] for x in al if x["id"] == k), "|", a["extra"], "|", a["fix"])
