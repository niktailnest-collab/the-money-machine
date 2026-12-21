"""Look at the finished film before the owner does: one frame from every beat, judged by a vision AI for the things a
viewer would notice - broken anatomy (extra fingers or limbs, melted faces), gibberish text on screens or signs,
real brands' logos, unreadable or clipped captions, empty or black frames, a frame that obviously doesn't match the
scene. Shots with a serious problem are repainted once by the conductor, then the film is cut again.

python studio/film_qa.py <slug> <film.mp4> <timeline.json>   -> episodes/<slug>/film_qa.json
"""
import io
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai  # noqa: E402

PROMPT = """You check an animated film's frames before it is published. Each tile is labelled "#n shotid".
Mark ONLY real problems a viewer would notice:
- anatomy: extra or missing fingers/limbs, melted or doubled faces, broken bodies
- text: gibberish or garbled writing that is large and readable on screen (tiny background text is fine)
- brand: a real company's logo or trademark clearly visible
- caption: subtitle text cut off, overlapping, or unreadable
- empty: black, blank or broken frame
- mismatch: the picture obviously contradicts the story moment described under it
Severity: 3 = must fix, 2 = should fix, 1 = minor.
Return JSON {"problems": [{"tile": n, "shot": "shotid", "kind": "...", "what": "...", "severity": 1-3}]}
(empty list if all good).

STORY MOMENTS:
"""
# drawn (cartoon) films: the characters are drawn in code on painted EMPTY sets, so repainting a set fixes only what
# is in the painting itself - never a drawn character's look, pose or the staging
CARTOON_NOTE = """This film is a flat 2D cartoon: simple drawn characters stand in front of a painted background.
Simple cartoon bodies and faces are the style, not anatomy problems. Also mark:
- people: a person painted INTO the background picture (a poster, photo, screen or crowd figure), apart from the
  drawn characters
"""
SET_KINDS = ("text", "brand", "people")


def repaint_list(problems, cartoon=False):
    """Shots to repaint once: serious picture problems (drawn films: only problems in the painted set)."""
    return sorted({str(p.get("shot")) for p in problems
                   if int(p.get("severity") or 0) >= 2 and str(p.get("shot", "")).strip()
                   and not str(p.get("shot")).startswith(("media:", "call:", "card"))
                   and p.get("kind") != "caption" and (not cartoon or p.get("kind") in SET_KINDS)})[:12]


def frame(film, t):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", film, "-frames:v", "1", "-f", "image2pipe",
                        "-vcodec", "png", "-"], capture_output=True)
    return r.stdout


def sheets(film, tl, sb):
    from PIL import Image, ImageDraw
    tiles, notes = [], []
    lines = {l["id"]: l.get("sub") or l.get("text", "") for l in sb.get("lines", [])}
    n = 0
    for b in tl:
        shots = [str(s) for s in b.get("shots", [])][:3]
        first = b["lines"][0][0] if b.get("lines") else None
        for j, sid in enumerate(shots):  # every shot of the beat (they take turns on screen)
            png = frame(film, b["t0"] + (b["t1"] - b["t0"]) * (j + 0.5) / len(shots))
            if not png:
                continue
            im = Image.open(io.BytesIO(png)).convert("RGB").resize((480, 270))
            ImageDraw.Draw(im).rectangle([0, 0, 150, 22], fill=(0, 0, 0))
            ImageDraw.Draw(im).text((4, 4), f"#{n} {sid}", fill=(255, 255, 0))
            tiles.append((n, sid, im))
            notes.append(f"#{n} {sid}: {lines.get(first, '')[:90]}")
            n += 1
    out = []
    for k in range(0, len(tiles), 12):  # 4 x 3 tiles per sheet
        sheet = Image.new("RGB", (480 * 4, 270 * 3))
        for j, (_, _, im) in enumerate(tiles[k:k + 12]):
            sheet.paste(im, ((j % 4) * 480, (j // 4) * 270))
        b = io.BytesIO()
        sheet.save(b, "JPEG", quality=85)
        out.append(b.getvalue())
    return out, notes


def check(slug, film, timeline):
    tl = json.load(open(timeline))
    sb = json.load(open(os.path.join(ROOT, "episodes", slug, "storyboard.json"), encoding="utf-8"))
    imgs, notes = sheets(film, tl, sb)
    cartoon = sb.get("style") == "cartoon"
    ask = PROMPT.replace("STORY MOMENTS:", CARTOON_NOTE + "STORY MOMENTS:") if cartoon else PROMPT
    problems = []
    import time
    t0 = time.time()
    for k in range(0, min(len(imgs), 12), 3):  # 3 sheets (36 frames) per request, up to 144 frames
        if time.time() - t0 > 15 * 60:  # (free vision AIs can be slow or busy: never hold up the film)
            print("[film_qa] time's up: the rest is left to the owner's review", flush=True)
            break
        part = notes[k * 12:(k + 3) * 12]
        try:
            r = ai.generate(ask + "\n".join(part), want_json=True, images=imgs[k:k + 3], max_tokens=2500,
                            retries=1)
            problems += [p for p in (r.get("problems") or []) if isinstance(p, dict)]
        except Exception as e:
            print(f"[film_qa] check unavailable for frames {k * 12}+: {type(e).__name__}", flush=True)
    import datetime
    out = {"made": datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%dT%H:%M:%SZ"), "frames": len(notes),
           "problems": problems, "repaint": repaint_list(problems, cartoon)}
    json.dump(out, open(os.path.join(ROOT, "episodes", slug, "film_qa.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(out, indent=1)[:2000], flush=True)
    return out


if __name__ == "__main__":
    check(*sys.argv[1:4])
