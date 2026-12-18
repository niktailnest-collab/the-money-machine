"""Build the thumbnails from the pieces painted on Kaggle (kaggle/thumb), following docs/THUMBNAILS.md.

python studio/thumbnail.py <slug> <painted_dir> <out_dir>
  painted_dir = the Kaggle output for this video (thumbnail.json + thumb/*.png, *_cut.png)
  out_dir     -> thumbnail_1..3.png (one per concept), thumbnail.png (the AI's pick), thumbs_sheet.jpg,
                 and episodes/<slug>/thumb_choice.json (what was chosen and why, used for learning)

Fixed channel look (every thumbnail): characters painted in the film's anime style with a white cut-out outline
and a soft coloured rim glow, Poppins Black lettering with a dark outline, the key word in an accent box, the small
gold M&M mark top-left, nothing in the bottom-right corner (YouTube puts the video length there).
Each concept's layout places the character, object and words where they read best at phone size.
"""
import io
import json
import os
import re
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
TF = json.load(open(os.path.join(ROOT, "studio", "thumb_formats.json")))
W, H = 1280, 720
GOLD = (255, 200, 90)
INK = (14, 12, 20)
FB = os.path.join(ROOT, "assets", "fonts", "Poppins-Black.ttf")
HIST = os.path.join(ROOT, "data", "thumbs")


def font(size):
    return ImageFont.truetype(FB, int(size))


# ------------------------------------------------------------------ choosing the painted takes
def takes(pdir, iid, cut):
    d = os.path.join(pdir, "thumb")
    suf = "_cut.png" if cut else ".png"
    fs = sorted(f for f in os.listdir(d) if f.startswith(iid + "_") and f.endswith(suf)
                and (cut or not f.endswith("_cut.png")))
    return [os.path.join(d, f) for f in fs]


def cut_ok(path):
    """Heuristic quality of a cut-out: head not cut off at the top, subject not tiny, one solid piece."""
    a = np.asarray(Image.open(path).convert("RGBA"))[:, :, 3]
    if a.max() == 0:
        return -1.0
    top = (a[:6] > 128).mean()
    cover = (a > 128).mean()
    n, _, stats, _ = cv2.connectedComponentsWithStats((a > 128).astype(np.uint8))
    big = sorted(stats[1:, 4], reverse=True)
    frag = (sum(big[1:]) / big[0]) if len(big) > 1 else 0
    sides = ((a[:, :4] > 128).mean() + (a[:, -4:] > 128).mean()) / 2  # background left on the sides
    return round(1.0 - 3 * top - 2 * frag - 2 * sides - (0.5 if cover < 0.12 else 0), 3)


def has_face(path):
    """True if an anime face is in the picture (an object shot must not grow a person)."""
    if not hasattr(cv2, "CascadeClassifier"):  # (OpenCV 5 dropped it: the workflows pin <5; never crash on it)
        print("[thumbnail] face check unavailable in this OpenCV", flush=True)
        return False
    casc = cv2.CascadeClassifier(os.path.join(ROOT, "assets", "lbpcascade_animeface.xml"))
    full = path.replace("_cut.png", ".png")  # the painting before cutting
    im = Image.open(full if os.path.exists(full) else path).convert("RGB")
    g = cv2.equalizeHist(cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2GRAY))
    return len(casc.detectMultiScale(g, 1.05, 3, minSize=(40, 40))) > 0


