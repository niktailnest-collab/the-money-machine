"""Modern stock footage from Mixkit (free licence, no account): reads topic pages, keeps clips whose own page says
Free License, makes one preview strip per clip. Used for style samples; the pipeline will use the Pexels/Coverr APIs."""
import json, os, re, subprocess, time, urllib.request
os.makedirs("out/stock", exist_ok=True); UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131 Safari/537.36"}
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40).read().decode("utf8", "ignore")
T = ["programmer", "laptop", "startup", "coding", "office", "freelancer", "typing", "city-night", "skyline", "smartphone", "small-business", "coworking", "home-office", "computer", "entrepreneur", "meeting", "software", "working-from-home"]
seen, rows, log = set(), [], []
for t in T:
    for base in (f"https://mixkit.co/free-stock-video/{t}/", f"https://mixkit.co/free-stock-video/discover/{t}/"):
        try: h = get(base)
        except Exception as e: log.append(f"{base} {e}"); continue
        L = re.findall(r'href="(/free-stock-video/[a-z0-9-]+-(\d+)/)"', h); n = 0
        for u, i in L:
            if i in seen or n >= 9: continue
            seen.add(i); n += 1; rows.append(dict(id=i, topic=t, page="https://mixkit.co" + u))
        log.append(f"{base} {len(L)}"); break
print("\n".join(log), len(rows), flush=True); keep = []
for r in rows[:130]:
    try:
        h = get(r["page"]); r["title"] = re.sub(r"\s+", " ", re.search(r"<title>(.*?)</title>", h, re.S)[1])[:120]
        r["free"] = bool(re.search(r"Free License", h)) and not re.search(r"item--restricted|Restricted License</a>", h)
        m = re.findall(r'https://assets\.mixkit\.co/[^"\' ]+?\.mp4', h); m = [x for x in m if i and r["id"] in x]; r["mp4"] = sorted(set(m), key=lambda x: ("1080" not in x, "720" not in x))[:4]
        src = next((x for x in m if "360" in x or "small" in x), (m or [None])[0])
        if not src: continue
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", "fps=1/2,scale=256:144:force_original_aspect_ratio=decrease,pad=256:144,tile=4x1", "-frames:v", "1", f"out/stock/{r['id']}.jpg"], timeout=60, check=False); keep.append(r)
    except Exception as e: print(r["id"], e, flush=True)
    time.sleep(.3)
json.dump(keep, open("out/stock/stock.json", "w"), indent=0); print(len(keep))
