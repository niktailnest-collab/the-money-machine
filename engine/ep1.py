"""Cut Money & Machines Ep 1 "One Laptop".

python ep1.py <kaggle_out_dir> <out_dir> <rhubarb> <face_landmarker.task> [narr_male|narr_female] [kokoro.onnx voices.bin]

Reads the paintings, depth maps, motion clips and voices made by kaggle/ep1/run.py, and the
choices in story_test/ep1_pick.json (which painting / motion take per shot, crops, face boxes).
Talking close-ups use LivePortrait when LP_DIR is set. FAST=1 renders a quick 960x540 preview.
"""
import importlib.util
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
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from animate import Effects, Shot, grade, pad, piano  # noqa: E402

# the first episode's line data (the helpers in this file are generic and used by the whole studio)
_spec = importlib.util.spec_from_file_location("ep1data", os.path.join(ROOT, "archive", "kaggle", "ep1", "run.py"))
D = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(D)
LINES = {l[0]: l for l in D.LINES}

FAST = os.environ.get("FAST") == "1"
W, H = (960, 540) if FAST else (1920, 1080)
FPS, SR = 24, 48000
FONT_SUB = os.path.join(HERE, "assets", "Lora-Italic-Variable.ttf")
FONT_B = os.path.join(ROOT, "assets", "fonts", "Poppins-Bold.ttf")
FONT_M = os.path.join(ROOT, "assets", "fonts", "Poppins-Medium.ttf")

# camera per shot: (zoom start, zoom end, pan x start, end, pan y start, end) and effects
LOOK = {
    "s1a": ((1.0, 1.10, 0, 0, 0.02, -0.02), ["rain", "glow", "flicker"]),
    "s1b": ((1.0, 1.06, 0, 0, 0, 0), ["glow", "flicker"]),
    "s2a": ((1.0, 1.10, -0.05, 0.05, 0, 0), ["dust", "glow"]),
    "s2b": ((1.08, 1.0, 0.04, -0.04, 0, 0), ["dust", "glow"]),
    "s2c": ((1.0, 1.12, 0, 0, 0.02, -0.02), ["dust", "glow", "flicker"]),
    "s2d": ((1.0, 1.06, 0, 0, 0, 0), ["dust", "glow", "flicker"]),
    "s2e": ((1.02, 1.07, 0, 0, 0, 0), ["glow"]),
    "s2f": ((1.0, 1.05, 0, 0, 0, 0), ["glow", "dust"]),
    "s3a": ((1.0, 1.05, 0, 0, 0, 0), ["glow"]),
    "s3b": ((1.0, 1.05, 0, 0, 0, 0), ["glow", "dust"]),
    "s3c": ((1.0, 1.06, 0, 0, 0, 0), ["glow"]),
    "s4a": ((1.0, 1.08, 0, 0, 0, 0), ["glow", "dust"]),
    "s4b": ((1.0, 1.06, 0, 0, 0, 0), ["glow"]),
    "s4c": ((1.0, 1.05, 0, 0, 0, 0), ["glow", "flicker"]),
    "s4d": ((1.12, 1.0, 0, 0, 0, 0), ["glow", "flicker"]),
    "s4e": ((1.02, 1.07, 0, 0, 0, 0), ["glow"]),
    "s4f": ((1.0, 1.05, 0, 0, 0, 0), ["rain", "glow"]),
    "s5a": ((1.0, 1.12, 0, 0, 0, 0), ["glow"]),
    "s5b": ((1.1, 1.0, 0, 0, 0, 0), ["glow", "flicker"]),
    "s5c": ((1.02, 1.07, 0, 0, 0, 0), ["glow"]),
    "s5d": ((1.0, 1.05, 0, 0, 0, 0), ["glow", "dust"]),
    "s6a": ((1.0, 1.05, 0, 0, 0, 0), ["glow", "flicker"]),
    "s6b": ((1.0, 1.05, 0, 0, 0, 0), ["glow"]),
    "s6c": ((1.0, 1.05, 0, 0, 0, 0), ["glow"]),
    "s7a": ((1.0, 1.10, 0.03, -0.03, 0, 0), ["dust", "glow", "flicker"]),
    "s7b": ((1.0, 1.05, 0, 0, 0, 0), ["glow"]),
    "s7c": ((1.0, 1.06, 0, 0, 0, 0), ["glow", "dust"]),
}
AMB = {"s1a": "rain", "s1b": "rain", "s2a": "rain", "s4f": "rain", "s2f": "crowd", "s3a": "crowd",
       "s6c": "waves", "s7b": "waves", "s7c": "waves"}
TALK = {"p01": ("s2e", {"brow": 0.3, "smile": 0.15}), "p02": ("s4e", {"smile": 0.3, "brow": 0.2}),
        "p03": ("s5c", {"smile": 0.55})}