def best_take(paths, face=None, want=""):
    """AI vision picks the take most like the character's approved face, with the wanted expression and no broken
    hands or faces; heuristics alone if the AI is unavailable."""
    ranked = sorted(paths, key=cut_ok, reverse=True)
    paths = [p for p in ranked if cut_ok(p) > 0.3] or ranked[:2]  # only clean cut-outs go to the AI judge
    if len(paths) == 1:
        return paths[0]
    try:
        from studio import ai
        imgs = [] if face is None else [open(face, "rb").read()]
        for p in paths:
            im = Image.open(p).convert("RGBA")
            bg = Image.new("RGB", im.size, (128, 128, 128))
            bg.paste(im, mask=im.split()[3])
            b = io.BytesIO()
            bg.resize((384, 384)).save(b, "JPEG", quality=85)
            imgs.append(b.getvalue())
        r = ai.generate(("The first picture is a character's reference face. " if face else "")
                        + f"The next {len(paths)} pictures are takes (numbered from 0). Pick the best take for a "
                        f"YouTube thumbnail: {want}. It must look like the same person"
                        " as the reference, have clean anatomy (hands, eyes) and the whole head in frame. Return JSON "
                        "{\"best\": n, \"why\": \"...\"}", want_json=True, images=imgs, max_tokens=200)
        return paths[int(r["best"]) % len(paths)]
    except Exception as e:
        print(f"[thumb] AI pick unavailable ({type(e).__name__}); using the cleanest cut-out", flush=True)
        return max(paths, key=cut_ok)


# ------------------------------------------------------------------ drawing helpers
def cover(path, dim=0.72, blur=2.5, sat=0.9):
    im = Image.open(path).convert("RGB")
    s = max(W / im.width, H / im.height)
    im = im.resize((int(im.width * s + 0.5), int(im.height * s + 0.5)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((x, y, x + W, y + H)).filter(ImageFilter.GaussianBlur(blur))
    im = ImageEnhance.Color(im).enhance(sat)
    return ImageEnhance.Brightness(im).enhance(dim)


def vignette(im, strength=0.55):
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    m = np.clip(1 - strength * np.clip(d - 0.55, 0, 1) ** 1.4, 0, 1)
    a = np.asarray(im).astype(np.float32) * m[..., None]
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def shade_side(im, side, strength=0.6):
    """Darken the side where the words go, so white lettering always reads."""
    x = np.linspace(0, 1, W)
    ramp = np.clip((0.62 - x) / 0.5, 0, 1) if side == "left" else np.clip((x - 0.38) / 0.5, 0, 1)
    m = 1 - strength * ramp[None, :, None]
    return Image.fromarray((np.asarray(im).astype(np.float32) * m).clip(0, 255).astype(np.uint8))


TINT = {"night_glow": ((70, 110, 200), 0.30, 0.86), "golden": ((255, 170, 90), 0.22, 1.0),
        "neon": ((150, 90, 220), 0.25, 0.9), "clean_bright": ((255, 255, 255), 0.0, 1.04)}


def cutout(path, sat=1.15, contrast=1.08, light=None):
    """Cut-out character/object, graded so it sits in the thumbnail's light (cool night, warm sunset...)."""
    im = Image.open(path).convert("RGBA")
    a = np.asarray(im.split()[3])
    n, lab, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate((a > 60).astype(np.uint8), np.ones((5, 5), np.uint8)))
    if n > 2:  # keep the subject only: drop stray bits of wall, window or furniture the cutter left behind
        keep = 1 + int(np.argmax(stats[1:, 4]))
        a = np.where(lab == keep, a, 0).astype(np.uint8)
        im.putalpha(Image.fromarray(a))
    a = im.split()[3]
    bb = a.point(lambda v: 255 if v > 40 else 0).getbbox()
    im = im.crop(bb)
    rgb = ImageEnhance.Contrast(ImageEnhance.Color(im.convert("RGB")).enhance(sat)).enhance(contrast)
    if light in TINT:
        col, amt, bright = TINT[light]
        x = np.asarray(rgb).astype(np.float32)
        lum = x.mean(2, keepdims=True) / 255
        t = np.array(col, np.float32)
        x = x * (1 - amt) + (x * t / 255) * amt * 2 * (1 - 0.5 * lum)  # tint mid-tones, keep highlights
        rgb = ImageEnhance.Brightness(Image.fromarray(x.clip(0, 255).astype(np.uint8))).enhance(bright)
    rgb.putalpha(im.split()[3])
    return rgb


def comp(canvas, layer, x, y):
    """alpha_composite that allows the layer to hang off any edge."""
    x, y = int(x), int(y)
    sx, sy = max(0, -x), max(0, -y)
    if sx >= layer.width or sy >= layer.height or x >= canvas.width or y >= canvas.height:
        return
    canvas.alpha_composite(layer, (max(0, x), max(0, y)), (sx, sy))


def place(canvas, cut, height, cx, bottom=None, top=None, outline=7, rim=(255, 200, 90), flip=False):
    """Paste a cut-out with the channel's signature white outline and a soft coloured rim glow behind it."""
    if flip:
        cut = cut.transpose(Image.FLIP_LEFT_RIGHT)
    s = height / cut.height
    c = cut.resize((max(1, int(cut.width * s)), int(height)), Image.LANCZOS)
    x = int(cx - c.width / 2)
    y = int((bottom - c.height) if bottom is not None else top)
    pad = 60
    a = np.zeros((c.height + 2 * pad, c.width + 2 * pad), np.uint8)
    a[pad:pad + c.height, pad:pad + c.width] = np.asarray(c.split()[3])
    glow = cv2.GaussianBlur(cv2.dilate(a, np.ones((9, 9), np.uint8)), (0, 0), 22)
    ring = cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * outline + 1, 2 * outline + 1)))
    ring = cv2.GaussianBlur(ring, (0, 0), 1.0)
    layer = Image.new("RGBA", (a.shape[1], a.shape[0]), rim + (0,))
    layer.putalpha(Image.fromarray((glow * 0.85).astype(np.uint8)))
    comp(canvas, layer, x - pad, y - pad)
    white = Image.new("RGBA", layer.size, (255, 255, 255, 0))
    white.putalpha(Image.fromarray(ring))
    comp(canvas, white, x - pad, y - pad)
    comp(canvas, c, x, y)
    return (x, y, x + c.width, y + c.height)


