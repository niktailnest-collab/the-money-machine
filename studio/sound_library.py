"""Real recorded ambience and sound effects for the films, CC0 only (free for any use, no attribution needed).

python studio/sound_library.py   (run by .github/workflows/sound_library.yml; needs internet)
Searches the Openverse audio API (openly licensed media index, no key needed) for CC0 clips per category,
downloads a few good ones per category into assets/sfx/<category>/, converts them to 48 kHz mono WAV, and records
each clip's source, creator and licence in assets/sfx/LICENSES.csv. The film (engine/ep1.ambience / sfx) uses these
recordings instead of synthesised noise when they exist. Audit, 15 Dec 2026: "rain", "cafe" and "room" were all
filtered white noise.
"""
import csv
import json
import os
import subprocess
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(ROOT, "assets", "sfx")
API = "https://api.openverse.org/v1/audio/"
UA = {"User-Agent": "MoneyMachinesStudio/1.0 (github.com/niktailnest-collab/the-money-machine)"}

# category -> (searches, minimum seconds, how many clips)
CATS = {
    "room": (["room tone quiet apartment", "quiet office ambience", "room tone"], 20, 3),
    "rain": (["rain on window", "light rain ambience", "rain city night"], 20, 3),
    "crowd": (["cafe ambience", "coffee shop background", "restaurant crowd murmur"], 20, 3),
    "city": (["city street ambience", "night city traffic distant", "street ambience"], 20, 3),
    "night": (["night crickets ambience", "night ambience quiet"], 20, 2),
    "waves": (["ocean waves", "sea waves beach"], 20, 2),
    "keyboard": (["keyboard typing", "laptop typing"], 4, 3),
    "whoosh": (["whoosh transition", "swoosh"], 0.3, 4),
    "click": (["mouse click", "button click"], 0.1, 3),
    "ping": (["notification ping", "message notification sound"], 0.2, 3),
    "chime": (["success chime", "soft chime"], 0.3, 3),
    "boom": (["cinematic boom impact", "low impact hit"], 0.5, 3),
    "paper": (["paper rustle", "page turn"], 0.3, 2),
    "ring": (["phone ringing", "phone ring tone"], 1, 2),
}


def search(q, page_size=20):
    url = API + "?" + urllib.parse.urlencode({"q": q, "license": "cc0", "page_size": page_size,
                                             "extension": "wav,mp3,ogg,flac"})
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
        return json.loads(r.read()).get("results", [])


def main():
    os.makedirs(LIB, exist_ok=True)
    lic_p = os.path.join(LIB, "LICENSES.csv")
    have = set()
    if os.path.exists(lic_p):
        have = {row["file"] for row in csv.DictReader(open(lic_p))}
    rows = list(csv.DictReader(open(lic_p))) if os.path.exists(lic_p) else []
    for cat, (queries, min_s, want) in CATS.items():
        d = os.path.join(LIB, cat)
        os.makedirs(d, exist_ok=True)
        got = len([f for f in os.listdir(d) if f.endswith(".wav")])
        seen = set()
        for q in queries:
            if got >= want:
                break
            try:
                res = search(q)
            except Exception as e:
                print(f"[sound] {cat} '{q}': {type(e).__name__}", flush=True)
                continue
            res.sort(key=lambda r: -(r.get("duration") or 0) if min_s >= 10 else (r.get("duration") or 9e9))
            for r in res:
                if got >= want:
                    break
                if r.get("license") != "cc0" or r["id"] in seen or not r.get("url"):
                    continue
                dur = (r.get("duration") or 0) / 1000
                if dur and (dur < min_s or (min_s < 10 and dur > 12)):
                    continue
                seen.add(r["id"])
                name = f"{cat}/{r['id'][:8]}.wav"
                if name in have:
                    continue
                raw = os.path.join("/tmp", r["id"])
                try:
                    with urllib.request.urlopen(urllib.request.Request(r["url"], headers=UA), timeout=60) as f:
                        open(raw, "wb").write(f.read(9_000_000))  # ~45-90 s is plenty for a loop
                    cut = ["-t", "90"] if min_s >= 10 else ["-t", "8"]
                    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, *cut, "-ac", "1", "-ar", "48000",
                                    "-af", "loudnorm=I=-23", os.path.join(LIB, name)], check=True)
                except Exception as e:
                    print(f"[sound] {cat} {r['id']}: {type(e).__name__}", flush=True)
                    continue
                rows.append({"file": name, "title": r.get("title", ""), "creator": r.get("creator", ""),
                             "source": r.get("foreign_landing_url") or r.get("url"), "provider": r.get("provider", ""),
                             "license": "CC0 1.0"})
                got += 1
                print(f"[sound] {name}: {r.get('title', '')[:50]} ({dur:.0f}s, {r.get('provider')})", flush=True)
                time.sleep(1)
        save(lic_p, rows)  # after every category, so a time-out keeps what was found
        subprocess.run("git add assets/sfx && git commit -q -m 'Sound library: " + cat + "' && "
                       "(git pull -q --rebase && git push -q) || true", shell=True, cwd=ROOT)
    save(lic_p, rows)
    print(f"[sound] library: {len(rows)} clips", flush=True)


def save(lic_p, rows):
    with open(lic_p, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["file", "title", "creator", "source", "provider", "license"])
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