# the edit: line, shots, music mood, extras (cut = hard cut in, chips/caption/title overlays, sfx)
EDIT = [
    ("n01", ["s1a"], "intro", {"label": True}),
    ("n02", ["s1b"], "intro", {"sfx": [("chime", 0.4)]}),
    (1.1, ["black"], "silence", {"cut": True}),
    ("n03", ["s2a"], "low", {"sfx": [("whoosh", -0.3), ("paper", 0.1)]}),
    ("n04", ["s2b"], "low", {"sfx": [("paper", 0.0)]}),
    ("n05", ["s2c"], "low", {"sfx": [("paper", 0.0)]}),
    ("n06", ["s2d"], "lift", {"caption": "March 2014", "title": ("12 STARTUPS IN 12 MONTHS", 0.42),
                              "sfx": [("paper", 0.0), ("pop", "title")]}),
    ("p01", ["s2e"], "lift", {"sfx": [("whoosh", -0.3)]}),
    ("n07", ["s2f"], "lift", {}),
    ("n08", ["s3a", "s3b"], "hype", {"chips": [("#1 on Product Hunt", 0.72, None)]}),
    ("n09", ["s3c"], "hype", {"chips": [("Nomad List  ·  Remote OK", 0.25, None)]}),
    ("n10", ["s4a"], "build", {"caption": "2022", "sfx": [("whoosh", -0.3)]}),
    ("n11", ["s4b"], "build", {}),
    ("n12", ["s4c"], "hype", {"chips": [("~$150K in week one", 0.3, "his estimate")],
                              "sfx": [("boom", 0.5), ("boom", 2.1), ("boom", 3.6)]}),
    ("n13", ["s4d"], "tension", {"cut": True, "sfx": [("boom", 0.0)]}),
    ("p02", ["s4e"], "tension", {}),
    ("n14", ["s4f"], "grind", {}),
    ("n15", ["s5a"], "grind", {"sfx": [("click", 1.2), ("click", 2.4)]}),
    ("n16", ["s5b"], "grind", {"sfx": [("glitch", 0.8)]}),
    ("p03", ["s5c"], "grind", {}),
    ("n17", ["s5d"], "lift", {}),
    ("n18", ["s6a"], "climb", {"caption": "February 2023", "chips": [("~$5.4K / month · week one", 0.55,
                                                                       "self-reported")]}),
    ("n19", ["s6b"], "climb", {"caption": "August 2024", "chips": [("$100K+ / month", 0.5, "self-reported")]}),
    ("n20", ["s6c"], "climb", {"chips": [("$150K / month · 87% margin", 0.35, "self-reported")]}),
    ("p04", ["post"], "climb", {"sfx": [("pop", 0.1)]}),
    ("n21", ["s7a"], "outro", {"sfx": [("whoosh", -0.3), ("paper", 0.1)]}),
    ("n22", ["s7b"], "outro", {}),
    ("n23", ["s7c"], "outro", {}),
    ("n24", ["end"], "outro", {}),
]
GAP = {"n02": 0.2, "n03": 0.7, "n05": 0.9, "n12": 0.5, "p04": 0.9, "n21": 0.7, "n23": 0.9, "n24": 2.6}
XF = 0.5
JAW = float(os.environ.get("JAW", "48"))  # mouth-open strength for anime faces
LABEL = "Dramatised retelling  ·  Pieter Levels' lines are his own public words  ·  the voice is not his"
DISCLAIMER = ("Dramatised retelling. Pieter Levels' lines are his own public words (sources in description). "
              "The voice is not his. Revenue figures are self-reported. Not financial advice.")


# ------------------------------------------------------------------ voices
def load_voices(kdir, narr_set, tmp, kokoro):
    out = {}
    kk = None
    for lid, spk, text, _sub, _ex, _cfg in D.LINES:
        p = os.path.join(kdir, "voice", f"{narr_set if spk == 'narr' else 'pieter'}_{lid}.wav")
        if os.path.exists(p):
            a, sr = sf.read(p, dtype="float32")
        else:  # fallback
            if kk is None:
                from kokoro_onnx import Kokoro
                kk = Kokoro(*kokoro)
            v = {"narr": "am_puck" if narr_set == "narr_male" else "af_bella", "pieter": "am_michael"}[spk]
            a, sr = kk.create(text, voice=v, speed=1.0, lang="en-us")
            print(f"[ep1] {lid}: Kokoro fallback", flush=True)
        a = np.asarray(a, np.float32).reshape(-1)
        idx = np.where(np.abs(a) > 0.012)[0]
        a = a[max(0, idx[0] - int(0.03 * sr)): idx[-1] + int(0.12 * sr)]
        if sr != SR:
            a = np.interp(np.arange(int(len(a) * SR / sr)) * sr / SR, np.arange(len(a)), a).astype(np.float32)
        a *= 0.9 / (np.abs(a).max() + 1e-6)
        out[lid] = a
    return out


