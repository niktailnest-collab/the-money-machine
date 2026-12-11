"""Thumbnails: always recognisably Money & Machines, never the same template twice in a row.

python studio/thumbnail.py <slug> <film_dir>   -> <film_dir>/thumbnail.png (the chosen one) + thumbnail_1..3.png

What stays the same on every thumbnail (the channel's look):
  - the anime still from the film, graded punchy
  - the Money & Machines mark (gold "M&M" badge) in the top-left corner
  - Poppins Bold lettering with a dark outline, one word or number in an accent colour

What changes from video to video (so the channel never looks mass-produced):
  - layout: "face_words", "big_number", "before_after", "question", "scene_title"
  - which side the text sits on, the accent colour, the picture used
Three different layouts are made for each video. Any that looks too close to a recent thumbnail (picture
fingerprint and layout) is dropped; the free AI vision model picks the clearest one at phone size. All three are
kept, so the owner can run YouTube's "Test & compare" with them.

Words come from the storyboard's "thumbnail" section if present:
  {"words": "BUILT IN ONE WEEKEND", "number": "$22,000", "number_label": "FIRST WEEK", "question": "...?",
   "before_shot": "x2", "after_shot": "l1", "hero_shot": "l1"}
otherwise the free AI writes them from the storyboard (honest: only numbers that are in the film).
"""
import io
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "story_test"))
GOLD = (255, 200, 90)
ACCENTS = [(255, 200, 90), (120, 220, 255), (255, 120, 120), (150, 255, 170), (255, 160, 220)]
LAYOUTS = ["face_words", "big_number", "before_after", "question", "scene_title"]
HIST = os.path.join(ROOT, "data", "thumbs")


def fonts():
    from ep1 import FONT_B, FONT_M, font
    return (lambda s: font(FONT_B, s)), (lambda s: font(FONT_M, s))


def frame(film_dir, sb, timeline, shot, tag):
    """Clean picture of a shot (middle of its first beat), 1280x720."""
    t = None
    for b in timeline:
        if shot and (shot in b["shots"] or any(shot in s for s in b["shots"] if s.startswith("call:"))):
            t = (b["t0"] + b["t1"]) / 2
            break
    if t is None:
        t = timeline[len(timeline) // 3]["t0"] + 1
    clean = os.path.join(film_dir, "clean_no_text.mp4")
    src = clean if os.path.exists(clean) else os.path.join(film_dir, f"{sb['film']}.mp4")
    png = os.path.join(film_dir, f"_th_{tag}.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1", png],
                   check=True)
    im = Image.open(png).convert("RGB")
    w, h = im.size
    bar = int(h * 0.09)
    im = im.crop((0, bar, w, h - bar)).resize((1280, 720), Image.LANCZOS)
    return ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(1.25)).enhance(1.12)


def shade(im, side, strength=175):
    m = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(m)
    if side == "left":
        d.rectangle([0, 0, 740, 720], fill=strength)
    elif side == "right":
        d.rectangle([540, 0, 1280, 720], fill=strength)
    else:
        d.rectangle([0, 420, 1280, 720], fill=strength)
    m = m.filter(ImageFilter.GaussianBlur(110))
    return Image.composite(Image.new("RGB", im.size, (8, 8, 14)), im, m)


def wrap(d, text, f, maxw):
    lines, cur = [], ""
    for wd in text.split():
        if d.textlength((cur + " " + wd).strip(), font=f) > maxw and cur:
            lines.append(cur)
            cur = wd
        else:
            cur = (cur + " " + wd).strip()
    return lines + [cur]


