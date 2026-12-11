"""Make a YouTube thumbnail (1280x720) from the finished film.

python studio/thumbnail.py <slug> <film_dir>  -> <film_dir>/thumbnail.png

Takes the clean (no text) picture of the storyboard's "thumbnail" shot (or the first talking close-up), makes it
punchier, and adds 2-4 big words (storyboard "thumbnail_text", or the AI shortens the title).
"""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "story_test"))


def pick_time(sb, timeline):
    want = sb.get("thumbnail_shot")
    talk = [l.get("talk") for l in sb["lines"] if l.get("talk") and l["talk"] not in ("L", "R")]
    target = want or (talk[len(talk) // 2] if talk else None)
    for b in timeline:
        if target and target in b["shots"]:
            return (b["t0"] + b["t1"]) / 2
    return timeline[len(timeline) // 3]["t0"] + 1.0


def make(slug, film_dir):
    from ep1 import FONT_B, font
    sb = json.load(open(os.path.join(ROOT, "episodes", slug, "storyboard.json"), encoding="utf-8"))
    tl = json.load(open(os.path.join(film_dir, "timeline.json")))
    clean = os.path.join(film_dir, "clean_no_text.mp4")
    src = clean if os.path.exists(clean) else os.path.join(film_dir, f"{sb['film']}.mp4")
    png = os.path.join(film_dir, "_thumb_src.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{pick_time(sb, tl):.2f}", "-i", src,
                    "-frames:v", "1", png], check=True)
    im = Image.open(png).convert("RGB")
    w, h = im.size
    bar = int(h * 0.09)
    im = im.crop((0, bar, w, h - bar)).resize((1280, 720), Image.LANCZOS)
    im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(1.25)).enhance(1.12)
    words = sb.get("thumbnail_text")
    if not words:
        try:
            from studio import ai
            words = ai.generate(f"Write 2 to 4 punchy, honest words for a YouTube thumbnail about: {sb['title']}. "
                                "No clickbait lies, no emojis. Return only the words.", max_tokens=30).strip().strip('"')
        except Exception:
            words = sb["title"]
    words = words.upper()[:28]
    shade = Image.new("L", (1280, 720), 0)
    ImageDraw.Draw(shade).rectangle([0, 0, 760, 720], fill=170)
    shade = shade.filter(ImageFilter.GaussianBlur(120))
    im = Image.composite(Image.new("RGB", im.size, (8, 8, 14)), im, shade)
    d = ImageDraw.Draw(im)
    f = font(FONT_B, 118)
    lines, cur = [], ""
    for wd in words.split():
        if d.textlength((cur + " " + wd).strip(), font=f) > 700:
            lines.append(cur)
            cur = wd
        else:
            cur = (cur + " " + wd).strip()
    lines.append(cur)
    y = 360 - len(lines) * 66
    for i, ln in enumerate(lines):
        d.text((56, y + i * 132), ln, font=f, fill=(255, 214, 120) if i == len(lines) - 1 else (255, 255, 255),
               stroke_width=8, stroke_fill=(10, 8, 12))
    out = os.path.join(film_dir, "thumbnail.png")
    im.save(out)
    return out


if __name__ == "__main__":
    print(make(sys.argv[1], sys.argv[2]))