def lip_cues(a, text, rhubarb, tmp, lid):
    wav = os.path.join(tmp, f"{lid}.wav")
    sf.write(wav, a, SR)
    open(wav + ".txt", "w").write(text)
    r = subprocess.run([rhubarb, "-f", "json", "-d", wav + ".txt", "-r", "phonetic", wav],
                       capture_output=True, text=True)
    return json.loads(r.stdout)["mouthCues"] if r.returncode == 0 else []


# ------------------------------------------------------------------ timeline
def build_timeline(voices):
    beats, t = [], 0.6
    for lid, shots, mood, ex in EDIT:
        if isinstance(lid, float):
            dur, vs, ve = lid, None, None
        else:
            vs = t + 0.15
            ve = vs + len(voices[lid]) / SR
            dur = ve - t + GAP.get(lid, 0.55)
        beats.append({"line": lid if isinstance(lid, str) else None, "shots": shots, "mood": mood, "ex": ex,
                      "t0": t, "t1": t + dur, "vs": vs, "ve": ve})
        t += dur
    return beats, t


# ------------------------------------------------------------------ pictures
def read_video(path, size, box=None):
    cap, frs = cv2.VideoCapture(path), []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        f = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
        if box:
            h, w = f.shape[:2]
            f = f[int(box[1] * h):int(box[3] * h), int(box[0] * w):int(box[2] * w)]
        frs.append(np.ascontiguousarray(f))  # uint8 at source size; resized when drawn (memory)
    return frs


def crop_img(path, box, tmp, name):
    if not box:
        return path
    im = Image.open(path)
    w, h = im.size
    p = os.path.join(tmp, name)
    im.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h))).save(p)
    return p


