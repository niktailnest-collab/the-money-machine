"""Keeping the strategist's playbook healthy over months (data/playbook.json, studio/strategist.py).

Why (20 Dec 2026): a few new trial rules a week means hundreds after a year. Without limits the writers get a
pile of rules, two rules can say opposite things, a rule kept in spring may no longer fit in autumn, a rule dropped
for not working can be proposed again word for word, and the file keeps every rule forever.

- `admit(pb, new, today)`: a proposed rule is refused if it repeats an active rule, says the opposite of one in the
  same area, or comes back (nearly) unchanged after it was dropped. Returns (ok, why).
- `cap(pb, today)`: at most MAX_ACTIVE_PER_AREA active rules per area: the oldest untried trials are shelved
  first, then the oldest kept ones (never a trial a film is already being judged on).
- `retest(pb, today)`: a kept rule older than RETEST_DAYS goes back on trial (trends change); it stays in use and
  is kept again only if the next films' results still support it.
- `compact(pb, today)`: dropped / shelved rules older than COMPACT_DAYS keep only what the duplicate check needs;
  at most MAX_RETIRED are kept; done build ideas beyond the newest 30 go.
Each function changes the playbook in place, adds a plain "note" to what it touched, and returns what it did.
"""
import datetime
import difflib
import re

MAX_ACTIVE_PER_AREA = 4
RETEST_DAYS = 120
COMPACT_DAYS = 180
MAX_RETIRED = 200
SAME = 0.72        # this similar (wording) = the same rule
RELATED = 0.30     # this much shared vocabulary + opposite words = a conflict
OPPOSITES = [("more", "fewer"), ("more", "less"), ("faster", "slower"), ("fast", "slow"), ("short", "long"),
             ("shorter", "longer"), ("start", "end"), ("open", "close"), ("before", "after"), ("loud", "quiet"),
             ("many", "few"), ("add", "remove"), ("always", "never"), ("increase", "decrease"), ("first", "last"),
             ("show", "hide"), ("with", "without"), ("include", "avoid"), ("use", "avoid"), ("big", "small"),
             ("bright", "dark"), ("high", "low"), ("music", "silence")]
STOP = {"the", "a", "an", "of", "to", "and", "in", "on", "for", "with", "that", "this", "it", "is", "be", "or",
        "each", "every", "our", "its", "their", "as", "at", "by", "from", "when", "than", "then"}
ACTIVE = ("trial", "kept")


def _words(t):
    return [w for w in re.findall(r"[a-z]+", str(t or "").lower())]


def _content(t):
    return {w for w in _words(t) if w not in STOP and len(w) > 2}


def similar(a, b):
    return difflib.SequenceMatcher(None, " ".join(_words(a)), " ".join(_words(b))).ratio()


def conflicts(a, b):
    """Do two rules (same area) pull in opposite directions?"""
    ca, cb = _content(a), _content(b)
    if not ca or not cb or len(ca & cb) / len(ca | cb) < RELATED:
        return False
    wa, wb = set(_words(a)), set(_words(b))
    for x, y in OPPOSITES:
        if (x in wa and y in wb and y not in wa) or (y in wa and x in wb and x not in wa):
            return True
    neg = lambda w: bool(w & {"no", "not", "never", "don", "avoid", "without"})  # noqa: E731
    return similar(a, b) >= 0.5 and neg(wa) != neg(wb)


def admit(pb, new, today=None):
    text, area = str(new.get("rule", "")), new.get("area")
    for r in pb.get("rules", []):
        if r.get("area") != area:
            continue
        if r.get("status") in ACTIVE and similar(text, r.get("rule")) >= SAME:
            return False, f"repeats {r['id']}"
        if r.get("status") in ACTIVE and conflicts(text, r.get("rule")):
            return False, f"contradicts {r['id']} ({r.get('status')})"
        if r.get("status") in ("dropped", "shelved") and similar(text, r.get("was") or r.get("rule")) >= SAME:
            return False, f"is {r['id']} again, which was dropped on {r.get('dropped', '?')}"
    return True, ""


def cap(pb, today=None):
    day = (today or datetime.date.today()).isoformat()
    shelved = []
    areas = {r.get("area") for r in pb.get("rules", [])}
    for area in areas:
        act = [r for r in pb["rules"] if r.get("area") == area and r.get("status") in ACTIVE]
        if len(act) <= MAX_ACTIVE_PER_AREA:
            continue
        # least worth keeping first: untried trials (oldest), then kept rules (oldest); trials a film used stay
        order = sorted([r for r in act if r.get("status") == "trial" and not r.get("tried_in")],
                       key=lambda r: r.get("added", "")) + \
            sorted([r for r in act if r.get("status") == "kept"], key=lambda r: r.get("kept_on") or r.get("added", ""))
        for r in order[:len(act) - MAX_ACTIVE_PER_AREA]:
            r.update(status="shelved", dropped=day,
                     note=f"shelved {day}: more than {MAX_ACTIVE_PER_AREA} active rules in '{area}'")
            shelved.append(r["id"])
    return shelved


def retest(pb, today=None):
    today = today or datetime.date.today()
    back = []
    for r in pb.get("rules", []):
        if r.get("status") != "kept":
            continue
        since = r.get("kept_on") or r.get("retested") or r.get("added") or ""
        try:
            age = (today - datetime.date.fromisoformat(since[:10])).days
        except ValueError:
            continue
        if age >= RETEST_DAYS:
            r["status"], r["retested"] = "trial", today.isoformat()
            r["kept_tried_in"] = (r.get("kept_tried_in") or []) + (r.get("tried_in") or [])
            r["tried_in"] = []  # judged again only by the films made from now on
            r["note"] = f"back on trial {today.isoformat()}: kept for {age} days, re-checked as trends change"
            back.append(r["id"])
    return back


def compact(pb, today=None):
    today = today or datetime.date.today()
    changed = False
    keep_keys = {"id", "area", "rule", "was", "status", "dropped", "added"}
    retired = [r for r in pb.get("rules", []) if r.get("status") in ("dropped", "shelved")]
    for r in retired:
        try:
            age = (today - datetime.date.fromisoformat(str(r.get("dropped", ""))[:10])).days
        except ValueError:
            continue
        if age >= COMPACT_DAYS and set(r) - keep_keys:
            for k in list(r):
                if k not in keep_keys:
                    r.pop(k)
            changed = True
    if len(retired) > MAX_RETIRED:
        gone = {r["id"] for r in sorted(retired, key=lambda r: str(r.get("dropped", "")))[:len(retired) - MAX_RETIRED]}
        pb["rules"] = [r for r in pb["rules"] if r.get("id") not in gone]
        changed = True
    nb = pb.get("needs_build")
    if isinstance(nb, list):
        done = [x for x in nb if isinstance(x, dict) and x.get("state") in ("built", "parked")]
        if len(done) > 30:
            drop = {id(x) for x in done[:-30]}
            pb["needs_build"] = [x for x in nb if id(x) not in drop]
            changed = True
    return changed