def text_block(canvas, words, box, align="left", accent=GOLD, key=None, max_size=150, min_size=60, boxed=True):
    """Words in up to 3 lines, as big as fit in box. The key line (default: the last) sits in an accent box with dark
    letters - the channel's signature lettering."""
    d = ImageDraw.Draw(canvas)
    x0, y0, x1, y1 = box
    ws = words.upper().split()
    parts = [x.strip() for x in words.upper().replace(". ", ".|").replace("? ", "?|").split("|") if x.strip()]
    if 1 < len(parts) <= 3:  # "ONE LAPTOP. 12 BETS." -> one sentence per line
        f0 = None
        for size in range(max_size + (60 if len(ws) <= 3 else 0), min_size - 1, -4):
            f0 = font(size)
            if (max(d.textlength(x, font=f0) for x in parts) + (40 if boxed else 0) <= x1 - x0
                    and int(size * 1.12) * len(parts) <= y1 - y0):
                return _draw_lines(d, parts, size, box, align, accent, key, boxed, len(ws))
    best = None
    if len(ws) <= 3:  # very short text: one big line if it fits
        for size in range(max_size + 60, 109, -4):
            if d.textlength(" ".join(ws), font=font(size)) + (40 if boxed else 0) <= x1 - x0 \
                    and int(size * 1.12) <= y1 - y0:
                best = (size, [" ".join(ws)])
                break
    for size in range(max_size, min_size - 1, -4):
        if best:
            break
        f = font(size)
        for n in range(1, min(3, len(ws)) + 1):
            # split words into n lines as evenly as possible by width
            lines, cur = [], []
            target = d.textlength(" ".join(ws), font=f) / n
            for w in ws:
                if cur and d.textlength(" ".join(cur + [w]), font=f) > target * 1.15 and len(lines) < n - 1:
                    lines.append(" ".join(cur))
                    cur = []
                cur.append(w)
            lines.append(" ".join(cur))
            lw = max(d.textlength(l, font=f) for l in lines) + (40 if boxed else 0)
            lh = int(size * 1.12)
            if lw <= x1 - x0 and lh * len(lines) <= y1 - y0:
                best = (size, lines)
                break
        if best:
            break
    if not best:
        best = (min_size, [" ".join(ws)])
    size, lines = best
    return _draw_lines(d, lines, size, box, align, accent, key, boxed, len(ws))