class Clip:
    """One shot on screen: painting with depth parallax, a motion clip, or a talking face."""

    def __init__(self, sid, kdir, pick, tmp, dur):
        self.sid, self.dur = sid, dur
        p = pick.get(sid, {})
        take = p.get("take", "a")
        box = p.get("crop")
        src = os.path.join(HERE, "ep1_extra") if take == "x" else os.path.join(kdir, "shots")
        img = crop_img(os.path.join(src, f"{sid}_{take}.png"), box, tmp, f"{sid}.png")
        dep = crop_img(os.path.join(src, f"{sid}_{take}_depth.png"), box, tmp, f"{sid}_d.png")
        cam, fx = LOOK[sid]
        self.shot = Shot({"cam": cam, "fx": fx}, img, dep, W, H)
        self.still = self.shot.img
        self.frames = None
        m = p.get("motion", "m1")
        mp4 = os.path.join(kdir, "shots", f"{sid}_{m}.mp4") if m else None
        if mp4 and os.path.exists(mp4) and take == "a":
            self.frames = read_video(mp4, (self.shot.cw, self.shot.ch), box)
            a, b = p.get("trim", (0, 1))
            n = len(self.frames)
            self.frames = self.frames[int(a * n): max(int(a * n) + 2, int(b * n))]
        self.talk = None

    def render(self, u, t, tl):
        """u = 0..1 through the shot, tl = seconds since the shot started."""
        sh = self.shot
        if self.talk is not None:
            f0, frs = self.talk
            sh.img = frs[min(max(int((t - f0) * FPS), 0), len(frs) - 1)]
        elif self.frames:
            n = len(self.frames)
            speed = min(1.0, max(0.62, (n / FPS) / max(self.dur, 0.1) * 1.08))  # then holds the last frame
            pos = min(tl * FPS * speed, n - 1.001)
            i = int(pos)
            a = pos - i
            size = (sh.cw, sh.ch)
            f0 = cv2.resize(self.frames[i], size, interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255
            if a > 0.05:
                f1 = cv2.resize(self.frames[min(i + 1, n - 1)], size, interpolation=cv2.INTER_CUBIC)
                f0 = f0 * (1 - a) + f1.astype(np.float32) / 255 * a
            sh.img = f0
            z = 1.0 + 0.04 * (0.5 - 0.5 * math.cos(math.pi * min(max(u, 0), 1)))
            img = sh.img
            ch, cw = img.shape[:2]
            ww, hh = int(W * 1.18 / z), int(H * 1.18 / z)
            x0, y0 = (cw - ww) // 2, (ch - hh) // 2
            out = cv2.resize(img[y0:y0 + hh, x0:x0 + ww], (W, H), interpolation=cv2.INTER_AREA)
            x0, y0 = (sh.cw - W) // 2, (sh.ch - H) // 2
            return out, sh.warm[y0:y0 + H, x0:x0 + W], sh.depth[y0:y0 + H, x0:x0 + W]
        else:
            sh.img = self.still
        return sh.frame(u, t, W, H)


def font(path, size):
    return ImageFont.truetype(path, int(size))


def draw_chip(img, text, sub, alpha, y):
    d = ImageDraw.Draw(img, "RGBA")
    f = font(FONT_B, H * 0.042)
    fs = font(FONT_M, H * 0.022)
    tw = d.textlength(text, font=f)
    sw = d.textlength(sub, font=fs) if sub else 0
    bw = max(tw, sw) + H * 0.07
    bh = H * (0.095 if sub else 0.072)
    x = W * 0.06
    a = int(255 * alpha)
    d.rounded_rectangle([x, y, x + bw, y + bh], radius=int(H * 0.02), fill=(12, 14, 22, int(170 * alpha)),
                        outline=(255, 214, 150, int(200 * alpha)), width=max(1, int(H * 0.002)))
    d.text((x + H * 0.035, y + H * 0.012), text, font=f, fill=(255, 236, 205, a))
    if sub:
        d.text((x + H * 0.035, y + H * 0.06), sub, font=fs, fill=(210, 200, 185, int(a * 0.85)))


def post_card(bg):
    """The quoted post, drawn as a plain card (no platform logo)."""
    img = Image.fromarray((np.clip(bg, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(H * 0.018))
    img = Image.blend(img, Image.new("RGB", img.size, (8, 10, 16)), 0.45)
    d = ImageDraw.Draw(img, "RGBA")
    cw, ch = W * 0.56, H * 0.30
    x, y = (W - cw) / 2, (H - ch) / 2
    d.rounded_rectangle([x, y, x + cw, y + ch], radius=int(H * 0.03), fill=(250, 248, 244, 245))
    d.ellipse([x + H * 0.04, y + H * 0.04, x + H * 0.11, y + H * 0.11], fill=(230, 190, 120, 255))
    d.text((x + H * 0.13, y + H * 0.045), "Pieter Levels", font=font(FONT_B, H * 0.03), fill=(20, 20, 25))
    d.text((x + H * 0.13, y + H * 0.08), "@levelsio", font=font(FONT_M, H * 0.022), fill=(110, 110, 120))
    d.text((x + H * 0.045, y + H * 0.15), "Employees: 1 = just me on my laptop", font=font(FONT_M, H * 0.04),
           fill=(15, 15, 20))
    d.text((x + H * 0.045, y + ch - H * 0.05), "Quoted from his public post on X", font=font(FONT_M, H * 0.018),
           fill=(130, 130, 140))
    return np.asarray(img).astype(np.float32) / 255


def end_card():
    img = Image.new("RGB", (W, H), (6, 7, 11))
    d = ImageDraw.Draw(img)
    f = font(FONT_B, H * 0.075)
    t = "MONEY & MACHINES"
    d.text(((W - d.textlength(t, font=f)) / 2, H * 0.30), t, font=f, fill=(255, 226, 180))
    fs = font(FONT_M, H * 0.024)
    lines = textwrap.wrap(DISCLAIMER, 78)
    for i, ln in enumerate(lines):
        d.text(((W - d.textlength(ln, font=fs)) / 2, H * 0.52 + i * H * 0.04), ln, font=fs, fill=(170, 170, 178))
    return np.asarray(img).astype(np.float32) / 255


def caption_chunks(text, vs, ve, times=None):
    """Split a line into short caption chunks. Timed by the real spoken words when `times` is given (start of each
    spoken word, seconds from vs), else by word count."""
    words = text.split()
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= 9 or (len(cur) >= 4 and w[-1] in ".,:!?;") or w.endswith("..."):
            chunks.append(cur)
            cur = []
    if cur:
        if chunks and len(cur) <= 2:
            chunks[-1] += cur
        else:
            chunks.append(cur)
    n = sum(len(c) for c in chunks)
    out, t = [], vs
    if times and len(times) >= 2:
        # chunk k starts when the same share of the spoken words has been said (subtitle and spoken words differ:
        # "$1,000" is said as "one thousand dollars"), so pauses in the voice move the captions too
        done = 0
        for k, c in enumerate(chunks):
            f0 = done / n
            done += len(c)
            s = vs + times[min(len(times) - 1, int(f0 * len(times)))] if k else vs
            e = vs + times[min(len(times) - 1, int(done / n * len(times)))] if done < n else ve
            out.append((s, max(e, s + 0.4), " ".join(c)))
        return out
    for c in chunks:
        d = (ve - vs) * len(c) / n
        out.append((t, t + d, " ".join(c)))
        t += d
    return out


# ------------------------------------------------------------------ sound
def kick():
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    f = 45 + 85 * np.exp(-t * 18)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7) * 0.9


def hat(rng):
    n = int(0.06 * SR)
    x = np.diff(rng.normal(0, 1, n + 1))
    return x * np.exp(-np.arange(n) / (0.01 * SR)) * 0.12


def score(beats, total):
    """Original score that follows the story's mood, bar by bar (100 bpm)."""
    rng = np.random.default_rng(4)
    out = np.zeros((int((total + 6) * SR), 2))
    PROG = {
        "minor": [[45, 57, 60, 64], [41, 53, 57, 60], [48, 55, 60, 64], [43, 55, 59, 62]],
        "major": [[48, 55, 64, 67], [43, 55, 62, 67], [45, 57, 64, 69], [41, 53, 65, 69]],
        "dark": [[40, 52, 55, 59], [41, 53, 56, 60], [40, 52, 55, 59], [38, 50, 53, 57]],
    }
    MOOD = {  # progression, piano pattern (None = no piano), drums, pad level
        "intro": ("minor", [0, 2], None, 0.7), "low": ("minor", [0, 2, 3, 2], None, 0.8),
        "lift": ("minor", [0, 2, 3, 1, 2, 3], "half", 0.8), "hype": ("major", [0, 2, 3, 1, 2, 3, 1, 2], "full", 0.9),
        "build": ("minor", [0, 2, 3, 1, 2, 3, 1, 2], "half", 0.8), "tension": ("dark", None, None, 1.0),
        "grind": ("minor", [0, 3, 2, 3], None, 0.7), "climb": ("major", [0, 2, 3, 1, 2, 3, 1, 2], "full", 0.9),
        "outro": ("major", [0, 2, 3, 2], None, 0.8), "silence": (None, None, None, 0),
    }
    bar, beat = 2.4, 0.6
    mood_at = lambda tt: next((b["mood"] for b in beats if b["t0"] <= tt < b["t1"]), "outro")  # noqa: E731
    t, k = 0.0, 0
    while t < total:
        prog, pat, drums, lvl = MOOD[mood_at(t + 0.05)]
        if prog is None:
            t += 0.3
            continue
        ch = PROG[prog][k % 4]
        s = int(t * SR)
        p = pad(ch, bar + 1.2) * lvl
        out[s:s + len(p)] += p[:, None]
        if pat:
            step = bar / len(pat)
            for j, idx in enumerate(pat):
                pn = piano(ch[idx] + 12, 2.2, 0.4 + 0.12 * rng.random())
                st = int((t + j * step) * SR)
                pan = 0.3 + 0.4 * rng.random()
                e = min(len(out), st + len(pn))
                out[st:e, 0] += pn[: e - st] * (1 - pan)
                out[st:e, 1] += pn[: e - st] * pan
        if prog == "dark":
            n = int(bar * SR)
            tt = np.arange(n) / SR
            dr = np.sin(2 * np.pi * 55 * tt) * 0.18 + np.sin(2 * np.pi * 82.4 * tt + np.sin(tt * 3)) * 0.08
            out[s:s + n] += dr[:, None]
        if drums:
            kk = kick()
            hits = [0, 1, 2, 3] if drums == "full" else [0, 2]
            for b in hits:
                st = int((t + b * beat) * SR)
                out[st:st + len(kk)] += kk[:, None] * 0.55
            if drums == "full":
                for b in range(8):
                    st = int((t + b * beat / 2 + beat / 4) * SR)
                    hh = hat(rng)
                    out[st:st + len(hh), 1] += hh
                    out[st:st + len(hh), 0] += hh * 0.6
            b = piano(ch[0] - 12, bar, 0.55)
            out[s:s + len(b)] += b[:, None] * 0.7
        t += bar
        k += 1
    out = out[: int(total * SR)]
    fo = int(3 * SR)
    out[-fo:] *= np.linspace(1, 0, fo)[:, None]
    return out / (np.abs(out).max() + 1e-9)


_LIB = {}


def library_clip(kind, rng):
    """A real CC0 recording from assets/sfx/<kind>/ (studio/sound_library.py), or None."""
    d = os.path.join(os.path.dirname(HERE), "assets", "sfx", kind)
    if kind not in _LIB:
        files = sorted(f for f in os.listdir(d) if f.endswith(".wav")) if os.path.isdir(d) else []
        _LIB[kind] = files
    if not _LIB[kind]:
        return None
    import soundfile as _sf
    a, sr = _sf.read(os.path.join(d, _LIB[kind][int(rng.integers(len(_LIB[kind])))]), dtype="float32")
    a = a.reshape(-1) if a.ndim == 1 else a.mean(axis=1)
    if sr != SR:
        from math import gcd
        from scipy.signal import resample_poly
        g = gcd(SR, sr)
        a = resample_poly(a, SR // g, sr // g).astype(np.float32)
    return a


def loop_to(a, n, fade=None):
    """Loop a recording to n samples with crossfades (no clicks at the joins)."""
    fade = fade or min(len(a) // 4, SR)
    if len(a) >= n:
        return a[:n]
    out = np.zeros(n, np.float32)
    ramp = np.linspace(0, 1, fade, dtype=np.float32)
    pos = 0
    while pos < n:
        seg = a.copy()
        if pos:
            seg[:fade] *= ramp
        seg[-fade:] *= ramp[::-1]
        e = min(n, pos + len(seg))
        out[pos:e] += seg[:e - pos]
        pos += len(seg) - fade
    return out


AMB_LEVEL = {"room": 0.35, "rain": 0.6, "crowd": 0.5, "city": 0.45, "night": 0.45, "waves": 0.55}


def ambience(kind, n, rng):
    rec = library_clip(kind, rng)
    if rec is not None and len(rec) > SR:  # a real place sounds like a real place
        start = int(rng.integers(max(1, len(rec) // 2)))
        return loop_to(np.roll(rec, -start), n) * AMB_LEVEL.get(kind, 0.4)
    noise = rng.normal(0, 1, n).astype(np.float32)
    tt = np.arange(n) / SR
    if kind == "rain":
        x = cv2.GaussianBlur(noise.reshape(1, -1), (0, 0), 1.2).ravel()
        return x * 0.09
    if kind == "waves":
        x = cv2.GaussianBlur(noise.reshape(1, -1), (0, 0), 6).ravel()
        return x * (0.35 + 0.65 * (0.5 + 0.5 * np.sin(2 * np.pi * tt / 6.5)) ** 2) * 0.12
    if kind == "crowd":
        x = cv2.GaussianBlur(noise.reshape(1, -1), (0, 0), 3).ravel()
        return x * (0.6 + 0.4 * np.sin(2 * np.pi * tt * 0.7)) * 0.07
    return cv2.GaussianBlur(noise.reshape(1, -1), (0, 0), 10).ravel() * 0.05


def sfx(kind, rng):
    rec = library_clip(kind, rng)
    if rec is not None:
        rec = rec[: int(3 * SR)]
        return rec * np.minimum(1, (len(rec) - np.arange(len(rec))) / (0.05 * SR)) * 0.6
    if kind == "chime":
        n = int(1.2 * SR)
        t = np.arange(n) / SR
        a = np.sin(2 * np.pi * 1318.5 * t) * np.exp(-t * 4)
        b = np.sin(2 * np.pi * 1760 * t) * np.exp(-np.maximum(t - 0.12, 0) * 4) * (t > 0.12)
        return (a + b) * 0.25
    if kind == "whoosh":
        n = int(0.8 * SR)
        x = cv2.GaussianBlur(rng.normal(0, 1, n).astype(np.float32).reshape(1, -1), (0, 0), 4).ravel()
        return x * np.sin(np.linspace(0, np.pi, n)) ** 2 * 0.9
    if kind == "paper":
        n = int(0.5 * SR)
        out = np.zeros(n)
        for _ in range(9):
            st = rng.integers(0, n - 2600)
            ln = rng.integers(800, 2500)
            out[st:st + ln] += np.diff(rng.normal(0, 1, ln + 1)) * np.hanning(ln)
        return out / (np.abs(out).max() + 1e-9) * 0.3
    if kind == "boom":
        n = int(1.4 * SR)
        t = np.arange(n) / SR
        x = cv2.GaussianBlur(rng.normal(0, 1, n).astype(np.float32).reshape(1, -1), (0, 0), 30).ravel()
        return (x * 3 + np.sin(2 * np.pi * 50 * t)) * np.exp(-t * 3.5) * 0.35
    if kind == "click":
        n = int(0.05 * SR)
        return np.diff(rng.normal(0, 1, n + 1)) * np.exp(-np.arange(n) / 200) * 0.4
    if kind == "pop":
        n = int(0.25 * SR)
        t = np.arange(n) / SR
        return np.sin(2 * np.pi * (600 + 900 * t) * t) * np.exp(-t * 18) * 0.25
    if kind == "glitch":
        n = int(0.6 * SR)
        x = np.sign(np.sin(2 * np.pi * 180 * np.arange(n) / SR)) * (rng.random(n) > 0.4)
        return x * (rng.random(n // 1200 + 1).repeat(1200)[:n] > 0.5) * 0.08
    return np.zeros(10)


# ------------------------------------------------------------------ main
def main(kdir, out_dir, rhubarb, face_model, narr_set="narr_male", kokoro_model=None, kokoro_voices=None):
    t_start = time.time()
    os.makedirs(out_dir, exist_ok=True)
    tmp = os.path.join(out_dir, "_tmp")
    os.makedirs(tmp, exist_ok=True)
    pick_path = os.path.join(HERE, "ep1_pick.json")
    pick = json.load(open(pick_path)) if os.path.exists(pick_path) else {}
    voices = load_voices(kdir, narr_set, tmp, (kokoro_model, kokoro_voices))
    beats, total = build_timeline(voices)
    print(f"[ep1] {len(beats)} beats, {total:.1f}s", flush=True)

    # shots on screen (a beat with several shots splits its time)
    clips = []  # (t0, t1, Clip or str, beat index)
    for bi, b in enumerate(beats):
        n = len(b["shots"])
        for j, sid in enumerate(b["shots"]):
            a = b["t0"] + (b["t1"] - b["t0"]) * j / n
            e = b["t0"] + (b["t1"] - b["t0"]) * (j + 1) / n
            c = sid if sid in ("black", "post", "end") else Clip(sid, kdir, pick, tmp, e - a + XF)
            clips.append([a, e, c, bi])
    # the quoted post sits over the shot before it
    post_bg = None

    # talking faces
    if os.environ.get("LP_DIR"):
        from lp_talk import Talker, controls
        talker = Talker(face_model)
        for lid, (sid, extras) in TALK.items():
            bi = next(i for i, b in enumerate(beats) if b["line"] == lid)
            b = beats[bi]
            c = next(c for c in clips if c[3] == bi)[2]
            img = np.asarray(Image.open(os.path.join(tmp, f"{sid}.png")).convert("RGB")
                             if os.path.exists(os.path.join(tmp, f"{sid}.png")) else
                             Image.open(os.path.join(kdir, "shots", f"{sid}_{pick.get(sid, {}).get('take', 'a')}.png"))
                             .convert("RGB"))
            box = pick.get(sid, {}).get("face")
            if not talker.prepare(img, tuple(box) if box else None):
                print(f"[ep1] no face for {sid}", flush=True)
                continue
            cues = lip_cues(voices[lid], LINES[lid][2], rhubarb, tmp, lid)
            f0 = b["t0"] - XF
            frs = []
            step = 1 if not FAST else 2
            nfr = int((b["t1"] - f0) * FPS) + 2
            last = None
            for j in range(nfr):
                if j % step == 0 or last is None:
                    cc = controls(f0 + j / FPS, b["vs"], b["ve"], cues, "speak", extras, seed=bi)
                    cc["jaw"] = cc["mouth"] * JAW
                    last = cv2.resize(talker.frame(**cc), (c.shot.cw, c.shot.ch),
                                      interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255
                frs.append(last)
            c.talk = (f0, frs)
            print(f"[ep1] talking {lid}: {len(frs)} frames ({time.time() - t_start:.0f}s)", flush=True)

    fxe = Effects(W, H)
    yy, xx = np.mgrid[0:H, 0:W]
    dd = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    vig = (1 - 0.35 * np.clip(dd - 0.45, 0, 1) ** 1.4)[..., None].astype(np.float32)
    rng = np.random.default_rng(2)
    grains = [rng.normal(0, 0.011, (H, W, 1)).astype(np.float32) for _ in range(6)]
    bar = int(H * 0.09)
    f_sub = font(FONT_SUB, H * 0.042)
    f_cap = font(FONT_M, H * 0.026)
    f_lab = font(FONT_M, H * 0.019)
    f_title = font(FONT_B, H * 0.07)
    endc = end_card()
    subs = []
    for b in beats:
        if b["line"]:
            lid = b["line"]
            text = LINES[lid][3] or LINES[lid][2]
            for s, e, tx in caption_chunks(text, b["vs"], b["ve"] + 0.25):
                subs.append((s, e, tx, LINES[lid][1] == "pieter"))
    silent = os.path.join(tmp, "silent.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                           "-crf", "17", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    nf = int(total * FPS)
    for fi in range(nf):
        t = fi / FPS
        layers = []
        for ci, (a, e, c, bi) in enumerate(clips):
            cut = EDIT[bi][3].get("cut") and a == beats[bi]["t0"]
            lead = 0 if cut else XF
            if not (a - lead <= t < e):
                continue
            u = (t - a) / (e - a)
            if c == "black":
                img = np.zeros((H, W, 3), np.float32)
                warm = np.zeros((H, W, 1), np.float32)
                depth = np.zeros((H, W), np.float32)
                fx = []
            elif c == "post":
                if post_bg is None:
                    prev = clips[ci - 1][2]
                    post_bg = post_card(prev.render(1.0, t, 99)[0])
                img, fx = post_bg, []
                warm = np.zeros((H, W, 1), np.float32)
                depth = np.zeros((H, W), np.float32)
            elif c == "end":
                img, fx = endc, []
                warm = np.zeros((H, W, 1), np.float32)
                depth = np.zeros((H, W), np.float32)
            else:
                img, warm, depth = c.render(u, t, t - (a - lead))
                fx = c.shot.spec["fx"]
            if fx:
                img = fxe.apply(img, warm, depth, t, fx)
            w = 1.0 if lead == 0 or not layers else min(1.0, max(0.0, (t - (a - lead)) / lead))
            layers.append((img, w))
        if not layers:
            layers = [(np.zeros((H, W, 3), np.float32), 1.0)]
        frame = layers[0][0]
        for img, w in layers[1:]:
            frame = frame * (1 - w) + img * w
        frame = grade(frame, vig, grains[fi % 6])
        frame = frame * max(min(1.0, t / 0.8, (total - t) / 1.5), 0)
        frame[:bar] = 0
        frame[H - bar:] = 0
        out = Image.fromarray((np.clip(frame, 0, 1) * 255).astype(np.uint8))
        d = ImageDraw.Draw(out, "RGBA")
        bi = next((i for i, b in enumerate(beats) if b["t0"] <= t < b["t1"]), len(beats) - 1)
        b, ex = beats[bi], EDIT[bi][3]
        bt = t - b["t0"]
        if ex.get("label") or bi == 0:
            al = min(1, bt / 0.6, max(0, (8 - t) / 0.8)) if t < 8 else 0
            if al > 0:
                d.text((W * 0.03, bar * 0.32), LABEL, font=f_lab, fill=(200, 200, 205, int(220 * al)))
        if "caption" in ex:
            al = min(1, bt / 0.5, max(0, (3.2 - bt) / 0.5))
            if al > 0:
                d.text((W * 0.06, bar + H * 0.04), ex["caption"].upper(), font=f_cap,
                       fill=(255, 236, 205, int(235 * al)))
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
        for s, e, tx, is_p in subs:
            if s <= t < e:
                line = ("PIETER: " if is_p else "") + tx
                lw = d.textlength(line, font=f_sub)
                col = (255, 214, 150) if is_p else (242, 230, 210)
                d.text(((W - lw) / 2, H - bar - int(H * 0.075)), line, font=f_sub, fill=col, stroke_width=3,
                       stroke_fill=(18, 12, 8))
        ff.stdin.write(out.convert("RGB").tobytes())
        if fi % 240 == 0:
            print(f"[ep1] frame {fi}/{nf} ({time.time() - t_start:.0f}s)", flush=True)
    ff.stdin.close()
    ff.wait()

    # ---------------- sound
    N = int(total * SR)
    mix = np.zeros((N, 2), np.float32)
    duck = np.full(N, 0.36, np.float32)
    for b in beats:
        if b["line"]:
            a = voices[b["line"]]
            s = int(b["vs"] * SR)
            e = min(N, s + len(a))
            mix[s:e] += a[: e - s, None] * 0.95
            duck[max(0, s - SR // 4): min(N, e + SR // 4)] = 0.14
    duck = np.convolve(duck, np.ones(SR // 3) / (SR // 3), mode="same")
    mix += score(beats, total)[:N] * duck[:, None]
    srng = np.random.default_rng(9)
    for b in beats:
        s, e = int(b["t0"] * SR), min(N, int(b["t1"] * SR))
        kind = AMB.get(b["shots"][0], "room")
        if b["shots"][0] in ("black", "end"):
            continue
        amb = ambience(kind, e - s, srng)
        fade = np.minimum(1, np.minimum(np.arange(e - s), np.arange(e - s)[::-1]) / (0.4 * SR))
        mix[s:e, 0] += amb * fade
        mix[s:e, 1] += np.roll(amb, 240) * fade
        for kind2, at in b["ex"].get("sfx", []):
            if at == "title":
                at = (b["t1"] - b["t0"]) * b["ex"]["title"][1]
            fxs = sfx(kind2, srng)
            st = max(0, int((b["t0"] + at) * SR))
            en = min(N, st + len(fxs))
            mix[st:en] += fxs[: en - st, None]
    wav = os.path.join(tmp, "mix.wav")
    sf.write(wav, np.clip(mix, -0.98, 0.98), SR)
    name = "ep1_one_laptop" + ("_female" if narr_set == "narr_female" else "") + ("_preview" if FAST else "")
    final = os.path.join(out_dir, f"{name}.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-af",
                    "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "19", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", final],
                   check=True)
    json.dump([{k: v for k, v in b.items() if k != "ex"} for b in beats], open(os.path.join(out_dir,
                                                                                            "timeline.json"), "w"),
              indent=1)
    print(f"[ep1] done: {final} ({total:.1f}s) in {time.time() - t_start:.0f}s", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:8])
