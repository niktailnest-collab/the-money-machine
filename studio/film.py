"""Cut a Money & Machines film from its storyboard, in the locked format (owner-approved Dec 2026).

python studio/film.py <slug> <shots_and_voice_dir> <out_dir> <rhubarb> <face_landmarker.task>

Reads episodes/<slug>/storyboard.json and episodes/<slug>/pick.json (chosen take, crop and face box per shot).
Stills only (no AI motion on people): depth parallax camera moves, light effects, video-call split screens.
Talking close-ups use LivePortrait (LP_DIR) with the head held still: only the mouth and blinks move.
FAST=1 = 960x540 preview. Also writes clean_no_text.mp4 (for the Shorts), timeline.json and the mix.
"""
import json
import math
import os
import subprocess
import sys
import textwrap
import time

import cv2
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, "engine")
sys.path.insert(0, HERE)
from animate import Effects, Shot, grade  # noqa: E402
import ep1  # noqa: E402  (shared helpers: sound, captions, chips, fonts)
from ep1 import (FONT_B, FONT_M, FPS, H, SR, W, ambience, caption_chunks, crop_img,  # noqa: E402
                 draw_chip, font, lip_cues, score, sfx)

sys.path.insert(0, ROOT)
from studio import storyboard as SB  # noqa: E402
from studio import looks  # noqa: E402

XF = 0.5
JAW = float(os.environ.get("JAW", "48"))
CAM = {  # zoom start/end, pan x start/end, pan y start/end
    "push": (1.0, 1.07, 0, 0, 0, 0), "pull": (1.08, 1.0, 0, 0, 0, 0), "panr": (1.04, 1.06, -0.04, 0.04, 0, 0),
    "panl": (1.04, 1.06, 0.04, -0.04, 0, 0), "rise": (1.02, 1.08, 0, 0, 0.03, -0.03), "still": (1.03, 1.05, 0, 0, 0, 0),
}
GAP_IN, GAP_LINE, GAP_OUT = 0.12, 0.16, 0.38  # tight: owner found longer pauses too slow
# filled from the storyboard by use()
LINES, NAME, INNER, LOOK, AMB, EDIT, RECAP, TALK, EXTRA = {}, {}, set(), {}, {}, [], [], {}, {}
CARTOON, SBD = False, None
LABEL = DISCLAIMER = FILM = ""
RECIPE = {}
CALL_NAMES = ("", "")
EPDIR = ""


def use(slug):
    """Load episodes/<slug>/storyboard.json into the tables the cutter uses."""
    global LINES, NAME, INNER, LOOK, AMB, EDIT, RECAP, TALK, EXTRA, LABEL, DISCLAIMER, FILM, CALL_NAMES, EPDIR, RECIPE, WHO
    sb = SB.load(slug)
    problems = SB.check(sb)
    if problems:
        raise SystemExit("storyboard problems:\n" + "\n".join(problems))
    EPDIR = os.path.join(ROOT, "episodes", sb["slug"])
    LINES = {l["id"]: (l["id"], l["spk"], l["text"], l.get("sub"), l["ex"], l["cfg"]) for l in sb["lines"]}
    NAME = {cid: ((c["name"] or "").upper() or None, tuple(c["color"])) for cid, c in sb["chars"].items()}
    INNER = {l["id"] for l in sb["lines"] if l.get("inner")}
    TALK = {l["id"]: l["talk"] for l in sb["lines"] if l.get("talk")}
    EXTRA = {l["id"]: l["face"] for l in sb["lines"] if l.get("face")}
    LOOK = {sid: (s.get("cam", "push"), s.get("fx", ["glow"])) for sid, s in sb["shots"].items()}
    AMB = {sid: s["amb"] for sid, s in sb["shots"].items() if s.get("amb")}
    WHO = {sid: s.get("who") for sid, s in sb["shots"].items()}
    EDIT = []
    for bt in sb["beats"]:
        ex = {k: v for k, v in bt.items() if k not in ("lines", "pause", "shots", "mood")}
        for k in ("chapter", "title"):
            if k in ex:
                ex[k] = tuple(ex[k])
        for k in ("badges", "chips", "sfx"):
            if k in ex:
                ex[k] = [tuple(x) for x in ex[k]]
        EDIT.append((float(bt["pause"]) if "pause" in bt else bt["lines"], bt["shots"], bt["mood"], ex))
    RECAP, LABEL, DISCLAIMER, FILM = sb["recap"], sb["label"], sb["disclaimer"], sb["film"]
    RECIPE = sb.get("recipe", {})
    global CARTOON, SBD
    CARTOON, SBD = sb.get("style") == "cartoon", sb  # drawn characters on painted sets (engine/cartoon.py)
    import animate as _an
    looks.music_style(RECIPE.get("music", "lofi"), ep1, _an)
    named = [c["name"] for cid, c in sb["chars"].items() if c.get("face")]
    CALL_NAMES = tuple((named + ["", ""])[:2])
    return sb


def more_sfx(kind, rng):
    if kind == "ring":  # soft phone call tone
        n = int(1.6 * SR)
        t = np.arange(n) / SR
        env = ((t % 0.8) < 0.45) * np.exp(-(t % 0.8) * 3)
        return (np.sin(2 * np.pi * 784 * t) + np.sin(2 * np.pi * 988 * t)) * env * 0.12
    if kind == "ping":
        n = int(0.5 * SR)
        t = np.arange(n) / SR
        return np.sin(2 * np.pi * 1568 * t) * np.exp(-t * 9) * 0.18
    return sfx(kind, rng)


