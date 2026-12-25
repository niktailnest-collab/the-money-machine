"""Real-world media with a paper trail: find it, prove we may use it, remember it, credit it.

Nothing enters a film without a ledger entry: source page, creator, licence, commercial use, credit duty, limits, expiry.
"Free to download" is never treated as "free to use": an unknown licence is a no.

  python -m studio.media find "person typing at night" [--photos]     what is usable, best first
"""
import datetime, html, json, os, re, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); LEDGER = os.path.join(ROOT, "data", "licences.json")
UA = {"User-Agent": "MoneyAndMachinesStudio/1.0 (documentary; github.com/niktailnest-collab/the-money-machine)"}
FIELDS = ("id", "kind", "source", "provider", "creator", "licence", "licence_url", "commercial", "attribution_required", "checked", "restrictions", "expires")
# licences we accept, in words a person can check. Share-alike, non-commercial and no-derivatives are refused:
# we edit everything and the channel earns money.
CC_OK = re.compile(r"^(cc0|public domain|pdm|no restrictions|cc[ -]by(?: [1-4]\.\d)?(?: [a-z]{2,3})?)\b", re.I); CC_NO = re.compile(r"\b(nc|nd|sa|gfdl|fair use|non-?commercial|no-?deriv)", re.I)
OWN = {"ai": "Generated for this film; no outside rights holder", "code": "Drawn by our own code"}


def today(): return datetime.date.today().isoformat()
def _get(u, tries=3):
    for i in range(tries):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40).read())
        except Exception as e:
            if getattr(e, "code", 0) in (400, 401, 403) or i == tries - 1: raise
            time.sleep(3 * (i + 1))


def cc_verdict(name):
    """(usable, needs credit) for a Creative Commons style licence name."""
    n = (name or "").strip().replace("-", " ", 1) if (name or "").lower().startswith("cc-") else (name or "").strip()
    if not n or CC_NO.search(n) or not CC_OK.match(n): return False, True
    return True, bool(re.match(r"cc[ -]by", n, re.I))


def pixabay(q, kind="video", key=None, get=_get):
    key = key or os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key: return []
    u = "https://pixabay.com/api/" + ("videos/" if kind == "video" else "") + "?" + urllib.parse.urlencode(dict(key=key, q=q[:100], per_page=30, safesearch="true", min_width=1920)); out = []
    for h in get(u).get("hits", []):
        if h.get("isAiGenerated") or re.search(r"\b(ai|a\.i\.|ai generated|midjourney|3d|render|animation|cgi)\b", h.get("tags", ""), re.I): continue  # we want real footage here; our own AI scenes are labelled as such
        if kind == "video": v = next((h["videos"][s] for s in ("large", "medium") if h["videos"].get(s, {}).get("url")), None); url, w = (v["url"], v["width"]) if v else (None, 0)
        else: url, w = h.get("largeImageURL"), h.get("imageWidth", 0)
        if url and w >= 1280: out.append(dict(id=f"pixabay-{h['id']}", kind=f"stock {kind}", url=url, source=h["pageURL"], provider="Pixabay", creator=h.get("user", ""), licence="Pixabay Content License", licence_url="https://pixabay.com/service/license-summary/", commercial=True, attribution_required=False, checked=today(), restrictions="not sold on its own; no misleading use; logos and recognisable people need care", expires=None, tags=h.get("tags", ""), seconds=h.get("duration"), width=w))
    return out


def commons(q, get=_get):
    u = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(dict(action="query", format="json", generator="search", gsrsearch=q, gsrnamespace=6, gsrlimit=20, prop="imageinfo", iiprop="url|size|extmetadata|mime")); out = []
    for p in ((get(u).get("query") or {}).get("pages") or {}).values():
        i = p["imageinfo"][0]; m = i.get("extmetadata", {}); g = lambda k: html.unescape(re.sub("<[^>]+>", "", (m.get(k) or {}).get("value", ""))).strip(); ok, credit = cc_verdict(g("LicenseShortName"))
        if not ok or not i["mime"].startswith(("image/jp", "image/png", "video/")) or i.get("width", 0) < 1280: continue
        out.append(dict(id="commons-" + str(p["pageid"]), kind="photo" if i["mime"].startswith("image") else "video", url=i["url"], source=i["descriptionurl"], provider="Wikimedia Commons", creator=g("Artist")[:120], licence=g("LicenseShortName"), licence_url=g("LicenseUrl"), commercial=True, attribution_required=credit, checked=today(), restrictions="credit the author and link the licence" if credit else "", expires=None, tags=p["title"][5:], width=i["width"]))
    return out


def find(q, kind="video"):
    """Usable media for one search, never raising: a silent source is a note, not a stopped film."""
    out = []
    for name, f in (("pixabay", lambda: pixabay(q, kind)), ("commons", lambda: commons(q))):
        try: out += f()
        except Exception as e: print(f"[media] {name} did not answer for {q!r}: {type(e).__name__}")
    want = set(re.findall(r"[a-z]{3,}", q.lower())); return sorted(out, key=lambda m: -len(want & set(re.findall(r"[a-z]{3,}", (m.get("tags") or "").lower()))))


def load(path=LEDGER): return json.load(open(path)) if os.path.exists(path) else {}
def record(entry, path=LEDGER):
    miss = [f for f in FIELDS if f not in entry]
    if miss: raise ValueError(f"{entry.get('id')}: licence record is missing {', '.join(miss)}")
    if not entry["commercial"]: raise ValueError(f"{entry['id']}: not cleared for commercial use")
    d = load(path); d[entry["id"]] = {k: entry[k] for k in FIELDS} | {k: entry[k] for k in ("used_in", "file") if k in entry}; json.dump(d, open(path, "w"), indent=1, ensure_ascii=False); return entry["id"]


def audit(assets, ledger=None, on=None):
    """Problems that must stop a film: [] means every asset is accounted for. assets = [{file, id | origin: ai/code}]"""
    ledger = load() if ledger is None else ledger; on = on or today(); bad = []
    for a in assets:
        if a.get("origin") in OWN: continue
        e = ledger.get(a.get("id"))
        if not e: bad.append(f"{a.get('file')}: no licence record")
        elif not e["commercial"]: bad.append(f"{a['file']}: licence does not allow commercial use")
        elif e.get("expires") and e["expires"] < on: bad.append(f"{a['file']}: licence ended {e['expires']}")
    return bad


def credits(assets, ledger=None):
    """The credit lines the description must carry (required ones first, the rest as thanks)."""
    ledger = load() if ledger is None else ledger; es = {a["id"]: ledger[a["id"]] for a in assets if a.get("id") in ledger}.values(); must = [e for e in es if e["attribution_required"]]; nice = sorted({e["provider"] for e in es if not e["attribution_required"]})
    return [f"{e['creator'] or 'Unknown author'}, {e['source']} ({e['licence']}{', ' + e['licence_url'] if e['licence_url'] else ''}), edited" for e in must] + ([f"Stock footage: {', '.join(nice)}"] if nice else [])


if __name__ == "__main__":
    for m in find(" ".join(a for a in sys.argv[2:] if a[0] != "-"), "photo" if "--photos" in sys.argv else "video")[:12]: print(m["id"], "|", m["licence"], "|", m["creator"], "|", (m["tags"] or "")[:70], "|", m["source"])
