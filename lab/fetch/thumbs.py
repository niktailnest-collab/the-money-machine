"""Preview pictures and the licence shown on each hand-picked Mixkit clip page. Slow on purpose: a handful of pages, one at a time."""
import json, os, re, time, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131 Safari/537.36"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40).read()
os.makedirs("out/t", exist_ok=True); R = []
for i, slug in json.load(open("lab/fetch/picks.json")).items():
    r = dict(id=i, page=f"https://mixkit.co/free-stock-video/{slug}-{i}/")
    try:
        h = get(r["page"]).decode("utf8", "ignore"); r["licence"] = sorted(set(re.findall(r"(?:Mixkit )?Stock Video (?:Free|Restricted) License", h)))[:3]
        r["title"] = (re.findall(r"<h1[^>]*>\s*([^<]+)", h) or [""])[0].strip(); r["dl"] = sorted(set(re.findall(r"assets\.mixkit\.co/[^\"'\s]+?\.mp4", h)))[:6]; r["ai"] = bool(re.search(r"AI[- ]generated", h))
    except Exception as e: r["err"] = str(e)[:60]
    for u in (f"https://assets.mixkit.co/videos/{i}/{i}-thumb-720-0.jpg", f"https://assets.mixkit.co/videos/{i}/{i}-thumb-360-0.jpg"):
        try: open(f"out/t/{i}.jpg", "wb").write(get(u)); break
        except Exception as e: r["terr"] = str(e)[:60]
    R.append(r); print(r, flush=True); time.sleep(2.5)
json.dump(R, open("out/picks.json", "w"), indent=1)