def _draw_lines(d, lines, size, box, align, accent, key, boxed, nwords):
    x0, y0, x1, y1 = box
    f = font(size)
    lh = int(size * 1.12)
    y = y0 + ((y1 - y0) - lh * len(lines)) // 2
    k = len(lines) - 1 if key is None else key
    stroke = max(6, size // 11)
    for i, ln in enumerate(lines):
        tw = d.textlength(ln, font=f)
        x = x0 if align == "left" else (x1 - tw if align == "right" else (x0 + x1 - tw) / 2)
        if i == k and boxed and len(lines) > 1 or (i == k and boxed and nwords <= 3):
            bx = (x - 18, y + size * 0.12, x + tw + 18, y + lh * 0.98)
            d.rounded_rectangle((bx[0] + 8, bx[1] + 10, bx[2] + 8, bx[3] + 10), radius=14, fill=INK)
            d.rounded_rectangle(bx, radius=14, fill=accent)
            d.text((x, y - size * 0.06), ln, font=f, fill=INK)
        else:
            d.text((x + 6, y + 8 - size * 0.06), ln, font=f, fill=INK, stroke_width=stroke, stroke_fill=INK)
            d.text((x, y - size * 0.06), ln, font=f, fill=accent if (i == k and not boxed) else (255, 255, 255),
                   stroke_width=stroke, stroke_fill=INK)
        y += lh
    return size


def brand(canvas):
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle([22, 20, 118, 62], radius=10, fill=GOLD)
    f = font(26)
    tw = d.textlength("M&M", font=f)
    d.text((70 - tw / 2, 22), "M&M", font=f, fill=INK)


# ------------------------------------------------------------------ layouts
def build(c, pieces, accent):
    side = c.get("side", "right")
    L = c.get("light")

    def cut(path, **kw):  # every piece is graded into this thumbnail's light
        return cutout(path, **{"light": L, **kw})
    tx = (50, 640) if side == "right" else (640, 1230)  # text area: opposite the character
    cx = 0.72 * W if side == "right" else 0.28 * W
    flip_main = False
    lay = c["layout"]
    if lay == "before_after":
        left = cover(pieces["bg"], dim=0.6, sat=0.5)
        right = cover(pieces["bg2"], dim=0.85, sat=1.1)
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).polygon([(W * 0.56, 0), (W, 0), (W, H), (W * 0.44, H)], fill=255)
        bg = Image.composite(right, left, m)
    else:
        bg = cover(pieces["bg"], dim=0.62 if lay != "face_only" else 0.75)
    if lay in ("face_text_split", "number_hero", "object_hero"):
        bg = shade_side(bg, "left" if side == "right" else "right")
    canvas = vignette(bg).convert("RGBA")
    rim = accent
    if lay == "face_text_split":
        place(canvas, cut(pieces["char"]), H * 1.12, cx, top=H * 0.05, rim=rim, flip=flip_main)
        text_block(canvas, c["words"], (tx[0], 120, tx[1], 600), align="left" if side == "right" else "right",
                   accent=accent)
    elif lay == "face_only":
        place(canvas, cut(pieces["char"]), H * 1.3, W * (0.56 if side == "right" else 0.44), top=H * 0.04,
              rim=rim)
    elif lay == "number_hero":
        place(canvas, cut(pieces["char"]), H * 1.05, W * (0.76 if side == "right" else 0.24), top=H * 0.06,
              rim=rim)
        d = ImageDraw.Draw(canvas)
        num = c["number"]
        size = 420
        while d.textlength(num, font=font(size)) > (tx[1] - tx[0]) and size > 120:
            size -= 10
        f = font(size)
        nw = d.textlength(num, font=f)
        nx = tx[0] if side == "right" else tx[1] - nw
        d.text((nx + 10, 40 + 14), num, font=f, fill=INK, stroke_width=16, stroke_fill=INK)
        d.text((nx, 40), num, font=f, fill=accent, stroke_width=14, stroke_fill=INK)
        text_block(canvas, c.get("label", ""), (tx[0], 40 + int(size * 1.05), tx[1], 690),
                   align="left" if side == "right" else "right", accent=accent, max_size=96, boxed=False, key=-1)
    elif lay == "object_hero":
        obj = cut(pieces["obj"], sat=1.2, light=None)
        ox = W * (0.36 if side == "right" else 0.64)
        place(canvas, obj, H * 0.66, ox, top=H * 0.30, outline=5, rim=(255, 255, 255))
        place(canvas, cut(pieces["char"]), H * 1.0, W * (0.82 if side == "right" else 0.18), top=H * 0.12,
              rim=rim)
        text_block(canvas, c["words"], (tx[0], 70, tx[1] + 40, 230), align="left" if side == "right" else "right",
                   accent=accent, max_size=130)
    elif lay == "two_characters":
        # (lower and to the sides, so the words in the middle never cross a face)
        place(canvas, cut(pieces["char2"]), H * 0.86, W * (0.17 if side == "right" else 0.83), top=H * 0.26,
              rim=(150, 200, 255))
        place(canvas, cut(pieces["char"]), H * 0.9, W * (0.83 if side == "right" else 0.17), top=H * 0.22,
              rim=rim)
        text_block(canvas, c["words"], (W * 0.34, 40, W * 0.66, 330), align="center", accent=accent, max_size=120)
    elif lay == "before_after":
        place(canvas, cut(pieces["before"], sat=0.45, contrast=0.95, light="night_glow"), H * 1.0, W * 0.25, top=H * 0.17,
              rim=(120, 150, 200))
        place(canvas, cut(pieces["after"], light="golden"), H * 1.0, W * 0.75, top=H * 0.17, rim=accent)
        d = ImageDraw.Draw(canvas)
        d.polygon([(W * 0.47, H * 0.42), (W * 0.55, H * 0.5), (W * 0.47, H * 0.58)], fill=accent, outline=INK,
                  width=6)
        lb, la = (c.get("labels") or ["BEFORE", "AFTER"])[:2]
        text_block(canvas, lb, (140, 18, W * 0.47, 118), align="left", accent=(200, 210, 230), max_size=80,
                   boxed=False, key=-1)
        text_block(canvas, la, (W * 0.53, 18, W - 30, 118), align="right", accent=accent, max_size=90, boxed=True)
    brand(canvas)
    return canvas.convert("RGB")