def blur1d(x, sigma):
    """Gaussian smoothing of a 1-D signal. Wide ones (loudness envelopes) as three running means - the same curve,
    ~100x faster than a 14,000-tap Gaussian kernel (that took 3 minutes per film part, 17 Dec 2026)."""
    if sigma < 60:
        return cv2.GaussianBlur(x.reshape(1, -1).astype(np.float32), (0, 0), sigma).ravel()
    w = max(1, int(round(math.sqrt(12 * sigma * sigma / 3 + 1))))
    y = x.astype(np.float64)
    for _ in range(3):
        c = np.concatenate(([0.0], np.cumsum(np.pad(y, (w // 2, w - 1 - w // 2), mode="edge"))))
        y = (c[w:] - c[:-w]) / w
    return y.astype(np.float32)


def clean_voice(a, level=0.11):
    """Clear, even voices: rumble cut, gentle compression, level match (per line emotion), presence lift."""
    # high-pass 80 Hz: removes rumble that muddies small speakers
    from scipy.signal import butter, sosfilt
    a = sosfilt(butter(2, 80, "highpass", fs=SR, output="sos"), a).astype(np.float32)
    # presence lift: add a little of the 2-5 kHz band (difference of two blurs)
    lo = blur1d(a, SR / (2 * math.pi * 5000))
    lo2 = blur1d(a, SR / (2 * math.pi * 2000))
    a = a + 0.35 * (lo - lo2)
    # gentle compression on a 20 ms loudness envelope
    env = np.sqrt(blur1d(a * a, 0.02 * SR) + 1e-9)
    gain = np.minimum(1.0, (env / 0.08) ** (1 / 2.5 - 1) * 1.0)
    gain = np.where(env > 0.08, gain, 1.0)
    a = a * gain
    # level match: same loudness for every line, measured on voiced parts
    env = np.sqrt(np.maximum(blur1d(a * a, 0.05 * SR), 0))
    voiced = env > env.max() * 0.1
    rms = np.sqrt(np.mean(a[voiced] ** 2)) if voiced.any() else 0.05
    a = a * (level / (rms + 1e-9))
    return np.tanh(a * 1.1) / np.tanh(1.1)  # soft safety limiter


def music_track(sc_beats, total, kdir, fade=1.5, level=0.22):
    """The film's own music (ACE-Step tracks from the Kaggle job, kdir/music/<mood>.wav): each run of beats plays
    its mood's track, continuing where that track left off last time, with crossfades between moods.
    None if the job made no music (the cutter then uses its simple built-in score)."""
    d = os.path.join(kdir, "music")
    if not os.path.isdir(d) or not any(f.endswith(".wav") for f in os.listdir(d)):
        return None
    tracks = {}

    def track(m):
        if m not in tracks:
            p = os.path.join(d, f"{m}.wav")
            if not os.path.exists(p):
                alt = {"title": "lift", "climb": "build", "grind": "build", "outro": "intro"}.get(m, "build")
                p = os.path.join(d, f"{alt}.wav")
            if not os.path.exists(p):
                p = os.path.join(d, sorted(f for f in os.listdir(d) if f.endswith(".wav"))[0])
            a, sr = sf.read(p, dtype="float32")
            a = a if a.ndim == 2 else np.stack([a, a], 1)
            if sr != SR:
                from math import gcd
                from scipy.signal import resample_poly
                g = gcd(SR, sr)
                a = resample_poly(a, SR // g, sr // g, axis=0).astype(np.float32)
            a *= level / (np.sqrt(np.mean(a ** 2)) + 1e-9)
            tracks[m] = [a, 0]
        return tracks[m]
    N = int(total * SR)
    out = np.zeros((N, 2), np.float32)
    runs = []
    for b in sc_beats:
        if runs and runs[-1][0] == b["mood"]:
            runs[-1][2] = b["t1"]
        else:
            runs.append([b["mood"], b["t0"], b["t1"]])
    f = int(fade * SR)
    for i, (m, t0, t1) in enumerate(runs):
        s = max(0, int(t0 * SR) - (f if i else 0))
        e = min(N, int(t1 * SR) + f)
        a, pos = track(m)
        idx = (pos + np.arange(e - s)) % len(a)  # loops the track if a mood lasts longer than it
        seg = a[idx].copy()
        ramp = np.minimum(1, np.minimum(np.arange(e - s), np.arange(e - s)[::-1]) / max(1, f))[:, None]
        out[s:e] += seg * ramp
        tracks[m][1] = (pos + e - s - f) % len(a)
    return out


TRIM = {}
QC = {}  # voice QC from the Kaggle job (word timings per line)


def load_voices(kdir, variants=None):
    out = {}
    for lid in LINES:
        v = (variants or {}).get(LINES[lid][1], "")
        p = os.path.join(EPDIR, "voice_fix", f"{lid}{v}.wav")  # hand-fixed takes win
        if not os.path.exists(p):
            p = os.path.join(kdir, "voice", f"{lid}{v}.wav")
        a, sr = sf.read(p if os.path.exists(p) else os.path.join(kdir, "voice", f"{lid}.wav"), dtype="float32")
        a = np.asarray(a, np.float32).reshape(-1)
        idx = np.where(np.abs(a) > 0.012)[0]
        TRIM[lid] = max(0, idx[0] - int(0.03 * sr)) / sr  # seconds cut from the start (for word timings)
        a = a[max(0, idx[0] - int(0.03 * sr)): idx[-1] + int(0.12 * sr)]
        if sr != SR:  # proper band-limited resampling (linear interpolation dulled the voices' top end)
            from math import gcd
            from scipy.signal import resample_poly
            g = gcd(SR, sr)
            a = resample_poly(a, SR // g, sr // g).astype(np.float32)
        level = 0.11
        if lid in INNER:
            level *= 0.63  # thoughts sit quieter than speech (about -4 dB)
        elif LINES[lid][4] >= 0.8:
            level *= 1.15  # big emotional lines a little louder (+1.2 dB): keeps the film from sounding flat
        out[lid] = clean_voice(a, level)
    return out


def build_timeline(voices):
    beats, t = [], 0.5
    for lines, shots, mood, ex in EDIT:
        b = {"lines": [], "shots": shots, "mood": mood, "ex": ex, "t0": t}
        if isinstance(lines, float):
            t += lines
        else:
            t += GAP_IN + (1.5 if "chapter" in ex else 0.0)
            for lid in lines:
                d = len(voices[lid]) / SR
                b["lines"].append((lid, t, t + d))
                t += d + GAP_LINE
            t += GAP_OUT - GAP_LINE
        b["t1"] = t
        beats.append(b)
    return beats, t


MAX_SRC_W = int(1.35 * 1920)  # pictures are kept at most this wide while cutting (the 2x upscaled ones are 2688:
# 95 of those in float32 plus talking frames filled the runner's 16 GB and killed the cut - 17 Dec 2026)


def fit(path, tmp, name):
    """A copy of the picture no wider than MAX_SRC_W (still sharper than the 1920 output with camera moves)."""
    if not path or not os.path.exists(path):
        return path
    im = Image.open(path)
    if im.width <= MAX_SRC_W:
        return path
    out = os.path.join(tmp, f"fit_{name}")
    im.resize((MAX_SRC_W, round(im.height * MAX_SRC_W / im.width)), Image.LANCZOS).save(out)
    return out


def pack(frame):
    """Talking frames are kept as JPEG bytes (about 15x smaller in memory) and unpacked when drawn."""
    return cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 95])[1]


def unpack(blob):
    return cv2.imdecode(blob, cv2.IMREAD_UNCHANGED)


class Still:
    def __init__(self, sid, kdir, pick, tmp):
        # nothing is read until the picture is needed: a part of the film only prepares its own pictures, and the
        # picture is loaded only while it is on screen (all ~95 at once in float32 filled 16 GB, 17 Dec 2026)
        self._args = (sid, kdir, pick, tmp)
        self._files = None
        cam, fx = LOOK.get(sid, ("still", ["glow"]))
        self._spec = {"cam": CAM[cam], "fx": fx}
        self._shot = None
        self.sid = sid
        self.talk = []  # (start time, frames)

    def _prepare(self):
        if self._files is None:
            sid, kdir, pick, tmp = self._args
            p = pick.get(sid, {})
            take = str(p.get("take", 0))
            src = os.path.join(EPDIR, "extra") if take == "x" else os.path.join(kdir, "shots")
            name = "s5b_x" if take == "x" else p.get("src", f"{sid}_{take}")
            img = crop_img(os.path.join(src, f"{name}.png"), p.get("crop"), tmp, f"{sid}.png")
            dep = crop_img(os.path.join(src, f"{name}_depth.png"), p.get("crop"), tmp, f"{sid}_d.png")
            w0 = Image.open(img).width if img and os.path.exists(img) else 1
            img, dep = fit(img, tmp, f"{sid}.png"), fit(dep, tmp, f"{sid}_d.png")
            scale = (Image.open(img).width / w0) if img and os.path.exists(img) else 1.0  # (face boxes)
            self._files = (img, dep, scale)
        return self._files

    @property
    def path(self):
        return self._prepare()[0]

    @property
    def scale(self):
        return self._prepare()[2]

    @property
    def shot(self):
        if self._shot is None:
            img, dep, _ = self._prepare()
            self._shot = Shot(self._spec, img, dep, W, H)
            self.base = self._shot.img
        return self._shot

    def release(self):
        self._shot = self.base = None

    def render(self, u, t):
        sh = self.shot  # (loads the picture if it isn't in memory)
        sh.img = self.base
        for f0, frs in self.talk:
            if f0 <= t < f0 + len(frs) / FPS:
                fr = unpack(frs[int((t - f0) * FPS)])
                self.shot.img = cv2.resize(fr, (self.shot.cw, self.shot.ch),
                                           interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255
        return self.shot.frame(u, t, W, H)


class Panel:
    """One side of a video call: a talking-face close-up cropped around the face."""

    def __init__(self, sid, kdir, pick, tmp):
        p = pick.get(sid, {})
        self.path = os.path.join(kdir, "shots", f"{sid}_{p.get('take', 0)}.png")
        self.img = np.asarray(Image.open(self.path).convert("RGB")).astype(np.float32) / 255
        self.face = p.get("face")
        self.talk = []

    def frame(self, t, pw, ph):
        img = self.img
        for f0, frs in self.talk:
            if f0 <= t < f0 + len(frs) / FPS:
                img = unpack(frs[int((t - f0) * FPS)]).astype(np.float32) / 255
        h, w = img.shape[:2]
        ch = h
        cw = int(ch * pw / ph)
        cx = (self.face[0] + self.face[2] / 2) if self.face else w / 2
        x0 = int(min(max(cx - cw / 2, 0), w - cw))
        return cv2.resize(img[:, x0:x0 + cw], (pw, ph), interpolation=cv2.INTER_AREA)


class Media:
    """Official material from the maker's press kit (screenshot, logo or demo clip; episodes/<slug>/media/), shown
    as a framed screen over a blurred copy of itself, with a slow push-in and the source credit (studio/press_kit.py
    only lets in files whose published terms allow media use)."""

    def __init__(self, name):
        meta = {m["file"]: m for m in json.load(open(os.path.join(EPDIR, "media", "media.json")))["items"]}
        self.m = meta.get(name, {"file": name, "credit": ""})
        self.path = os.path.join(EPDIR, "media", name)
        self.video = name.lower().endswith((".mp4", ".webm", ".mov"))
        self.cap = cv2.VideoCapture(self.path) if self.video else None
        self.vfps = (self.cap.get(cv2.CAP_PROP_FPS) or 30) if self.video else 30
        self.vlen = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT) or 1) if self.video else 1
        self.last, self.last_i = None, -1
        self.still = None if self.video else np.asarray(Image.open(self.path).convert("RGB"))

    def source(self, t0):
        if not self.video:
            return self.still
        i = int(t0 * self.vfps) % max(1, self.vlen)
        if i != self.last_i + 1:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, fr = self.cap.read()
        if ok:
            self.last, self.last_i = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB), i
        return self.last if self.last is not None else np.zeros((H, W, 3), np.uint8)

    def render(self, u, t_local):
        src = self.source(t_local)
        h, w = src.shape[:2]
        bg = cv2.resize(src, (W, H), interpolation=cv2.INTER_AREA)
        bg = cv2.GaussianBlur(bg, (0, 0), H * 0.03).astype(np.float32) / 255 * 0.35
        s = min(W * 0.84 / w, H * 0.80 / h) * (1 + 0.04 * u)  # slow push-in
        fw, fh = int(w * s), int(h * s)
        fg = cv2.resize(src, (fw, fh), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        x0, y0 = (W - fw) // 2, (H - fh) // 2
        sh = np.zeros((H, W), np.float32)
        sh[y0 + 14:y0 + fh + 14, x0 + 10:x0 + fw + 10] = 0.6
        sh = cv2.GaussianBlur(sh, (0, 0), 18)[..., None]
        img = bg * (1 - sh)
        img[y0:y0 + fh, x0:x0 + fw] = fg
        if self.m.get("credit"):
            pil = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
            dr = ImageDraw.Draw(pil, "RGBA")
            f = font(FONT_M, H * 0.02)
            txt = self.m["credit"]
            tw = dr.textlength(txt, font=f)
            dr.rounded_rectangle([W - tw - H * 0.05, H * 0.86, W - H * 0.02, H * 0.9], radius=int(H * 0.01),
                                 fill=(0, 0, 0, 150))
            dr.text((W - tw - H * 0.035, H * 0.865), txt, font=f, fill=(235, 235, 235))
            img = np.asarray(pil).astype(np.float32) / 255
        return img


def rounded_mask(pw, ph, r):
    m = Image.new("L", (pw, ph), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, pw - 1, ph - 1], radius=r, fill=255)
    return (np.asarray(m).astype(np.float32) / 255)[..., None]


def call_frame(left, right, speaking, t, u, bg):
    """Split-screen video call: two rounded panels, the speaker lit and slightly larger."""
    out = bg.copy()
    pw0, ph0 = int(W * 0.445), int(H * 0.60)
    for side, panel in (("L", left), ("R", right)):
        s = 1.035 if speaking == side else 1.0
        pw, ph = int(pw0 * s), int(ph0 * s)
        img = panel.frame(t, pw, ph)
        if speaking and speaking != side:
            img = img * 0.82
        cx = W * (0.27 if side == "L" else 0.73)
        x0, y0 = int(cx - pw / 2), int(H * 0.47 - ph / 2)
        m = rounded_mask(pw, ph, int(H * 0.03))
        if speaking == side:  # warm outline
            gl = int(H * 0.006)
            mo = rounded_mask(pw + 2 * gl, ph + 2 * gl, int(H * 0.03) + gl)
            reg = out[y0 - gl:y0 + ph + gl, x0 - gl:x0 + pw + gl]
            reg[:] = reg * (1 - mo) + np.array([1.0, 0.78, 0.45], np.float32) * mo
        reg = out[y0:y0 + ph, x0:x0 + pw]
        reg[:] = reg * (1 - m) + img * m
    return out


SHEET_CITIES = ["Chiang Mai", "Bangkok", "Canggu, Bali", "Lisbon", "Berlin", "Ho Chi Minh City", "Medellin",
                "Tallinn", "Prague"]


def sheet_frame(u, t):
    """The crowdsourced spreadsheet (illustration): rows fill in by themselves as strangers add cities."""
    img = Image.new("RGB", (W, H), (14, 18, 28))
    d = ImageDraw.Draw(img, "RGBA")
    x0, y0, x1 = W * 0.14, H * 0.12, W * 0.86
    d.rounded_rectangle([x0, y0, x1, H * 0.76], radius=int(H * 0.02), fill=(248, 248, 244))
    d.rectangle([x0, y0 + H * 0.02, x1, y0 + H * 0.08], fill=(52, 168, 83))
    d.rounded_rectangle([x0, y0, x1, y0 + H * 0.04], radius=int(H * 0.02), fill=(52, 168, 83))
    f = font(FONT_B, H * 0.028)
    fm = font(FONT_M, H * 0.024)
    d.text((x0 + H * 0.03, y0 + H * 0.022), "Best cities to live and work remotely  ·  anyone can edit", font=f,
           fill=(255, 255, 255))
    cols = [x0 + H * 0.03, x0 + (x1 - x0) * 0.42, x0 + (x1 - x0) * 0.62, x0 + (x1 - x0) * 0.8]
    yh = y0 + H * 0.1
    for c, name in zip(cols, ["City", "Internet", "Cost", "Safety"]):
        d.text((c, yh), name, font=f, fill=(60, 64, 72))
    d.line([x0, yh + H * 0.045, x1, yh + H * 0.045], fill=(200, 200, 200), width=2)
    rng = np.random.default_rng(7)
    shown = 2 + int(min(1.0, u * 1.25) * (len(SHEET_CITIES) - 2))
    for i, city in enumerate(SHEET_CITIES[:shown]):
        y = yh + H * 0.06 + i * H * 0.047
        fresh = i == shown - 1 and shown > 2
        if fresh:
            d.rectangle([x0 + 4, y - H * 0.006, x1 - 4, y + H * 0.04], fill=(255, 236, 160, 200))
        d.text((cols[0], y), city, font=fm, fill=(30, 30, 36))
        net, cost, safe = rng.integers(1, 5), rng.integers(1, 4), rng.integers(2, 5)
        for k in range(4):
            d.rectangle([cols[1] + k * H * 0.022, y + H * 0.008, cols[1] + k * H * 0.022 + H * 0.016,
                         y + H * 0.03], fill=(52, 168, 83) if k < net else (220, 220, 220))
        d.text((cols[2], y), "$" * int(cost), font=fm, fill=(60, 60, 70))
        for k in range(int(safe)):
            cx = cols[3] + k * H * 0.024 + H * 0.008
            d.ellipse([cx - H * 0.008, y + H * 0.011, cx + H * 0.008, y + H * 0.027], fill=(240, 170, 40))
        if fresh:
            d.text((x1 - H * 0.2, y), "new edit", font=font(FONT_M, H * 0.02), fill=(120, 120, 130))
    d.text((x0, H * 0.77), "Illustration of his public Google Sheet", font=font(FONT_M, H * 0.02),
           fill=(150, 150, 160))
    return np.asarray(img).astype(np.float32) / 255


def draw_badge(img, text, alpha, k):
    """Small tool badge, top right, stacked."""
    d = ImageDraw.Draw(img, "RGBA")
    f = font(FONT_B, H * 0.026)
    tw = d.textlength(text, font=f)
    bw, bh = tw + H * 0.05, H * 0.055
    x = W * 0.95 - bw
    y = H * 0.12 + k * (bh + H * 0.012)
    d.rounded_rectangle([x, y, x + bw, y + bh], radius=int(bh / 2), fill=(250, 246, 238, int(235 * alpha)))
    d.ellipse([x + H * 0.016, y + bh / 2 - H * 0.007, x + H * 0.03, y + bh / 2 + H * 0.007],
              fill=(240, 150, 40, int(255 * alpha)))
    d.text((x + H * 0.037, y + H * 0.011), text, font=f, fill=(30, 28, 34, int(255 * alpha)))


def draw_chapter(img, num, title, alpha):
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 0, W, H], fill=(6, 7, 12, int(150 * alpha)))
    f1 = font(FONT_B, H * 0.032)
    f2 = font(FONT_B, H * 0.09)
    top = f"CHAPTER {num}" if num else ""
    if top:
        tw = d.textlength(top, font=f1)
        d.text(((W - tw) / 2, H * 0.36), top, font=f1, fill=(255, 196, 120, int(255 * alpha)))
    tw = d.textlength(title, font=f2)
    d.text(((W - tw) / 2, H * 0.42), title, font=f2, fill=(255, 245, 230, int(255 * alpha)))
    lw = min(tw, W * 0.3)
    d.line([(W - lw) / 2, H * 0.56, (W + lw) / 2, H * 0.56], fill=(255, 196, 120, int(200 * alpha)), width=3)


def draw_recap(img, n_items, alpha):
    d = ImageDraw.Draw(img, "RGBA")
    f = font(FONT_B, H * 0.032)
    x, y = W * 0.06, H * 0.2
    d.rounded_rectangle([x - H * 0.03, y - H * 0.03, x + W * 0.36, y + H * 0.075 * len(RECAP) + H * 0.01],
                        radius=int(H * 0.02), fill=(8, 10, 16, int(170 * alpha)))
    for i, item in enumerate(RECAP[:n_items]):
        yy = y + i * H * 0.075
        c = (120, 220, 140, int(255 * alpha))
        d.line([(x, yy + H * 0.022), (x + H * 0.012, yy + H * 0.036), (x + H * 0.034, yy + H * 0.008)], fill=c,
               width=max(2, int(H * 0.006)), joint="curve")
        d.text((x + H * 0.05, yy), item, font=f, fill=(250, 244, 232, int(255 * alpha)))


def end_card():
    img = Image.new("RGB", (W, H), (6, 7, 11))
    d = ImageDraw.Draw(img)
    f = font(FONT_B, H * 0.075)
    t = "MONEY & MACHINES"
    d.text(((W - d.textlength(t, font=f)) / 2, H * 0.28), t, font=f, fill=(255, 226, 180))
    f2 = font(FONT_M, H * 0.034)
    q = "Who should we follow next?  Tell us in the comments."
    d.text(((W - d.textlength(q, font=f2)) / 2, H * 0.41), q, font=f2, fill=(235, 225, 210))
    fs = font(FONT_M, H * 0.022)
    for i, ln in enumerate(textwrap.wrap(DISCLAIMER, 92)):
        d.text(((W - d.textlength(ln, font=fs)) / 2, H * 0.56 + i * H * 0.037), ln, font=fs, fill=(165, 165, 172))
    return np.asarray(img).astype(np.float32) / 255


def main(slug, kdir, out_dir, rhubarb, face_model):
    use(slug)
    t_start = time.time()
    os.makedirs(out_dir, exist_ok=True)
    tmp = os.path.join(out_dir, "_tmp")
    os.makedirs(tmp, exist_ok=True)
    pick = json.load(open(os.path.join(EPDIR, "pick.json")))
    voices = load_voices(kdir, pick.get("voices"))
    global QC
    qp = os.path.join(kdir, "voice", "qc.json")
    QC = json.load(open(qp)) if os.path.exists(qp) else {}
    beats, total = build_timeline(voices)
    print(f"[film] {len(beats)} beats, {total:.1f}s", flush=True)

    director = None
    if CARTOON:
        from engine.cartoon import Director, rough_cues

        from engine.cartoon import set_picture  # (the picked take, else any take of it rather than a black hole)
        set_paths = {sid: set_picture(kdir, sid, pick.get(sid, {}).get("take", 0))
                     for sid, s in SBD["shots"].items() if s.get("set")}
        set_paths = {k: v for k, v in set_paths.items() if v}
        director = Director(SBD, [], set_paths, {})
    clips = []  # [t0, t1, kind, obj, beat index]
    for bi, b in enumerate(beats):
        n = len(b["shots"])
        scene_change = bi == 0 or any(k in b["ex"] for k in ("caption", "bigtitle")) or \
            b["shots"][0].startswith("call:") != beats[bi - 1]["shots"][-1].startswith("call:") or \
            b["shots"][0] == "end" or b["lines"] and LINES[b["lines"][0][0]][1] == "narr"
        # several shots in a beat cut on line starts (nearest to an even split), so a cut never lands mid-sentence
        cuts = [b["t0"]]
        starts = [vs for _, vs, _ in b["lines"][1:]] if b["lines"] else []
        for j in range(1, n):
            want = b["t0"] + (b["t1"] - b["t0"]) * j / n
            free = [s for s in starts if s > cuts[-1] + 0.8]
            cuts.append(min(free, key=lambda s: abs(s - want)) if free else max(cuts[-1] + 0.01, want))
        cuts.append(b["t1"])
        for j, sid in enumerate(b["shots"]):
            a, e = cuts[j], cuts[j + 1]
            lead = 0.6 if (j == 0 and scene_change) else 0.12  # soft fade between scenes, quick cut inside one
            if sid.startswith("call:"):
                ls, rs = sid[5:].split("|")
                obj = (Panel(ls, kdir, pick, tmp), Panel(rs, kdir, pick, tmp))
                bgimg = np.asarray(Image.open(obj[0].path).convert("RGB").resize((W, H)).filter(
                    ImageFilter.GaussianBlur(H * 0.03))).astype(np.float32) / 255 * 0.35
                clips.append([a, e, "call", (obj, bgimg), bi, lead])
            elif sid == "sheet":
                clips.append([a, e, "sheet", None, bi, lead])
            elif sid.startswith("media:"):
                clips.append([a, e, "media", Media(sid[6:]), bi, lead])
            elif sid == "end":
                clips.append([a, e, "end", end_card(), bi, lead])
            elif director is not None and SBD["shots"].get(sid, {}).get("set"):
                scene = director.add({"t0": b["t0"], "t1": b["t1"], "shots": [sid], "lines": b["lines"],
                                      "scene": b["ex"].get("scene")})
                if scene is not None:
                    clips.append([b["t0"], b["t1"], "cartoon", scene, bi, 0.25 if scene_change or j == 0 else 0.12])  # (short: a long dissolve of drawn people ghosts)
                break  # one scene per beat: the camera cuts inside it
            else:
                clips.append([a, e, "still", Still(sid, kdir, pick, tmp), bi, lead])

    # parts (PART="i/N"): N machines each render one stretch of the film at the same time (cut at beat starts), and
    # PART="assemble" joins them and adds the sound. A failed or retried part never redoes the others.
    part = os.environ.get("PART", "")
    nf = int(total * FPS)
    fi0, fi1 = 0, nf
    if part and part != "assemble":
        i, n = (int(x) for x in part.split("/"))
        starts = [round(b["t0"] * FPS) for b in beats] + [nf]
        edge = lambda k: 0 if k == 0 else nf if k == n else min(starts, key=lambda s: abs(s - nf * k / n))
        fi0, fi1 = edge(i), edge(i + 1)
        print(f"[film] part {part}: frames {fi0}-{fi1} of {nf}", flush=True)
    elif part == "assemble":
        fi0 = fi1 = 0
    t_lo, t_hi = fi0 / FPS - 0.5, fi1 / FPS + 0.5

    if director is not None and fi1 > fi0:  # mouth shapes for every line spoken on screen in this part
        for b in beats:
            for lid, vs, ve in b["lines"]:
                if ve < t_lo or vs > t_hi or LINES[lid][1] == "narr":
                    continue
                cues = lip_cues(voices[lid], LINES[lid][2], rhubarb, tmp, lid) if rhubarb and \
                    os.path.exists(rhubarb) else []
                director.cues[lid] = cues or rough_cues((ve - vs), seed=len(lid) + sum(map(ord, lid)))
        print(f"[film] cartoon: {len(director.scenes)} scenes, {len(director.cues)} lines with mouth shapes",
              flush=True)

    # talking faces: mouth + blinks only, head held still
    if os.environ.get("LP_DIR") and fi1 > fi0 and director is None:
        from lp_talk import Talker, controls
        talker = Talker(face_model)
        for bi, b in enumerate(beats):
            for lid, vs, ve in b["lines"]:
                if ve < t_lo or vs > t_hi:
                    continue  # (another part draws this line)
                who = TALK.get(lid)
                mid = (vs + ve) / 2
                if not who:  # no talk shot named: animate the speaker if their own shot is on screen at that moment
                    vis = next((c for c in clips if c[4] == bi and c[2] == "still" and c[0] <= mid < c[1]), None)
                    if vis and WHO.get(vis[3].sid) and WHO.get(vis[3].sid) == LINES[lid][1]:
                        who = vis[3].sid
                    else:
                        continue
                if who in ("L", "R"):
                    call = next((c for c in clips if c[4] == bi and c[2] == "call"), None)
                    if not call:
                        continue
                    target = call[3][0][0 if who == "L" else 1]
                    img_path, box = target.path, target.face
                else:
                    target = next((c[3] for c in clips if c[4] == bi and c[2] == "still" and c[3].sid == who), None)
                    if target is None:  # the named shot isn't in this beat: skip, never crash the render
                        print(f"[film] {lid}: talk shot {who} not in its beat", flush=True)
                        continue
                    img_path, box = target.path, pick.get(who, {}).get("face")
                    if box and getattr(target, "scale", 1.0) != 1.0:  # the picture was made smaller for the cut
                        box = [round(x * target.scale) for x in box]
                img = np.asarray(Image.open(img_path).convert("RGB"))
                if not talker.prepare(img, tuple(box) if box else None):
                    print(f"[film] no face for {lid}", flush=True)
                    continue
                cues = lip_cues(voices[lid], LINES[lid][2], rhubarb, tmp, lid)
                f0 = vs - 0.15
                frs, cache = [], {}
                ex = EXTRA.get(lid, {})
                for j in range(int((ve - f0 + 0.3) * FPS)):
                    tt = f0 + j / FPS
                    cc = controls(tt, vs, ve, cues, "speak", ex, seed=bi)
                    # head held still; only a few mouth/blink shapes exist, so draw each once and reuse it
                    mq = round(min(cc["mouth"], 1.0) * 5) / 5
                    bq = round(cc["blink"] * 2) / 2
                    key = (mq, bq)
                    if key not in cache:
                        cache[key] = pack(talker.frame(mouth=mq, blink=bq, brow=ex.get("brow", 0.0) + 0.3 * mq,
                                                       smile=ex.get("smile", 0.0), jaw=mq * JAW))  # source size
                    frs.append(cache[key])
                target.talk.append((f0, frs))
                print(f"[film] talking {lid}: {len(frs)} frames, {len(cache)} drawn ({time.time() - t_start:.0f}s)",
                      flush=True)

    fxe = Effects(W, H)
    yy, xx = np.mgrid[0:H, 0:W]
    dd = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    vig = (1 - 0.35 * np.clip(dd - 0.45, 0, 1) ** 1.4)[..., None].astype(np.float32)
    rng = np.random.default_rng(2)
    grains = [rng.normal(0, 0.009, (H, W, 1)).astype(np.float32) for _ in range(6)]
    bar = int(H * 0.045)  # thin cinema bars (9% hid 18% of the picture and cut off heads)
    f_sub = font(FONT_M, H * 0.040)  # Poppins: readable on bright skies and screens (Lora italic wasn't)
    f_tag = font(FONT_B, H * 0.028)
    f_cap = font(FONT_M, H * 0.026)
    f_lab = font(FONT_M, H * 0.019)
    f_title = font(FONT_B, H * 0.07)
    f_big = font(FONT_B, H * 0.12)
    f_name = font(FONT_B, H * 0.024)
    subs = []
    for b in beats:
        for lid, vs, ve in b["lines"]:
            spk = LINES[lid][1]
            wt = [max(0.0, w[0] - TRIM.get(lid, 0)) for w in QC.get(lid, {}).get("words", [])]
            for s, e, tx in caption_chunks(LINES[lid][3] or LINES[lid][2], vs, ve + 0.25, wt or None):
                subs.append((s, e, tx, spk, lid in INNER))
    silent = os.path.join(tmp, "silent.mp4")
    clean = os.path.join(out_dir, "clean_no_text.mp4")
    parts_dir = os.path.join(out_dir, "parts")
    if part and part != "assemble":
        os.makedirs(parts_dir, exist_ok=True)
        k = part.split("/")[0]
        silent, clean = os.path.join(parts_dir, f"silent_{k}.mp4"), os.path.join(parts_dir, f"clean_{k}.mp4")
    ff = ffc = None
    if part != "assemble":
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                               "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                               "-crf", "17", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
        ffc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                                "-crf", "20", "-pix_fmt", "yuv420p", clean], stdin=subprocess.PIPE)
    zero_w = np.zeros((H, W, 1), np.float32)
    zero_d = np.zeros((H, W), np.float32)
    for fi in range(fi0, fi1):
        t = fi / FPS
        layers = []
        for a, e, kind, obj, bi, lead in clips:
            if not (a - lead <= t < e):
                continue
            u = (t - a) / (e - a)
            if kind == "still":
                img, warm, depth = obj.render(u, t)
                img = fxe.apply(img, warm, depth, t, obj.shot.spec["fx"])
            elif kind == "call":
                (left, right), bgimg = obj
                spk = None
                for lid, vs, ve in beats[bi]["lines"]:
                    if vs - 0.1 <= t < ve + 0.2 and TALK.get(lid) in ("L", "R"):
                        spk = TALK[lid]
                img = call_frame(left, right, spk, t, u, bgimg)
                img = fxe.apply(img, zero_w, zero_d, t, ["dust"])
                pil = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
                dr = ImageDraw.Draw(pil, "RGBA")
                for side, nm in zip(("L", "R"), CALL_NAMES):
                    cx = W * (0.27 if side == "L" else 0.73)
                    x, y = cx - W * 0.445 / 2 + H * 0.02, H * 0.47 + H * 0.30 - H * 0.06
                    tw = dr.textlength(nm, font=f_name)
                    dr.rounded_rectangle([x, y, x + tw + H * 0.03, y + H * 0.042], radius=int(H * 0.012),
                                         fill=(0, 0, 0, 140))
                    dr.text((x + H * 0.015, y + H * 0.006), nm, font=f_name, fill=(245, 240, 230))
                img = np.asarray(pil).astype(np.float32) / 255
            elif kind == "cartoon":
                img = director.frame(t, scene=obj, size=(W, H)).astype(np.float32) / 255  # (FAST: 960x540)
            elif kind == "sheet":
                img = sheet_frame(u, t)
            elif kind == "media":
                img = obj.render(u, t - a)
            else:
                img = obj
            w = 1.0 if not layers else min(1.0, max(0.0, (t - (a - lead)) / lead))
            layers.append((img, w))
        if fi % FPS == 0 and director is not None:
            director.release(t)
        if fi % FPS == 0:  # once a second: free pictures whose time on screen is over
            for a, e, kind, obj, bi, lead in clips:
                if kind == "still" and e + 1 < t and obj._shot is not None:
                    obj.release()
        if not layers:
            layers = [(np.zeros((H, W, 3), np.float32), 1.0)]
        frame = layers[0][0]
        for img, w in layers[1:]:
            frame = frame * (1 - w) + img * w
        frame = grade(frame, vig, grains[fi % 6] * (0.3 if director is not None else 1.0))
        frame = looks.palette(frame, RECIPE.get("palette"))
        frame = frame * max(min(1.0, t / 0.6, (total - t) / 1.5), 0)
        frame[:bar] = 0
        frame[H - bar:] = 0
        out = Image.fromarray((np.clip(frame, 0, 1) * 255).astype(np.uint8))
        ffc.stdin.write(out.tobytes())  # clean picture, no text: used to build Shorts
        d = ImageDraw.Draw(out, "RGBA")
        bi = next((i for i, b in enumerate(beats) if b["t0"] <= t < b["t1"]), len(beats) - 1)
        b, ex = beats[bi], beats[bi]["ex"]
        bt = t - b["t0"]
        if t < 8:
            al = min(1, t / 0.6, max(0, (8 - t) / 0.8))
            d.text((W * 0.03, bar * 0.32), LABEL, font=f_lab, fill=(200, 200, 205, int(220 * al)))
        if "caption" in ex:
            al = min(1, bt / 0.5, max(0, (3.4 - bt) / 0.5))
            if al > 0:
                d.text((W * 0.06, bar + H * 0.04), ex["caption"].upper(), font=f_cap,
                       fill=(255, 236, 205, int(235 * al)))
        if "bigtitle" in ex:
            al = min(1, bt / 0.5, max(0, (b["t1"] - t) / 0.5))
            txt = ex["bigtitle"]
            tw = d.textlength(txt, font=f_big)
            d.text(((W - tw) / 2 + 4, H * 0.40 + 5), txt, font=f_big, fill=(0, 0, 0, int(140 * al)))
            d.text(((W - tw) / 2, H * 0.40), txt, font=f_big, fill=(255, 232, 196, int(255 * al)))
        if "title" in ex:
            txt, at = ex["title"]
            ts = b["t0"] + (b["t1"] - b["t0"]) * at
            al = min(1, max(0, (t - ts) / 0.4))
            if al > 0:
                tw = d.textlength(txt, font=f_title)
                x0, y0 = (W - tw) / 2, H * 0.43
                px, py = H * 0.045, H * 0.03
                d.rectangle([x0 - px + 8, y0 - py + 10, x0 + tw + px + 8, y0 + H * 0.085 + py + 10],
                            fill=(30, 15, 5, int(90 * al)))
                d.rectangle([x0 - px, y0 - py, x0 + tw + px, y0 + H * 0.085 + py], fill=(244, 234, 214, int(245 * al)))
                d.text((x0, y0), txt, font=f_title, fill=(92, 52, 28, int(255 * al)))
        for k, (txt, at, sub) in enumerate(ex.get("chips", [])):
            ts = b["t0"] + (b["t1"] - b["t0"]) * at
            if t >= ts:
                al = min(1, (t - ts) / 0.35, max(0, (b["t1"] - t) / 0.35))
                draw_chip(out, txt, sub, al, bar + H * (0.11 + 0.12 * k))
        for k, (txt, at) in enumerate(ex.get("badges", [])):
            ts = b["t0"] + (b["t1"] - b["t0"]) * at
            if t >= ts:
                draw_badge(out, txt, min(1, (t - ts) / 0.3, max(0, (b["t1"] - t) / 0.3)), k)
        if ex.get("recap"):
            span = b["t1"] - b["t0"]
            n_items = sum(1 for i in range(len(RECAP)) if bt > span * (0.08 + 0.8 * i / len(RECAP)))
            if n_items:
                draw_recap(out, n_items, min(1, max(0, (b["t1"] - t) / 0.4)))
        if "chapter" in ex and bt < 1.9:
            num, ttl = ex["chapter"]
            al = min(1, bt / 0.3, max(0, (1.9 - bt) / 0.35))
            style = RECIPE.get("chapter_style", "numbered_cards")
            if style == "date_stamps":
                looks.draw_datestamp(out, font, FONT_B, FONT_M, ex.get("caption") or ttl, ttl if ex.get("caption") else "",
                                     al, W, H)
            elif style == "progress_meter" and ex.get("meter"):
                looks.draw_meter(out, font, FONT_B, FONT_M, ex["meter"][0], ex["meter"][1], bt / 1.4, al, W, H)
            else:
                draw_chapter(out, num, ttl, al)
        if ex.get("chat"):
            looks.draw_chat(out, font, FONT_M, ex["chat"], t, b["t0"], b["t1"], W, H,
                            {k: (v[0] or k).title() for k, v in NAME.items()})
        d = ImageDraw.Draw(out, "RGBA")
        for s, e, tx, spk, inner in subs:
            if s <= t < e:
                tag, col = NAME[spk]
                ytxt = H - bar - int(H * 0.075)
                lw = d.textlength(tx, font=f_sub)
                if tag:
                    tag = tag + (" (thinking)" if inner else "")
                    tagw = d.textlength(tag, font=f_tag)
                    ty = ytxt - H * 0.058  # the speaker's name on a pill in their colour: who talks, at a glance
                    d.rounded_rectangle([(W - tagw) / 2 - H * 0.014, ty - H * 0.004, (W + tagw) / 2 + H * 0.014,
                                         ty + H * 0.038], radius=H * 0.019, fill=col + (235,))
                    d.text(((W - tagw) / 2, ty), tag, font=f_tag, fill=(20, 16, 14))
                pad = H * 0.012  # soft backing plate: white text stays readable on any picture
                d.rounded_rectangle([(W - lw) / 2 - pad * 2, ytxt - pad * 0.6, (W + lw) / 2 + pad * 2,
                                     ytxt + H * 0.040 + pad * 1.4], radius=pad * 1.5, fill=(10, 10, 16, 120))
                d.text(((W - lw) / 2, ytxt), tx, font=f_sub, fill=(255, 255, 255) if not inner else (215, 220, 235),
                       stroke_width=2, stroke_fill=(10, 10, 16))
        ff.stdin.write(out.convert("RGB").tobytes())
        if fi % 240 == 0:
            print(f"[film] frame {fi}/{nf} ({time.time() - t_start:.0f}s)", flush=True)
    if ff:
        ff.stdin.close()
        ffc.stdin.close()
        if ff.wait() or ffc.wait():
            raise SystemExit("[film] the video encoder failed")
    if part and part != "assemble":
        print(f"[film] part {part} done in {time.time() - t_start:.0f}s", flush=True)
        return
    if part == "assemble":  # join the parts in order (same encoder settings: copied, not re-encoded)
        n = len([x for x in os.listdir(parts_dir) if x.startswith("silent_")])
        for kind, dest in (("silent", os.path.join(tmp, "silent.mp4")), ("clean", clean)):
            lst = os.path.join(tmp, f"{kind}_parts.txt")
            with open(lst, "w") as fh:
                for k in range(n):
                    fh.write(f"file '{os.path.abspath(os.path.join(parts_dir, f'{kind}_{k}.mp4'))}'\n")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                            "-c", "copy", dest], check=True)
        silent = os.path.join(tmp, "silent.mp4")
        got = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                    "csv=p=0", silent], capture_output=True, text=True).stdout or 0)
        if abs(got - nf / FPS) > 1.0:
            raise SystemExit(f"[film] the joined parts are {got:.1f}s, the film is {nf / FPS:.1f}s")

    # sound: voices, mood score ducked under speech, ambience, effects
    N = int(total * SR)
    mix = np.zeros((N, 2), np.float32)
    duck = np.full(N, 0.34, np.float32)
    for b in beats:
        for lid, vs, ve in b["lines"]:
            a = voices[lid]
            s = int(vs * SR)
            e = min(N, s + len(a))
            mix[s:e, 0] += a[: e - s] * 0.9  # every voice centred and equally loud
            mix[s:e, 1] += a[: e - s] * 0.9
            duck[max(0, s - SR // 4): min(N, e + SR // 4)] = 0.12
    k = SR // 3  # moving average via a running sum (the direct convolution took minutes on long films)
    c = np.concatenate([[0.0], np.cumsum(duck, dtype=np.float64)])
    lo = np.clip(np.arange(N) - k // 2, 0, N)
    hi = np.clip(np.arange(N) + k - k // 2, 0, N)
    duck = ((c[hi] - c[lo]) / np.maximum(1, hi - lo)).astype(np.float32)
    sc_beats = [{"mood": "lift" if b["mood"] == "title" else b["mood"], "t0": b["t0"], "t1": b["t1"]} for b in beats]
    mus = music_track(sc_beats, total, kdir)
    if mus is None:
        print("[film] no music from the Kaggle job: using the built-in score", flush=True)
        mus = score(sc_beats, total)
    mix += mus[:N] * duck[:, None]
    srng = np.random.default_rng(9)
    for b in beats:
        s, e = int(b["t0"] * SR), min(N, int(b["t1"] * SR))
        first = b["shots"][0].replace("call:", "").split("|")[0]
        if first != "end":
            amb = ambience(AMB.get(first, "room"), e - s, srng)
            fade = np.minimum(1, np.minimum(np.arange(e - s), np.arange(e - s)[::-1]) / (0.4 * SR))
            mix[s:e, 0] += amb * fade
            mix[s:e, 1] += np.roll(amb, 240) * fade
        for kind, at in b["ex"].get("sfx", []):
            fxs = more_sfx(kind, srng)
            st = max(0, int((b["t0"] + at) * SR)) if at >= 0 else max(0, int((b["t1"] + at) * SR))
            en = min(N, st + len(fxs))
            mix[st:en] += fxs[: en - st, None]
    if director is not None:  # drawn films: a sound for every graphic that pops in (whoosh, chime, click...)
        for at, kind in director.events():
            try:
                from engine import style
                fxs = more_sfx(kind, srng) * style.of(sb)["sfx_level"]
            except Exception:
                continue
            st = max(0, int(at * SR))
            en = min(N, st + len(fxs))
            if en > st:
                mix[st:en] += fxs[: en - st, None]
    wav = os.path.join(tmp, "mix.wav")
    sf.write(wav, np.clip(mix, -0.98, 0.98), SR)
    final = os.path.join(out_dir, FILM + ("_preview" if os.environ.get("FAST") == "1" else "") + ".mp4")
    # two-pass loudness (measure, then apply linearly): -14 LUFS without squashing the film's dynamics
    norm = "loudnorm=I=-14:TP=-1.5:LRA=11"
    try:
        m = subprocess.run(["ffmpeg", "-hide_banner", "-i", wav, "-af", norm + ":print_format=json", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
        j = json.loads(m[m.rindex("{"):m.rindex("}") + 1])
        norm += (f":measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}"
                 f":measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    except Exception as e:
        print(f"[film] loudness measure failed ({type(e).__name__}); single pass", flush=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-af", norm, "-ar", "48000",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", final],
                   check=True)  # picture copied as is (it was already encoded once)
    json.dump([dict({k: v for k, v in b.items() if k != "ex"},
                    **({"scene": b["ex"]["scene"]} if isinstance(b["ex"].get("scene"), dict) else {})) for b in beats],
              open(os.path.join(out_dir, "timeline.json"), "w"), indent=1)
    print(f"[film] done: {final} ({total:.1f}s) in {time.time() - t_start:.0f}s", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:6])
