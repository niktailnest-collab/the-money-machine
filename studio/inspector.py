"""The final inspector: looks at a finished film, its trailer Short and its thumbnails before the owner sees them,
with the checklist a person would use (owner, 18 Dec 2026: "every time something goes wrong you check it
personally - when my subscription ends you won't be there").

Runs on the Kaggle GPU with its own open vision AI (kaggle/inspect/run.py sets LOCAL_VL=1), so it never waits for an
outside quota; anywhere else it uses the free online vision AIs.

    python studio/inspector.py <slug> <film.mp4> <timeline.json> <short.mp4> <thumbs dir> [sets.json]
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

# One picture per question, with plain yes/no questions: a small vision AI misses things in a contact sheet (a 4x3
# sheet shrinks to tiles too small to see a painted person - the first trial found nothing in a cut that had them).
SET_Q = """This is a background painting for an animated film. It must be an EMPTY place. Look carefully at the whole
picture, including the edges, posters, photos, screens, windows and reflections. Answer in JSON:
{"person": true/false (any person, human figure, silhouette, face or body part anywhere),
 "text": true/false (large readable words or gibberish letters on a sign, screen or paper),
 "logo": true/false (a real company's logo),
 "what": "one short sentence on what you found, or empty"}"""

THUMB_Q = """This is a YouTube thumbnail: flat 2D cartoon characters over a painted background, with big words.
Answer in JSON:
{"face_covered": true/false (any words, label or shape lying over a character's face or eyes),
 "words_cut": true/false (any word cut off by the edge of the picture),
 "nonsense": true/false (misspelled or meaningless words),
 "no_face": true/false (no character's face clearly visible),
 "what": "one short sentence on the problem, or empty"}"""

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


def ask(prompt, image):
    try:
        r = ai.generate(prompt, want_json=True, images=[image], max_tokens=300, retries=1)
        return r if isinstance(r, dict) else {}
    except Exception as e:
        print(f"[inspector] a check could not run: {type(e).__name__}", flush=True)
        return None


def yes(r, k):
    return str(r.get(k, "")).strip().lower() in ("true", "yes", "1")


def blank(png):
    """A black or blank frame (checked in code: no AI needed)."""
    from PIL import Image, ImageStat
    st = ImageStat.Stat(Image.open(io.BytesIO(png)).convert("L"))
    return st.mean[0] < 8 or st.stddev[0] < 3


def actions(problems, sets):
    """What the conductor can fix by itself: repaint sets with a painted person/text/logo, cut again after blank
    frames, make new thumbnails."""
    repaint = sorted({p.get("set") for p in problems if p.get("where") == "set" and p.get("set") in sets})
    recut = sum(1 for p in problems if p.get("kind") == "blank" and p.get("where") == "film") >= 2
    rethumb = any(p.get("where") == "thumb" and p.get("kind") in ("face", "words") for p in problems)
    return {"repaint": repaint[:6], "recut": recut, "rethumb": rethumb}


def inspect(slug, film, timeline, short, thumbs_dir, set_files=None):
    """set_files: {set id: picture path} - the chosen painting of every set the film uses."""
    sb = json.load(open(os.path.join(ROOT, "episodes", slug, "storyboard.json"), encoding="utf-8"))
    tl = json.load(open(timeline))
    sets = {k for k, s in sb.get("shots", {}).items() if s.get("set")}
    used = {str(b["shots"][0]) for b in tl if b.get("shots") and b.get("lines")}
    problems, checked, missed = [], {"sets": 0, "film": 0, "short": 0, "thumbs": 0}, []

    # 1. every set picture, alone: the one problem a cartoon film can't hide (a person painted into the room)
    for sid, paths in sorted((set_files or {}).items()):
        for path in ([paths] if isinstance(paths, str) else paths or []):
            if sid not in used or not path or not os.path.exists(path):
                continue
            r = ask(SET_Q, open(path, "rb").read())
            if r is None:
                missed.append(f"set {sid}")
                continue
            checked["sets"] += 1
            for k, kind in (("person", "people"), ("text", "text"), ("logo", "brand")):
                if yes(r, k):
                    problems.append({"where": "set", "set": sid, "kind": kind, "severity": 3, "file":
                                     os.path.basename(path), "what": f"the {sid} background: {r.get('what') or kind}"})

    # 2. the film and the Short: blank or black frames (code)
    for b in tl:
        if not b.get("lines"):
            continue
        png = grab(film, (b["t0"] + b["t1"]) / 2, 320)
        if png:
            checked["film"] += 1
            if blank(png):
                problems.append({"where": "film", "kind": "blank", "severity": 3,
                                 "what": f"a blank frame at {int(b['t0'] // 60)}:{int(b['t0'] % 60):02d}"})
    if short and os.path.exists(short):
        d = duration(short)
        for i in range(8):
            png = grab(short, d * (i + 0.5) / 8, 270)
            if png:
                checked["short"] += 1
                if blank(png):
                    problems.append({"where": "short", "kind": "blank", "severity": 3,
                                     "what": f"a blank moment at {int(d * (i + 0.5) / 8)} s"})

    # 3. each thumbnail, alone, at full size
    if thumbs_dir and os.path.isdir(thumbs_dir):
        for n in (1, 2, 3):
            p = next((os.path.join(thumbs_dir, f"thumbnail_{n}{e}") for e in (".jpg", ".png")
                      if os.path.exists(os.path.join(thumbs_dir, f"thumbnail_{n}{e}"))), None)
            if not p:
                continue
            r = ask(THUMB_Q, open(p, "rb").read())
            if r is None:
                missed.append(f"thumbnail {n}")
                continue
            checked["thumbs"] += 1
            for k, kind, what in (("face_covered", "face", "words cover a face"),
                                  ("words_cut", "words", "words are cut off"),
                                  ("nonsense", "words", "the words look wrong"),
                                  ("no_face", "face", "no face is clearly visible")):
                if yes(r, k):
                    problems.append({"where": "thumb", "thumb": n, "kind": kind, "severity": 2,
                                     "what": f"thumbnail {n}: {r.get('what') or what}"})

    out = {"made": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "problems": problems, "actions": actions(problems, sets), "checked": checked, "missed": missed}
    json.dump(out, open(os.path.join(ROOT, "episodes", slug, "inspection.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(out, indent=1)[:3000], flush=True)
    return out


def summary(insp):
    """Plain words for the owner about what is still not right (empty if nothing worth saying)."""
    serious = [p for p in insp.get("problems", []) if int(p.get("severity") or 0) >= 2]
    words = {"film": "In the film", "short": "In the Short", "thumb": "In the thumbnails", "set": "In a background"}
    lines = [f"• {words.get(p.get('where'), 'Somewhere')}: {str(p.get('what', p.get('kind', '')))[:120]}"
             for p in serious[:5]]
    if insp.get("missed"):
        lines.append("• The automatic check couldn't look at: " + ", ".join(insp["missed"]))
    return "\n".join(lines)


if __name__ == "__main__":  # ... [sets.json: {set id: picture path}]
    files = json.load(open(sys.argv[6])) if len(sys.argv) > 6 and sys.argv[6] else None
    inspect(*sys.argv[1:6], set_files=files)
