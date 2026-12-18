"""The final inspector: looks at a finished film, its trailer Short and its thumbnails before the owner sees them,
with the checklist a person would use (owner, 18 Dec 2026: "every time something goes wrong you check it
personally - when my subscription ends you won't be there").

Runs on the Kaggle GPU with its own open vision AI (kaggle/inspect/run.py sets LOCAL_VL=1), so it never waits for an
outside quota; anywhere else it uses the free online vision AIs.

    python studio/inspector.py <slug> <film.mp4> <timeline.json> <short.mp4> <thumbs dir>
        -> episodes/<slug>/inspection.json  {"problems": [...], "actions": {"repaint": [set ids], "recut": bool,
                                              "rethumb": bool}, "checked": {...}}

The conductor acts on it once (repaint the sets, cut again, or make the thumbnails again) and tells the owner in
plain words about anything left.
"""
import datetime
import io
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai  # noqa: E402

FILM = """You are the final checker of an animated film before it is published. The film is a flat 2D cartoon:
simple drawn characters act in front of a painted background picture. Simple cartoon bodies are the style.
Each tile is one moment, labelled "#n setid". Mark ONLY clear problems a viewer would notice:
- people: a person painted INTO the background picture (a figure, a poster or photo of a person, a crowd), apart
  from the drawn cartoon characters
- text: large gibberish writing in the background picture
- brand: a real company's logo clearly visible
- blank: a black, blank or broken frame
- cutoff: a drawn character's head cut off by the edge of the frame, or a desk or laptop covering a face
- caption: subtitles cut off, overlapping or unreadable
Severity: 3 = must fix, 2 = should fix, 1 = minor. Return JSON {"problems": [{"tile": n, "set": "setid",
"kind": "...", "what": "...", "severity": 1-3}]} (an empty list if all is good)."""

SHORT = """You are the final checker of an upright YouTube Short drawn as a flat 2D cartoon (simple drawn characters
in front of a painted background). The tiles are moments from it, labelled "#n". Mark ONLY clear problems:
- people: a person painted INTO the background picture (not the drawn characters)
- cutoff: the drawn character who is talking is not visible or their face is cut off
- blank: a black, blank or broken frame
- caption: captions cut off, overlapping or unreadable
Severity 1-3 as above. Return JSON {"problems": [{"tile": n, "kind": "...", "what": "...", "severity": 1-3}]}."""

THUMBS = """You check YouTube thumbnails (labelled 1, 2, 3) before they are used. They are flat 2D cartoon
characters over a painted background with big words. Mark ONLY clear problems a viewer would notice on a phone:
- face: words or shapes covering a character's face, or no face clearly visible
- words: words cut off by the edge, unreadable, misspelled or nonsense
- people: a person painted into the background picture
- blank: an empty or broken thumbnail
Severity 1-3. Return JSON {"problems": [{"thumb": n, "kind": "...", "what": "...", "severity": 1-3}]}."""


def grab(video, t, width):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0.0, t):.2f}", "-i", video, "-frames:v", "1",
                        "-vf", f"scale={width}:-2", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
    return r.stdout


