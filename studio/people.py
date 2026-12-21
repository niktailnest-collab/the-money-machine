"""Who the channel has already told (or is telling, or gave up on): one registry, so no person or product is ever
picked twice by accident.

Why (20 Dec 2026): the story search only skipped people with a PUBLISHED film, by their exact lowercase name. A
person being made right now, or one stopped ("sources too weak"), or written differently ("Tony Dinh" vs "Tony Dinh
(TypingMind)", "Ben Cera / Polsia") could be picked again and again, and the same product told through another
founder.

data/people.json: {"people": [{"key", "name", "aliases", "products", "attempts": {slug: {status, reason, day,
urls}}, "never": reason?}]}. Status of a person, strongest first:
  never        - a real person asked to be removed (/takedown) or the owner said so: never again, not even by /make
  published    - a film about them is on YouTube (or made): never again
  in_progress  - a film is being made: never twice
  rejected     - the owner said No to their film: never picked automatically (the owner may still /make them)
  stopped      - the studio gave up (weak sources, a weak script, a technical failure): a cool-down, then it may be
                 tried again; earlier only with new evidence (sources the last try didn't have)
Matching is forgiving: names in brackets or after "/" are aliases, accents and punctuation don't matter, "Tony
Dinh" matches "Tony Dinh TypingMind", small typos match, and the same product matches whoever founded it.

Kept by the conductor every round (sync from data/state.json and data/videos.json), read by research.topics and
the conductor's story pick, and by /make.
"""
import datetime
import difflib
import json
import os
import re
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE = os.path.join(ROOT, "data", "people.json")

COOLDOWN_DAYS = {"technical": 14, "weak": 60, "other": 60}
LONG_COOLDOWN_DAYS = 180  # after 2 stops for the same reason class
NEW_EVIDENCE_MIN_DAYS = 14  # a stopped story may come back earlier than its cool-down only with new sources...
NEW_EVIDENCE_MIN_URLS = 2   # ...at least this many the last try didn't have
RANK = {"never": 5, "published": 4, "in_progress": 3, "rejected": 2, "stopped": 1}
GENERIC = {"ai", "app", "the", "inc", "labs", "lab", "hq", "io", "com", "co", "llc", "ltd", "studio", "agent",
           "agents", "tool", "tools", "startup", "saas", "platform", "bot", "gpt"}
TITLES = {"dr", "mr", "mrs", "ms", "sir", "prof"}


# ------------------------------------------------------------------ names
def _ascii(s):
    return unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()


def norm(name):
    """'Pieter  Levels!' -> 'pieter levels' (accents, punctuation and titles dropped)."""
    toks = [t for t in re.sub(r"[^a-z0-9]+", " ", _ascii(name)).split() if t not in TITLES]
    return " ".join(toks)


def split_names(name):
    """All the names a written name stands for: 'Ben Cera / Polsia' -> ['ben cera', 'polsia'];
    'Tony Dinh (TypingMind)' -> ['tony dinh', 'typingmind']."""
    s = str(name or "")
    inner = re.findall(r"\(([^)]*)\)", s)
    s = re.sub(r"\([^)]*\)", " ", s)
    parts = re.split(r"\s*(?:/|\||&|\+|,|;|\band\b|\bwith\b|\bof\b|\bfrom\b|\s[-–—]\s)\s*", s) + inner
    return [n for n in (norm(p) for p in parts) if n]


def pkey(product):
    """'Photo AI' -> 'photo'; 'TypingMind.com' -> 'typingmind'. '' for nothing or a generic word."""
    toks = [t for t in re.sub(r"[^a-z0-9]+", " ", _ascii(product)).split() if t not in GENERIC]
    k = "".join(toks)
    return k if len(k) >= 3 else ""


def product_keys(product):
    """'ICM Architect / Ace Surfaces' -> {'icmarchitect', 'acesurfaces', 'icmarchitectacesurfaces'}."""
    parts = re.split(r"\s*[/|,;&+]\s*", str(product or ""))
    return ({pkey(p) for p in parts} | {pkey(product)}) - {""}


def same_product(a, b):
    """'acesurfaces' / 'acesurfacesbrand': the same product (a short key must match whole)."""
    if a == b:
        return True
    short, long_ = sorted((a, b), key=len)
    return len(short) >= 6 and long_.startswith(short)


