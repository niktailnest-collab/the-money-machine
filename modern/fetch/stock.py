"""Chosen Mixkit clips. Each clip's own page showed the Mixkit Free License on 24 Dec 2026 (commercial use, no attribution)."""
import json, os, urllib.request
os.makedirs("out/stock", exist_ok=True); UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131 Safari/537.36"}; got = {}
for i in ("1781", "308", "914", "41183", "4547", "4916"):
    for q in ("2160", "1440", "1080", "720"):
        try: d = urllib.request.urlopen(urllib.request.Request(f"https://assets.mixkit.co/videos/{i}/{i}-{q}.mp4", headers=UA), timeout=120).read()
        except Exception as e: print(i, q, str(e)[:80], flush=True); continue
        open(f"out/stock/{i}.mp4", "wb").write(d); got[i] = q; print(i, q, len(d), flush=True); break
json.dump(got, open("out/stock/got.json", "w"))