def duration(video):
    r = subprocess.run(["ffprobe", "-v", "0", "-show_entries", "format=duration", "-of", "csv=p=0", video],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def sheet(tiles, cols, tw, th):
    """tiles: [(label, png bytes)] -> one labelled JPEG."""
    from PIL import Image, ImageDraw
    rows = (len(tiles) + cols - 1) // cols
    out = Image.new("RGB", (cols * tw, rows * th))
    for i, (label, png) in enumerate(tiles):
        im = Image.open(io.BytesIO(png)).convert("RGB").resize((tw, th))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 8 + 9 * len(label), 22], fill=(0, 0, 0))
        d.text((4, 4), label, fill=(255, 255, 0))
        out.paste(im, ((i % cols) * tw, (i // cols) * th))
    b = io.BytesIO()
    out.save(b, "JPEG", quality=85)
    return b.getvalue()


def ask(prompt, image):
    try:
        r = ai.generate(prompt, want_json=True, images=[image], max_tokens=2000, retries=1)
        return [p for p in (r.get("problems") or []) if isinstance(p, dict)] if isinstance(r, dict) else []
    except Exception as e:
        print(f"[inspector] a check could not run: {type(e).__name__}", flush=True)
        return None


def actions(problems, sets):
    """What the conductor can fix by itself: repaint sets with a painted person/text/logo, cut again after a blank
    frame, make new thumbnails. Staging problems (a face behind a desk) are only reported."""
    repaint = sorted({p.get("set") for p in problems if p.get("where") in ("film", "short")
                      and p.get("kind") in ("people", "text", "brand") and int(p.get("severity") or 0) >= 2
                      and p.get("set") in sets})
    recut = any(p.get("kind") == "blank" and p.get("where") == "film" and int(p.get("severity") or 0) >= 3
                for p in problems)
    rethumb = any(p.get("where") == "thumb" and int(p.get("severity") or 0) >= 2 for p in problems)
    return {"repaint": repaint[:6], "recut": recut, "rethumb": rethumb}


def inspect(slug, film, timeline, short, thumbs_dir):
    sb = json.load(open(os.path.join(ROOT, "episodes", slug, "storyboard.json"), encoding="utf-8"))
    tl = json.load(open(timeline))
    sets = {k for k, s in sb.get("shots", {}).items() if s.get("set")}
    problems, checked, missed = [], {"film": 0, "short": 0, "thumbs": 0}, []

    # the film: one moment from every scene, 12 to a sheet
    tiles, tile_set = [], {}
    for b in tl:
        if not b.get("lines") or not b.get("shots"):
            continue
        png = grab(film, (b["t0"] + b["t1"]) / 2, 480)
        if png:
            n = len(tiles)
            tile_set[n] = str(b["shots"][0])
            tiles.append((f"#{n} {tile_set[n]}", png))
    for k in range(0, len(tiles), 12):
        got = ask(FILM, sheet(tiles[k:k + 12], 4, 480, 270))
        if got is None:
            missed.append(f"film moments {k}-{k + 11}")
            continue
        for p in got:
            try:
                n = int(str(p.get("tile", "")).lstrip("#"))
            except ValueError:
                n = -1
            p.update(where="film", set=tile_set.get(n, p.get("set")))
            problems.append(p)
        checked["film"] += len(tiles[k:k + 12])

    # the trailer Short: 8 moments
    if short and os.path.exists(short):
        d = duration(short)
        st = [(f"#{i}", grab(short, d * (i + 0.5) / 8, 270)) for i in range(8)]
        st = [(lab, png) for lab, png in st if png]
        if st:
            got = ask(SHORT, sheet(st, 8, 270, 480))
            if got is None:
                missed.append("the Short")
            else:
                problems += [dict(p, where="short") for p in got]
                checked["short"] = len(st)

    # the thumbnails
    if thumbs_dir and os.path.isdir(thumbs_dir):
        th = []
        for n in (1, 2, 3):
            p = next((os.path.join(thumbs_dir, f"thumbnail_{n}{e}") for e in (".jpg", ".png")
                      if os.path.exists(os.path.join(thumbs_dir, f"thumbnail_{n}{e}"))), None)
            if p:
                th.append((str(n), open(p, "rb").read()))
        if th:
            got = ask(THUMBS, sheet(th, len(th), 640, 360))
            if got is None:
                missed.append("the thumbnails")
            else:
                problems += [dict(p, where="thumb") for p in got]
                checked["thumbs"] = len(th)

    out = {"made": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "problems": problems, "actions": actions(problems, sets), "checked": checked, "missed": missed}
    json.dump(out, open(os.path.join(ROOT, "episodes", slug, "inspection.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(out, indent=1)[:3000], flush=True)
    return out


def summary(insp):
    """Plain words for the owner about what is still not right (empty if nothing worth saying)."""
    serious = [p for p in insp.get("problems", []) if int(p.get("severity") or 0) >= 2]
    words = {"film": "In the film", "short": "In the Short", "thumb": "In the thumbnails"}
    lines = [f"• {words.get(p.get('where'), 'Somewhere')}: {str(p.get('what', p.get('kind', '')))[:120]}"
             for p in serious[:5]]
    if insp.get("missed"):
        lines.append("• The automatic check couldn't look at: " + ", ".join(insp["missed"]))
    return "\n".join(lines)


if __name__ == "__main__":
    inspect(*sys.argv[1:6])