# ------------------------------------------------------------------ checks, similarity, choice
def phone_check(im, c):
    """What a viewer sees on a phone feed (about 246 px wide): returns problems in plain words."""
    small = im.resize((TF["rules"]["phone_width"], int(TF["rules"]["phone_width"] * 9 / 16)), Image.LANCZOS)
    g = np.asarray(small.convert("L")).astype(np.float32)
    probs = []
    if g.std() < 38:
        probs.append("low contrast at phone size")
    if c["layout"] != "face_only" and len(str(c.get("words", "")).split()) > TF["rules"]["max_words"]:
        probs.append("too many words")
    br = np.asarray(im.resize((64, 36)).convert("RGB")).astype(int)
    redwhiteblack = np.mean((br.max(2) < 40) | (br.min(2) > 225) | ((br[..., 0] > 180) & (br[..., 1] < 60)))
    if redwhiteblack > 0.55:
        probs.append("mostly red/white/black - blends into YouTube's own interface")
    return probs


def phash(im):
    g = np.asarray(im.convert("L").resize((32, 32), Image.LANCZOS), np.float32)
    return (cv2.dct(g)[:8, :8] > np.median(cv2.dct(g)[:8, :8])).flatten()


def history():
    p = os.path.join(HIST, "index.json")
    return json.load(open(p)) if os.path.exists(p) else []


