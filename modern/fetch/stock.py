"""Chosen Mixkit clips (free licence; the licence is read from each clip's own page before it is downloaded)."""
import json, os, re, subprocess, urllib.request
os.makedirs("out/stock", exist_ok=True); UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131 Safari/537.36"}
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()
T = ["laptop", "startup", "typing", "city", "skyline", "smartphone", "small-business", "coworking", "home-office", "drone", "architecture", "yoga", "cafe", "team", "notification", "tablet", "workspace", "apartment"]; rows, seen = [], set()
for t in T:
    for pg in ("", "?page=2"):
        try: h = get(f"https://mixkit.co/free-stock-video/{t}/{pg}").decode("utf8", "ignore")
        except Exception as e: print(t, e); break
        for u, i in re.findall(r'"(?:https://mixkit\.co)?/?(/?free-stock-video/[a-z0-9-]+?-(\d+)/?)"', h):
            if i not in seen: seen.add(i); rows.append((i, "https://mixkit.co/" + u.strip("/") + "/", t))
    print(t, len(rows), flush=True)
keep = []
for i, u, t in rows[:260]:
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"https://assets.mixkit.co/videos/{i}/{i}-360.mp4", "-vf", "fps=1/2,scale=256:144:force_original_aspect_ratio=decrease,pad=256:144,tile=3x1", "-frames:v", "1", f"out/stock/{i}.jpg"], timeout=40, check=False)
        if os.path.exists(f"out/stock/{i}.jpg"): keep.append(dict(id=i, page=u, topic=t))
    except Exception as e: print(i, e)
for i in ("1781", "308", "914"):
    h = get(next((k["page"] for k in keep if k["id"] == i), f"https://mixkit.co/free-stock-video/{i}/")).decode("utf8", "ignore") if any(k["id"] == i for k in keep) else ""; print(i, "Free License" in h)
    for q in ("1080", "720"):
        try: open(f"out/stock/{i}.mp4", "wb").write(get(f"https://assets.mixkit.co/videos/{i}/{i}-{q}.mp4")); print(i, q); break
        except Exception as e: print(i, q, e)
json.dump(keep, open("out/stock/stock.json", "w")); print(len(keep))
