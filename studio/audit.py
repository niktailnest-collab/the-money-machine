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


def evidence(line, fx):
    out = []
    for f in line.get("facts") or []:
        c = fx.get(f)
        if c:
            out.append(dict(id=f, date=c.get("date") or c.get("page_date") or "unknown", source=c.get("source"), says=c["claim"], exact_words=str(c.get("quote") or "")[:500]))
    return out


def ask(lines, fx, before=""):
    """One batch -> {line id: {"ok", "extra", "fix"}}. A line the AI forgot is missing from the answer."""
    items = [dict(id=x["id"], line=x["say"], sources=evidence(x, fx)) for x in lines]
    r = ai.generate(f"""{guide('SOURCE_CHECK')}

THE LINES JUST BEFORE (context only): {before or 'none'}

LINES TO CHECK, each with its sources:
{json.dumps(items, ensure_ascii=False, indent=0)}

For EVERY line, first list each separate thing it states (who, what, when, how often, how many, where, in which order, why), then look for each one in that line's sources.
Return JSON: {{"lines":[{{"id":"A01","states":["..."],"extra":["each stated thing that no source of this line says; empty if none"],"ok":true or false,"fix":"only if not ok: the line reworded so that it says only what the sources say, same length or shorter, same spoken tone"}}]}}""",
                    want_json=True, strong=True, max_tokens=3600, temperature=0, retries=3)
    out = {}
    for x in (r.get("lines") if isinstance(r, dict) else None) or []:
        if isinstance(x, dict) and x.get("id"):
            extra = [str(e)[:200] for e in x.get("extra") or [] if str(e).strip()]
            out[str(x["id"])] = dict(ok=bool(x.get("ok")) and not extra, extra=extra, fix=str(x.get("fix") or "").strip(), by=ai.last_model)
    return out


def check(lines, fx):
    """Every line's verdict. Raises when the AI leaves lines out twice: an unchecked line never counts as checked."""
    res = {}
    for i in range(0, len(lines), BATCH):
        b = lines[i:i + BATCH]
        before = " ".join(x["say"] for x in lines[max(0, i - 3):i])
        for _ in range(2):
            todo = [x for x in b if x["id"] not in res]
            if not todo:
                break
            res.update({k: v for k, v in ask(todo, fx, before).items() if k in {x["id"] for x in todo}})
        left = [x["id"] for x in b if x["id"] not in res]
        if left:
            raise RuntimeError(f"source check: no answer for {', '.join(left)}")
    return res


def usable(new, old, line, fx):
    """A proposed wording is only taken when it brings no new number and no worn-out phrase, and is still a line."""
    if not 2 <= len(new.split()) <= 34 or D.BANNED.search(new) or D.ADVICE.search(new):
        return False
    have = D.numbers(old)
    for f in line.get("facts") or []:
        c = fx.get(f) or {}
        have |= D.numbers(f"{c.get('claim', '')} {c.get('quote', '')} {c.get('date', '')}")
    return all(D._near(v, have) for v in D.numbers(new))


def clean(groups, fx, rounds=2, log=None):
    """groups: lists of lines (chapters, Short), changed in place. Returns what was changed or dropped, in plain words."""
    log = log if log is not None else []
    lines = [x for g in groups for x in g]
    todo = [x for x in lines if not x.get("checked") == D.key(x["say"])]
    for r in range(rounds + 1):
        if not todo:
            break
        v = check(todo, fx)
        again = []
        for x in todo:
            a = v[x["id"]]
            if a["ok"]:
                x["checked"] = D.key(x["say"])
                continue
            if r < rounds and usable(a["fix"], x["say"], x, fx) and a["fix"] != x["say"]:
                log.append(dict(id=x["id"], was=x["say"], now=a["fix"], why=a["extra"][:3]))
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