def too_close(im, c, slug):
    h = phash(im)
    for prev in [x for x in history() if x["slug"] != slug][-6:]:
        dist = int(np.sum(h != np.array(prev["hash"], bool)))
        if dist < 12 or (prev.get("layout") == c["layout"] and dist < 20):
            return f"looks like the thumbnail of '{prev['slug']}'"
    return None


def remember(slug, im, c):
    os.makedirs(HIST, exist_ok=True)
    hist = [x for x in history() if x["slug"] != slug]
    hist.append({"slug": slug, "layout": c["layout"], "light": c["light"], "hash": phash(im).astype(int).tolist()})
    json.dump(hist, open(os.path.join(HIST, "index.json"), "w"))
    im.resize((320, 180)).save(os.path.join(HIST, f"{slug}.jpg"), quality=80)


def ai_choose(ims, title):
    from studio import ai
    imgs = []
    for im in ims:
        b = io.BytesIO()
        im.resize((480, 270)).save(b, "JPEG", quality=85)
        imgs.append(b.getvalue())
    r = ai.generate(f"You judge YouTube thumbnails for an animated true-story channel. Video title: '{title}'. "
                    f"Here are {len(imgs)} options (numbered from 0), shown at phone size. Score each 1-10 on: one "
                    "clear focal point, the face/emotion reads instantly, words readable, makes you curious without "
                    "lying, stands out in a feed. Return JSON {\"scores\": [..], \"best\": n, \"why\": \"one "
                    "sentence\"}", want_json=True, images=imgs, max_tokens=300)
    return int(r.get("best", 0)) % len(ims), r


def make(slug, pdir, out):
    plan = json.load(open(os.path.join(pdir, "thumbnail.json")))
    os.makedirs(out, exist_ok=True)
    accents = TF["dimensions"]["accent"]
    made = []
    for c in plan["concepts"]:
        pieces = {}
        for it in plan["paint"]:
            if not it["id"].startswith(c["id"] + "_"):
                continue
            key = it["id"].split("_", 1)[1]
            face = None
            if it.get("who") and (plan["chars"].get(it["who"]) or {}).get("face"):
                face = os.path.join(ROOT, "char_bank", plan["chars"][it["who"]]["face"])
            paths = takes(pdir, it["id"], cut=it["kind"] != "bg")
            fixed = c.get("use", {}).get(key)  # a take chosen by hand (owner or review)
            if fixed is not None and paths:
                pieces[key] = paths[int(fixed) % len(paths)]
                continue
            if not paths:
                print(f"[thumb] missing paintings for {it['id']}", flush=True)
                break
            if it["kind"] == "object":
                paths = [p for p in paths if not has_face(p)] or paths
            pieces[key] = best_take(paths, face, f"{c.get('emotion', '')} expression" if face else "") \
                if it["kind"] != "bg" else paths[0]
        else:
            try:
                im = build(c, pieces, tuple(accents.get(c.get("accent"), GOLD)))
            except Exception as e:
                print(f"[thumb] {c['id']} {c['layout']}: {type(e).__name__} {e}", flush=True)
                continue
            probs = phone_check(im, c)
            near = too_close(im, c, slug)
            if near:
                probs.append(near)
            made.append((c, im, probs))
            print(f"[thumb] {c['id']} {c['layout']}: {'; '.join(probs) or 'ok'}", flush=True)
    if not made:
        raise SystemExit("no thumbnail could be built")
    ok = [m for m in made if not any("looks like" in p for p in m[2])] or made
    for i, (c, im, _) in enumerate(made, 1):
        im.save(os.path.join(out, f"thumbnail_{i}.png"))
        im.convert("RGB").save(os.path.join(out, f"thumbnail_{i}.jpg"), quality=92)  # YouTube's 2 MB limit
    try:
        best, judge = ai_choose([m[1] for m in ok], plan["title"])
    except Exception as e:
        best, judge = 0, {"why": f"AI judge unavailable ({type(e).__name__}); first clean option"}
    sbp = os.path.join(ROOT, "episodes", slug, "storyboard.json")
    pick = json.load(open(sbp, encoding="utf-8")).get("thumbnail_pick") if os.path.exists(sbp) else None
    if pick and 1 <= pick <= len(made):  # the owner's choice wins over the AI's
        best, judge = 0, {"why": f"the owner picked option {pick}"}
        ok = [made[pick - 1]]
    c, im, _ = ok[best]
    im.save(os.path.join(out, "thumbnail.png"))
    im.convert("RGB").save(os.path.join(out, "thumbnail.jpg"), quality=92)
    sheet = Image.new("RGB", (640 * len(made), 360))
    for i, (_, m, _) in enumerate(made):
        sheet.paste(m.resize((640, 360)), (640 * i, 0))
    sheet.save(os.path.join(out, "thumbs_sheet.jpg"), quality=88)
    remember(slug, im, c)
    choice = {"slug": slug, "chosen": made.index(ok[best]) + 1, "judge": judge,
              "options": [{"n": i + 1, "layout": m[0]["layout"], "emotion": m[0].get("emotion"),
                           "text": m[0].get("text"), "light": m[0].get("light"), "accent": m[0].get("accent"),
                           "words": m[0].get("words") or m[0].get("number"), "why": m[0].get("why"),
                           "problems": m[2]} for i, m in enumerate(made)]}
    os.makedirs(os.path.join(ROOT, "episodes", slug), exist_ok=True)
    json.dump(choice, open(os.path.join(ROOT, "episodes", slug, "thumb_choice.json"), "w"), indent=1)
    print(f"[thumb] chose {choice['chosen']} ({c['layout']}): {judge.get('why', '')}", flush=True)
    return choice