def big_text(im, text, x, y, size, maxw, accent, last_gold=True, align="left"):
    B, _ = fonts()
    d = ImageDraw.Draw(im)
    f = B(size)
    lines = wrap(d, text.upper(), f, maxw)
    while len(lines) > 3 and size > 70:
        size -= 10
        f = B(size)
        lines = wrap(d, text.upper(), f, maxw)
    lh = int(size * 1.08)
    y0 = y - len(lines) * lh // 2
    for i, ln in enumerate(lines):
        tw = d.textlength(ln, font=f)
        xx = x if align == "left" else (x - tw if align == "right" else x - tw / 2)
        col = accent if (last_gold and i == len(lines) - 1) else (255, 255, 255)
        d.text((xx, y0 + i * lh), ln, font=f, fill=col, stroke_width=max(6, size // 14), stroke_fill=(10, 8, 12))


def brand(im):
    """The channel mark: gold badge with M&M, always top-left."""
    B, _ = fonts()
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([28, 26, 150, 84], radius=14, fill=GOLD + (245,))
    f = B(36)
    tw = d.textlength("M&M", font=f)
    d.text((89 - tw / 2, 33), "M&M", font=f, fill=(20, 16, 10))


def layout_face_words(sb, th, film_dir, tl, accent, side):
    im = shade(frame(film_dir, sb, tl, th.get("hero_shot"), "hero"), side)
    x = 60 if side == "left" else 1220
    big_text(im, th["words"], x, 390, 118, 660, accent, align="left" if side == "left" else "right")
    return im


def layout_big_number(sb, th, film_dir, tl, accent, side):
    im = shade(frame(film_dir, sb, tl, th.get("hero_shot"), "hero"), side, 190)
    B, _ = fonts()
    d = ImageDraw.Draw(im)
    x = 60 if side == "left" else 1220
    num = th["number"]
    size = 190
    f = B(size)
    while d.textlength(num, font=f) > 700 and size > 100:
        size -= 10
        f = B(size)
    tw = d.textlength(num, font=f)
    d.text((x if side == "left" else x - tw, 240), num, font=f, fill=accent, stroke_width=12, stroke_fill=(10, 8, 12))
    lab = th.get("number_label", "").upper()
    if lab:
        f2 = B(64)
        lw = d.textlength(lab, font=f2)
        d.text((x if side == "left" else x - lw, 470), lab, font=f2, fill=(255, 255, 255), stroke_width=6,
               stroke_fill=(10, 8, 12))
    return im


def layout_before_after(sb, th, film_dir, tl, accent, side):
    a = ImageEnhance.Color(frame(film_dir, sb, tl, th.get("before_shot"), "before")).enhance(0.35)  # the low point
    b = frame(film_dir, sb, tl, th.get("after_shot"), "after")
    im = Image.new("RGB", (1280, 720))
    im.paste(a.crop((320, 0, 960, 720)), (0, 0))
    im.paste(b.crop((320, 0, 960, 720)), (640, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([628, 0, 652, 720], fill=(10, 8, 12))
    d.polygon([(612, 300), (680, 360), (612, 420)], fill=accent)  # arrow: from struggle to success
    B, _ = fonts()
    for x, t, c in ((40, th.get("before_label", "BEFORE"), (235, 235, 235)),
                    (690, th.get("after_label", "AFTER"), accent)):
        d.text((x, 600), t.upper(), font=B(76), fill=c, stroke_width=7, stroke_fill=(10, 8, 12))
    return im


def layout_question(sb, th, film_dir, tl, accent, side):
    im = shade(frame(film_dir, sb, tl, th.get("hero_shot"), "hero"), "bottom", 200)
    big_text(im, th.get("question") or (th["words"] + "?"), 640, 585, 92, 1160, accent, align="center")
    return im


def layout_scene_title(sb, th, film_dir, tl, accent, side):
    im = shade(frame(film_dir, sb, tl, th.get("scene_shot") or th.get("after_shot"), "scene"), side, 160)
    x = 60 if side == "left" else 1220
    big_text(im, sb.get("title", th["words"]), x, 390, 104, 640, accent, align="left" if side == "left" else "right")
    return im


BUILD = {"face_words": layout_face_words, "big_number": layout_big_number, "before_after": layout_before_after,
         "question": layout_question, "scene_title": layout_scene_title}


def phash(im):
    """64-bit picture fingerprint (DCT of a 32x32 grey copy)."""
    import cv2
    g = np.asarray(im.convert("L").resize((32, 32), Image.LANCZOS), np.float32)
    c = cv2.dct(g)[:8, :8]
    return (c > np.median(c)).flatten()


def too_close(im, layout, slug):
    """True if this looks like one of the last 6 thumbnails of other videos (similar picture, or same layout and a
    fairly similar picture)."""
    idx = os.path.join(HIST, "index.json")
    hist = [x for x in (json.load(open(idx)) if os.path.exists(idx) else []) if x["slug"] != slug]
    h = phash(im)
    for prev in hist[-6:]:
        dist = int(np.sum(h != np.array(prev["hash"], bool)))
        if dist < 12 or (prev["layout"] == layout and dist < 22):
            return True
    return any(prev["layout"] == layout for prev in hist[-1:])  # never the same layout as the last video


def remember(slug, im, layout):
    os.makedirs(HIST, exist_ok=True)
    idx = os.path.join(HIST, "index.json")
    hist = json.load(open(idx)) if os.path.exists(idx) else []
    hist = [x for x in hist if x["slug"] != slug] + [{"slug": slug, "layout": layout,
                                                       "hash": phash(im).astype(int).tolist()}]
    json.dump(hist, open(idx, "w"))
    im.resize((320, 180)).save(os.path.join(HIST, f"{slug}.jpg"), quality=80)


def words_for(sb):
    th = dict(sb.get("thumbnail", {}))
    if th.get("words"):
        return th
    try:
        from studio import ai
        subs = " ".join((l.get("sub") or l["text"]) for l in sb["lines"])[:6000]
        r = ai.generate("Write honest YouTube thumbnail text for this animated true story. JSON with: words (2-4 "
                        "punchy words), number (the single most striking money or user number that appears in the "
                        "lines, written as on screen, e.g. $22,000), number_label (2-3 words), question (max 6 "
                        "words, ends with ?), before_label (1-2 words), after_label (1-2 words). No lies, no emoji."
                        f"\nTITLE: {sb['title']}\nLINES: {subs}", want_json=True, max_tokens=400)
        th.update({k: v for k, v in r.items() if isinstance(v, str) and v})
    except Exception as e:
        print(f"[thumb] AI words unavailable: {e}", flush=True)
    th.setdefault("words", sb["title"])
    return th


def shots_for(sb, th):
    talk = [l.get("talk") for l in sb["lines"] if l.get("talk") and l["talk"] not in ("L", "R")]
    solo = lambda moods: [b["shots"][0] for b in sb["beats"] if b.get("mood") in moods and "lines" in b  # noqa
                          and not b["shots"][0].startswith("call:") and b["shots"][0] != "end"]
    low, high = solo(("low", "tension")), solo(("hype", "climb"))
    th.setdefault("hero_shot", talk[len(talk) // 2] if talk else (high or low or [None])[0])
    th.setdefault("before_shot", low[0] if low else th["hero_shot"])
    th.setdefault("after_shot", high[-1] if high else th["hero_shot"])
    return th


def choose(im_list):
    """Let the free AI vision model pick the clearest at phone size; falls back to the first."""
    try:
        from studio import ai
        imgs = []
        for _, im in im_list:
            b = io.BytesIO()
            im.resize((480, 270)).save(b, "JPEG", quality=85)
            imgs.append(b.getvalue())
        r = ai.generate(f"These are {len(imgs)} YouTube thumbnails (in order 0..). Which is clearest and most "
                        "intriguing at phone size, with readable text and a clear focal point? Return JSON "
                        "{\"best\": n, \"why\": \"...\"}", want_json=True, images=imgs, max_tokens=300)
        return int(r.get("best", 0)) % len(im_list)
    except Exception:
        return 0


def make(slug, film_dir, seed=None):
    sb = json.load(open(os.path.join(ROOT, "episodes", slug, "storyboard.json"), encoding="utf-8"))
    tl = json.load(open(os.path.join(film_dir, "timeline.json")))
    th = shots_for(sb, words_for(sb))
    rng = np.random.default_rng(seed if seed is not None else sum(map(ord, slug)))
    order = [str(x) for x in rng.permutation(LAYOUTS)]
    if not th.get("number"):
        order = [x for x in order if x != "big_number"]
    made = []
    for k, lay in enumerate(order):
        if len(made) == 3:
            break
        accent = GOLD if not made else ACCENTS[int(rng.integers(1, len(ACCENTS)))]
        side = ["left", "right"][int(rng.integers(2))]
        try:
            im = BUILD[lay](sb, th, film_dir, tl, accent, side)
        except Exception as e:
            print(f"[thumb] {lay}: {type(e).__name__} {e}", flush=True)
            continue
        brand(im)
        if too_close(im, lay, slug):
            print(f"[thumb] {lay}: too close to a recent thumbnail, skipped", flush=True)
            continue
        made.append((lay, im))
    if not made:
        raise SystemExit("no thumbnail was different enough from recent ones")
    for i, (lay, im) in enumerate(made, 1):
        im.save(os.path.join(film_dir, f"thumbnail_{i}.png"))
    best = choose(made)
    lay, im = made[best]
    im.save(os.path.join(film_dir, "thumbnail.png"))
    remember(slug, im, lay)
    print(f"[thumb] chose {lay} (of {', '.join(x for x, _ in made)})", flush=True)
    return os.path.join(film_dir, "thumbnail.png")


if __name__ == "__main__":
    print(make(sys.argv[1], sys.argv[2]))
