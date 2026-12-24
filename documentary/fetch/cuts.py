"""Pulls the chosen stretches of public-domain film (item must carry a public-domain licence link)."""
import json, os, subprocess, urllib.parse, urllib.request
os.makedirs("out/cuts", exist_ok=True); lic = {}
for name, item, a, d in json.load(open("documentary/fetch/cuts.json")):
    m = json.load(urllib.request.urlopen(f"https://archive.org/metadata/{item}", timeout=60)); L = m["metadata"].get("licenseurl", "")
    assert "publicdomain" in L, (item, L)
    if not os.path.exists(item + ".mp4"):
        f = max((f for f in m["files"] if f["name"].lower().endswith(".mp4")), key=lambda f: (int(f.get("height") or 0), int(f.get("size", 0))))
        subprocess.run(["curl", "-sL", "-o", item + ".mp4", f"https://archive.org/download/{item}/" + urllib.parse.quote(f["name"])], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a), "-i", item + ".mp4", "-t", str(d), "-an", "-c:v", "libx264", "-crf", "14", f"out/cuts/{name}.mp4"], check=True)
    lic[name] = dict(item=item, title=m["metadata"].get("title"), year=m["metadata"].get("date") or m["metadata"].get("year"), licence=L, start=a, url=f"https://archive.org/details/{item}")
json.dump(lic, open("out/cuts/licences.json", "w"), indent=1)