def adopt(slug, built, out):
    """Take thumbnails already built on the Kaggle GPU: copy them and record the chosen one in the history."""
    import shutil
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(built):
        if f.endswith((".png", ".jpg")):
            shutil.copy(os.path.join(built, f), out)
    choice = json.load(open(os.path.join(built, "thumb_choice.json")))
    json.dump(choice, open(os.path.join(ROOT, "episodes", slug, "thumb_choice.json"), "w"), indent=1)
    o = choice["options"][choice["chosen"] - 1]
    remember(slug, Image.open(os.path.join(out, "thumbnail.png")).convert("RGB"), o)
    return choice


# ------------------------------------------------------------------ cartoon films (engine/cartoon.py)
THUMB_ACT = {"quiet_shock": ("surprised", "worried"), "proud_grin": ("proud", "cross"),
             "worried": ("worried", "worried"), "focused": ("focused", "think"), "doubtful": ("sceptical", "cross"),
             "delighted": ("excited", "celebrate")}


def portrait(design, emotion, facing=1, size=1400):
    """A drawn character from the waist up, on a transparent background (for the thumbnail cut-outs)."""
    import cairocffi as cairo
    from engine import puppet as P
    from engine.cartoon import design_of
    mood, pose = THUMB_ACT.get(emotion, ("happy", "open"))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    ctx = cairo.Context(surf)
    st = P.State(pose=dict(P.POSES[pose]), emotion=mood, facing=facing, legs=False, mouth="C" if mood in (
        "surprised", "excited") else "X")
    st.look = -0.6 * facing
    P.draw(ctx, design_of({"design": design}), size / 2, size * 0.36, size / 520, 0, st)
    surf.flush()
    a = np.frombuffer(surf.get_data(), np.uint8).reshape(size, size, 4)
    rgba = a[:, :, [2, 1, 0, 3]].copy()
    al = rgba[:, :, 3:4].astype(np.float32) / 255  # un-premultiply
    rgba[:, :, :3] = np.where(al > 0, np.clip(rgba[:, :, :3] / np.maximum(al, 1e-3), 0, 255), 0).astype(np.uint8)
    rgba[int(size * 0.36 + 215 * size / 520):] = 0  # cut at the chest: the face is what reads at phone size
    return Image.fromarray(rgba, "RGBA")


