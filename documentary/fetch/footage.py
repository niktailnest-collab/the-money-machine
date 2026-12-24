"""Finds public-domain industrial film on the Internet Archive (Prelinger collection) and makes contact sheets."""
import json, os, subprocess, urllib.parse, urllib.request
os.makedirs("out/sheets", exist_ok=True); os.makedirs("films", exist_ok=True)
Q = ["adding machine", "office machines", "punched card", "computer", "money banking", "stock exchange", "typewriter",
     "automation factory", "telephone switchboard", "printing press", "teletype"]
get = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "money-machines-doc/1.0"}), timeout=60))
seen, rows = set(), []
for q in Q:
    u = "https://archive.org/advancedsearch.php?" + urllib.parse.urlencode(
        {"q": f'collection:prelinger AND mediatype:movies AND ({q})', "rows": 5, "output": "json", "sort[]": "downloads desc"}) \
        + "&fl[]=identifier&fl[]=title&fl[]=year&fl[]=licenseurl&fl[]=downloads"
    try: docs = get(u)["response"]["docs"]
    except Exception as e: print(q, e); continue
    for d in docs:
        if d["identifier"] in seen: continue
        seen.add(d["identifier"]); rows.append(dict(d, q=q))
for d in rows[:34]:
    i = d["identifier"]
    try:
        fs = get(f"https://archive.org/metadata/{i}")["files"]
        c = [f for f in fs if f["name"].lower().endswith(".mp4") and int(f.get("size", 0)) < 4e8]
        c.sort(key=lambda f: -int(f.get("height") or 0) * 1e6 - int(f.get("size", 0)))
        if not c: continue
        f = c[0]; url = f"https://archive.org/download/{i}/" + urllib.parse.quote(f["name"])
        d.update(file=url, height=f.get("height"), length=f.get("length"))
        p = f"films/{i}.mp4"; subprocess.run(["curl", "-sL", "-m", "240", "-o", p, url], check=True)
        L = float(f.get("length") or 600)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", p, "-vf", f"fps=48/{L},scale=240:-2,tile=8x6", "-frames:v", "1", "-q:v", "5", f"out/sheets/{i}.jpg"], check=False, timeout=400)
        print(i, d.get("title"), f.get("height"), f.get("length"), d.get("licenseurl"), flush=True)
    except Exception as e: print(i, "skip", e, flush=True)
    if os.path.exists(f"films/{i}.mp4"): os.remove(f"films/{i}.mp4")
json.dump(rows, open("out/sheets/films.json", "w"), indent=1)
