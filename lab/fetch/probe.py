"""Which Pixabay secret name works, and what footage exists. Prints names only, never a key."""
import json, os, re, time, urllib.parse, urllib.request
UA = {"User-Agent": "MoneyAndMachinesStudio/1.0 (documentary research; github.com/niktailnest-collab/the-money-machine)"}
def get(u, raw=False):
    d = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read(); return d if raw else json.loads(d)
key = ""; 
for n in sorted(k for k in os.environ if k.startswith("S_")):
    v = os.environ[n].strip()
    if v: print(n[2:], "is set")
    if v and "PEX" not in n and "COV" not in n and "UNS" not in n: key = key or v
os.makedirs("out/t", exist_ok=True); rows = []
Q = json.load(open("lab/fetch/queries.json"))
print("pixabay key found" if key else "no pixabay key under any tried name")
if key:
    for kind, qs in Q["pixabay"].items():
        for q in qs:
            url = "https://pixabay.com/api/" + ("videos/" if kind == "video" else "") + "?" + urllib.parse.urlencode(dict(key=key, q=q, per_page=12, safesearch="true", **({"min_width": 1920} if kind == "video" else {"image_type": "photo", "min_width": 2500})))
            try: r = get(url)
            except Exception as e: print("ERR", q, getattr(e, "code", type(e).__name__)); continue
            print(kind, q, r["total"], flush=True)
            for h in r["hits"]:
                h.pop("userImageURL", None); h.update(q=q, kind=kind); t = h["videos"]["medium"].get("thumbnail") if kind == "video" else h["webformatURL"]
                try: open(f"out/t/{kind[0]}{h['id']}.jpg", "wb").write(get(t, True))
                except Exception as e: print("thumb", h["id"], str(e)[:60])
                rows.append(h)
            time.sleep(.7)
json.dump(rows, open("out/pixabay.json", "w"))
C = []
for q in Q["commons"]:
    u = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(dict(action="query", format="json", generator="search", gsrsearch=q, gsrnamespace=6, gsrlimit=10, prop="imageinfo", iiprop="url|size|extmetadata|mime", iiurlwidth=640))
    try: r = get(u)
    except Exception as e: print("ERR commons", q, str(e)[:80]); continue
    for p in (r.get("query", {}).get("pages", {}) or {}).values():
        i = p["imageinfo"][0]; m = i["extmetadata"]; g = lambda k: re.sub("<[^>]+>", "", m.get(k, {}).get("value", ""))[:160]
        C.append(dict(q=q, title=p["title"], url=i["url"], page=i["descriptionurl"], w=i["width"], h=i["height"], mime=i["mime"], licence=g("LicenseShortName"), licence_url=g("LicenseUrl"), author=g("Artist"), date=g("DateTimeOriginal"), thumb=i.get("thumburl")))
    time.sleep(1)
json.dump(C, open("out/commons.json", "w"), indent=1)
for c in C: print(c["q"], "|", c["title"][:70], "|", c["licence"], "|", c["author"][:40], "|", c["date"][:20])