def pick_set(sb, words):
    """The film's set that best fits a concept's scene text (else the set used most)."""
    sets = {k: s for k, s in sb["shots"].items() if s.get("set")}
    use = {}
    for b in sb["beats"]:
        if b.get("shots") and b["shots"][0] in sets:
            use[b["shots"][0]] = use.get(b["shots"][0], 0) + len(b.get("lines", []))
    want = set(re.findall(r"[a-z]{4,}", (words or "").lower()))
    return max(sets, key=lambda k: (len(want & set(re.findall(r"[a-z]{4,}", str(sets[k].get("prompt") or "").lower()))),
                                    use.get(k, 0)))


def cast_member(sb, who):
    """A concept's "who" as a character id: the id, or a name ("Tony"), else the person who speaks most (a plan
    naming the narrator or someone not in the film must not stop the thumbnail)."""
    chars = {k: c for k, c in sb["chars"].items() if k != "narr"}
    if who in chars:
        return who
    by_name = {str(c.get("name") or "").lower(): k for k, c in chars.items()}
    if str(who or "").lower() in by_name:
        return by_name[str(who).lower()]
    count = {}
    for l in sb.get("lines", []):
        if l.get("spk") in chars:
            count[l["spk"]] = count.get(l["spk"], 0) + 1
    return max(chars, key=lambda k: count.get(k, 0)) if chars else None


def cartoon_pieces(slug, kdir, pdir):
    """Writes the thumbnail pieces the layouts expect (pdir/thumb/<id>_0.png and _0_cut.png): backgrounds from the
    film's own painted sets, characters drawn fresh with the concept's emotion and pose."""
    sb = json.load(open(os.path.join(ROOT, "episodes", slug, "storyboard.json"), encoding="utf-8"))
    plan = json.load(open(os.path.join(ROOT, "episodes", slug, "thumbnail.json"), encoding="utf-8"))
    pick = json.load(open(os.path.join(ROOT, "episodes", slug, "pick.json")))
    os.makedirs(os.path.join(pdir, "thumb"), exist_ok=True)
    json.dump(plan, open(os.path.join(pdir, "thumbnail.json"), "w"), indent=1)
    concepts = {c["id"]: c for c in plan["concepts"]}
    for it in plan["paint"]:
        cid, key = it["id"].split("_", 1)
        c = concepts[cid]
        if it["kind"] == "bg":
            from engine.cartoon import set_picture
            sid = pick_set(sb, c.get("scene_after") if key == "bg2" else c.get("scene"))
            src = set_picture(kdir, sid, pick.get(sid, {}).get("take", 0))
            if src is None:
                raise SystemExit(f"[thumbnail] no picture of set {sid} in {kdir}")
            Image.open(src).convert("RGB").save(os.path.join(pdir, "thumb", f"{it['id']}_0.png"))
        elif it["kind"] == "char":
            who = cast_member(sb, it.get("who") or c.get("who"))
            emo = {"before": c.get("emotion_before", "worried"), "char2": c.get("emotion2", "doubtful")}.get(
                key, c.get("emotion", "quiet_shock"))
            side = c.get("side", "right")
            facing = -1 if (side == "right") == (key != "char2") else 1
            portrait((sb["chars"].get(who) or {}).get("design"), emo, facing).save(os.path.join(pdir, "thumb", f"{it['id']}_0_cut.png"))
    return pdir


if __name__ == "__main__":
    if len(sys.argv) > 4 and sys.argv[4] == "cartoon":  # thumbnail.py <slug> <kaggle out dir> <out_dir> cartoon
        pdir = cartoon_pieces(sys.argv[1], sys.argv[2], os.path.join(sys.argv[3], "_pieces"))
        print(json.dumps(make(sys.argv[1], pdir, sys.argv[3]), indent=1))
        import shutil
        shutil.rmtree(pdir, ignore_errors=True)
    elif len(sys.argv) > 4 and sys.argv[4] == "adopt":
        print(json.dumps(adopt(sys.argv[1], os.path.join(sys.argv[2], "built"), sys.argv[3]), indent=1))
    else:
        print(json.dumps(make(sys.argv[1], sys.argv[2], sys.argv[3]), indent=1))