def same_name(a, b):
    """Two normalized names for the same person?"""
    if not a or not b:
        return False
    if a == b or a.replace(" ", "") == b.replace(" ", ""):
        return True
    ta, tb = a.split(), b.split()
    if len(ta) >= 2 and len(tb) >= 2:
        if set(ta) <= set(tb) or set(tb) <= set(ta):  # 'tony dinh' / 'tony dinh typingmind'
            return True
        if ta[-1] == tb[-1] and difflib.SequenceMatcher(None, a, b).ratio() >= 0.85:  # 'peter levels'
            return True
        if ta[0] == tb[0] and len(ta[-1]) == len(tb[-1]) >= 4 and sorted(ta[-1]) == sorted(tb[-1]):
            return True  # 'tony dihn': swapped letters in the surname
        return difflib.SequenceMatcher(None, a, b).ratio() >= 0.92
    return False


# ------------------------------------------------------------------ the file
def load(path=None):
    try:
        d = json.load(open(path or FILE, encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("people"), list):
            return d
    except (OSError, ValueError):
        pass
    return {"_about": "Everyone the channel told, is telling or gave up on (studio/people.py). Never edit by "
                      "hand: /takedown and the studio keep it.", "people": []}


def save(reg, path=None):
    p = path or FILE
    os.makedirs(os.path.dirname(p), exist_ok=True)
    text = json.dumps(reg, indent=1, ensure_ascii=False) + "\n"
    try:
        if open(p, encoding="utf-8").read() == text:
            return False  # unchanged: no pointless commit
    except OSError:
        pass
    open(p, "w", encoding="utf-8").write(text)
    return True


def _key(name, product):
    n = split_names(name)
    return re.sub(r"[^a-z0-9]+", "-", (n[0] if n else pkey(product) or "someone")).strip("-")


def find(reg, name, product=""):
    """The registry entries this name or product matches (a person and the product they built both count)."""
    names = split_names(name)
    pks = product_keys(product)
    for n in names:  # 'Ben Cera / Polsia', 'Ace Surfaces': a name given may really be the product
        k = pkey(n)
        if k:
            pks.add(k)
    out = []
    for e in reg["people"]:
        e_names = [e.get("name", "")] + list(e.get("aliases") or [])
        e_names = [n for x in e_names for n in split_names(x)]
        e_pks = {k for p in e.get("products") or [] for k in product_keys(p)}
        e_pks |= {pkey(n) for n in e_names if len(n.split()) == 1} - {""}  # (single-word aliases: products)
        if any(same_name(a, b) for a in names for b in e_names) or any(same_product(a, b) for a in pks for b in e_pks):
            out.append(e)
    return out


def status(e):
    if e.get("never"):
        return "never"
    att = list((e.get("attempts") or {}).values())
    return max((a.get("status", "stopped") for a in att), key=lambda s: RANK.get(s, 0), default="stopped")


def reason_class(reason):
    r = str(reason or "").lower()
    if re.search(r"owner|said no|your no|by you", r):
        return "owner"
    if re.search(r"fail|crash|restart|error|timeout|quota|stuck", r):
        return "technical"
    if re.search(r"document|source|fact|weak|thin|gap|quality|script|evidence", r):
        return "weak"
    return "other"


def check(name, product="", today=None, urls=(), path=None, reg=None, owner=False):
    """(ok, why): may a film about this person / product start now? owner=True: the owner asked by name (/make) -
    only 'never', 'published' and 'in_progress' block it."""
    reg = reg or load(path)
    today = today or datetime.date.today()
    for e in find(reg, name, product):
        s = status(e)
        who = e.get("name") or name
        if s == "never":
            return False, f"{who} must never be covered again ({e['never']})"
        if s == "published":
            return False, f"{who} already has a film on the channel"
        if s == "in_progress":
            return False, f"a film about {who} is being made right now"
        if owner:
            continue
        if s == "rejected":
            return False, f"you said no to {who}'s film before"
        stops = [a for a in (e.get("attempts") or {}).values() if a.get("status") == "stopped"]
        if not stops:
            continue
        last = max(stops, key=lambda a: a.get("day", ""))
        cls = reason_class(last.get("reason"))
        same = sum(1 for a in stops if reason_class(a.get("reason")) == cls)
        wait = LONG_COOLDOWN_DAYS if same >= 2 else COOLDOWN_DAYS.get(cls, COOLDOWN_DAYS["other"])
        try:
            age = (today - datetime.date.fromisoformat(last.get("day", "")[:10])).days
        except ValueError:
            age = 0
        if age >= wait:
            continue
        seen = {u for a in stops for u in a.get("urls") or []}
        new = [u for u in urls or () if u not in seen]
        if age >= NEW_EVIDENCE_MIN_DAYS and len(new) >= NEW_EVIDENCE_MIN_URLS and same < 2:
            continue  # new sources since the last try: worth another look
        return False, (f"{who}'s story was stopped {age} days ago ({last.get('reason') or 'no reason given'}); "
                       f"it may be tried again after {wait} days")
    return True, ""


def record(reg, name, product, slug, status_, reason="", day=None, urls=()):
    """Adds or updates one attempt (a film's slug) for a person. Returns True if anything changed."""
    day = (day or datetime.date.today().isoformat())[:10]
    hits = find(reg, name, product)
    e = hits[0] if hits else None
    if e is None:
        e = {"key": _key(name, product), "name": re.sub(r"\s*\([^)]*\)", "", str(name)).strip() or str(product),
             "aliases": [], "products": [], "attempts": {}}
        while any(x.get("key") == e["key"] for x in reg["people"]):
            e["key"] += "-x"
        reg["people"].append(e)
    before = json.dumps(e, sort_keys=True)
    if name and str(name) != e["name"] and str(name) not in e["aliases"]:
        e["aliases"].append(str(name))
    if product and pkey(product) and str(product) not in e["products"]:
        e["products"].append(str(product))
    a = e.setdefault("attempts", {}).setdefault(slug, {})
    if a.get("status") != status_ or (reason and a.get("reason") != reason):
        a.update(status=status_, day=day)
        if reason:
            a["reason"] = str(reason)[:200]
    if urls:
        a["urls"] = sorted(set(a.get("urls") or []) | set(urls))[:20]
    return json.dumps(e, sort_keys=True) != before


def mark_never(reg, name, reason, day=None):
    """A real person asked to be removed (or the owner said never): no film about them, ever."""
    hits = find(reg, name)
    if not hits:
        record(reg, name, "", "takedown", "stopped", reason, day)
        hits = find(reg, name)
    for e in hits:
        e["never"] = f"{str(reason)[:150]} ({(day or datetime.date.today().isoformat())[:10]})"
    return hits


def sync(st, ledger, path=None):
    """Brings the registry up to date with the studio's own records (idempotent). Returns True if it changed."""
    reg = load(path)
    before = json.dumps(reg, sort_keys=True)
    published = {v.get("slug") for v in ledger.get("videos", []) if v.get("youtube_id")}
    for slug, v in (st.get("videos") or {}).items():
        if v.get("kind", "long") != "long" or not v.get("name"):
            continue
        step = v.get("step")
        day = str(v.get("since") or "")[:10] or None
        if step == "done":
            s, why = "published", ("on YouTube" if slug in published else "made")
        elif step == "stopped":
            note = str(v.get("note") or "")
            s, why = ("rejected" if reason_class(note) == "owner" else "stopped"), (note or "stopped")
            if re.search(r"replaced|remake", note, re.I):
                s = "published"  # (an old cut replaced by a remake of the same story: that story is told)
        else:
            s, why = "in_progress", ""
        record(reg, v["name"], v.get("product", ""), slug, s, why, day, v.get("topic_urls") or ())
    for v in ledger.get("videos", []):
        if v.get("kind", "long") in ("long", "film") and v.get("youtube_id") and v.get("subject"):
            record(reg, v["subject"], "", v["slug"], "published", "on YouTube", v.get("published") or v.get("made"))
    if json.dumps(reg, sort_keys=True) == before:
        return False
    return save(reg, path)


def names_to_skip(path=None, today=None, reg=None):
    """Everyone the story search must not suggest now (for its prompt): published, in progress, never, rejected,
    and stopped ones still cooling down."""
    reg = reg or load(path)
    out = []
    for e in reg["people"]:
        ok, _ = check(e.get("name", ""), (e.get("products") or [""])[0], today=today, reg={"people": [e]})
        if not ok:
            out.append(e["name"] + (f" ({', '.join(e['products'][:2])})" if e.get("products") else ""))
    return sorted(set(out))
