"""Full-size copies of the chosen clips. Refuses any clip whose own page does not show the free licence, and writes the licence record beside it."""
import json, os, re, time, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131 Safari/537.36"}; P = json.load(open("lab/fetch/picks.json")); L = []; os.makedirs("out/v", exist_ok=True)
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
for i in open("lab/fetch/want").read().split():
    page = f"https://mixkit.co/free-stock-video/{P[i]}-{i}/"; h = get(page).decode("utf8", "ignore")
    if "Mixkit Stock Video Free License" not in h: print(i, "no free licence shown: skipped"); continue
    for q in ("1080", "1440", "2160", "720"):
        try: d = get(f"https://assets.mixkit.co/videos/{i}/{i}-{q}.mp4")
        except Exception as e: print(i, q, str(e)[:50]); continue
        open(f"out/v/{i}.mp4", "wb").write(d); print(i, q, len(d), flush=True)
        L.append(dict(id=f"mixkit-{i}", kind="stock video", source=page, provider="Mixkit (Envato)", creator="not shown on the page", licence="Mixkit Stock Video Free License", licence_url="https://mixkit.co/license/#videoFree", commercial=True, attribution_required=False, checked=time.strftime("%Y-%m-%d"), restrictions="not resold or shared as a stand-alone file", expires=None)); break
    time.sleep(4)
json.dump(L, open("out/licences.json", "w"), indent=1)
