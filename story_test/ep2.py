"""Cut Episode 2 "The Weekend App" (Tony Dinh / TypingMind), in the locked One Laptop format.

python ep2.py <shots_and_voice_dir> <out_dir> <rhubarb> <face_landmarker.task>

Stills only (no AI motion on people): depth parallax camera moves, light effects, video-call split screens.
Talking close-ups use LivePortrait (LP_DIR) with the head held still: only the mouth and blinks move.
Picks come from story_test/ep2_pick.json. FAST=1 = 960x540 preview. Also writes clean_no_text.mp4 for the Shorts.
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
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from animate import Effects, Shot, grade  # noqa: E402
import ep1  # noqa: E402  (shared helpers: sound, captions, chips, fonts)
from ep1 import (FONT_B, FONT_M, FONT_SUB, FPS, H, SR, W, ambience, caption_chunks, crop_img,  # noqa: E402
                 draw_chip, font, lip_cues, score, sfx)

_spec = importlib.util.spec_from_file_location("ep2data", os.path.join(ROOT, "kaggle", "ep2", "run.py"))
D = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(D)
LINES = {l[0]: l for l in D.LINES}
XF = 0.5
JAW = float(os.environ.get("JAW", "48"))
LABEL = "Dramatised story  ·  based on Tony Dinh's interviews and posts  ·  the voices are not real people's"
DISCLAIMER = ("Dramatised story based on Tony Dinh's public interviews and posts. Mai is a fictional friend and most "
              "dialogue is dramatised; lines in quotes are his own words. Figures are self-reported. "
              "Not financial advice.")
NAME = {"tony": ("TONY", (255, 205, 140)), "mai": ("MAI", (160, 210, 255)), "narr": (None, (242, 232, 214))}
CALL_NAMES = ("Tony", "Mai")
FILM = "the_weekend_app"
INNER = {"E06", "E28", "E53"}  # thoughts: no mouth movement, "(thinking)" tag

CAM = {  # zoom start/end, pan x start/end, pan y start/end
    "push": (1.0, 1.07, 0, 0, 0, 0), "pull": (1.08, 1.0, 0, 0, 0, 0), "panr": (1.04, 1.06, -0.04, 0.04, 0, 0),
    "panl": (1.04, 1.06, 0.04, -0.04, 0, 0), "rise": (1.02, 1.08, 0, 0, 0.03, -0.03), "still": (1.03, 1.05, 0, 0, 0, 0),
}
LOOK = {
    "o1": ("push", ["glow", "dust"]), "s1": ("panr", ["glow"]), "s2": ("push", ["glow", "flicker"]),
    "s3": ("push", ["glow", "flicker"]), "s4": ("pull", ["glow"]), "d1": ("push", ["glow", "dust"]),
    "d2": ("push", ["glow", "dust"]), "t1": ("panl", ["glow"]), "t2": ("rise", ["glow", "dust"]),
    "k1": ("panr", ["glow", "dust"]), "k2": ("push", ["glow", "flicker"]), "x1": ("rise", ["rain", "glow"]),
    "x2": ("push", ["rain", "glow"]), "x3": ("pull", ["rain", "glow"]), "w1": ("rise", ["glow", "dust"]),
    "w2": ("push", ["glow", "flicker"]), "w3": ("panr", ["glow", "flicker"]), "l1": ("push", ["glow", "dust"]),
    "l2": ("push", ["glow"]), "g1": ("panl", ["glow"]), "g2": ("push", ["glow"]), "g3": ("panr", ["glow", "dust"]),
    "e1": ("pull", ["glow", "dust"]),
}
AMB = {"x1": "rain", "x2": "rain", "x3": "rain", "g3": "waves", "e1": "waves", "k1": "crowd"}

PINGS = [("ping", 0.3), ("ping", 0.55), ("ping", 0.8)]
# beats: lines, shots ("call:LEFT|RIGHT" = split-screen call), mood, extras
EDIT = [
    (["E01"], ["o1"], "intro", {"label": True}),
    (["E02"], ["call:t3|m2"], "intro", {"sfx": [("pop", 0.0)]}),
    (["E03"], ["x1"], "tension", {}),
    (2.8, ["w1"], "lift", {"bigtitle": "THE WEEKEND APP", "sfx": [("boom", 0.1)]}),
    (["E04"], ["s1"], "low", {"chapter": ("1", "THE PERFECT APP"), "caption": "Singapore, 2020",
                              "badges": [("Zendesk", 0.6)]}),
    (["E05"], ["s2"], "low", {"badges": [("macOS", 0.5)]}),
    (["E06"], ["s3"], "low", {}),
    (["E07"], ["s4"], "low", {}),
    (["E08", "E09"], ["call:t3|m1"], "low", {"sfx": [("ring", 0.0)]}),
    (["E10"], ["d1"], "lift", {"chapter": ("2", "THE FIRST DOLLAR"), "badges": [("DevUtils", 0.4)]}),
    (["E11"], ["d2"], "lift", {"chips": [("$9 · one-time licence", 0.5, None)]}),
    (["E12"], ["w3"], "lift", {"badges": [("Hacker News", 0.3)]}),
    (["E13"], ["d2"], "hype", {"sfx": [("ping", 0.1)]}),
    (["E14"], ["t1"], "build", {"chapter": ("3", "THE JUMP"), "caption": "2021", "badges": [("Twitter", 0.5)]}),
    (["E15"], ["l2"], "build", {"badges": [("Black Magic", 0.55)],
                                "chips": [("Pro version · $4 / month", 0.75, None)]}),
    (["E16"], ["t2"], "lift", {"caption": "September 20, 2021", "sfx": [("whoosh", -0.3)]}),
    (["E17", "E18", "E19", "E20"], ["call:t3|m2"], "lift", {"sfx": [("ring", 0.0)]}),
    (["E21"], ["k1"], "climb", {"chapter": ("4", "THE CLIMB"),
                                "chips": [("$4,000 / month · Feb 2022", 0.45, "self-reported"),
                                          ("28,000 followers", 0.65, None)]}),
    (["E22"], ["o1"], "climb", {"chips": [("~$14,000 / month", 0.4, "self-reported")]}),
    (["E23"], ["k2"], "tension", {}),
    (["E24", "E25"], ["call:t3|m2"], "tension", {"sfx": [("pop", 0.0)]}),
    (["E26"], ["x1"], "tension", {"chapter": ("5", "THE CRASH"), "caption": "February 2023"}),
    (["E27"], ["x3"], "tension", {"chips": [("Twitter API: $42,000 / month", 0.3, None),
                                            ("Black Magic earns: ~$14,000 / month", 0.6, None)]}),
    (["E28", "E29"], ["x2"], "low", {}),
    (["E30"], ["s4"], "low", {"chips": [("Sold to Hypefury · $128,000", 0.45, None)]}),
    (["E31", "E32"], ["call:t3|m3"], "low", {"sfx": [("ring", 0.0)]}),
    (["E33"], ["w1"], "build", {"chapter": ("6", "THE WEEKEND"), "caption": "March 1, 2023",
                                "badges": [("ChatGPT API", 0.55)], "sfx": [("whoosh", -0.3)]}),
    (["E34"], ["s2"], "build", {"chips": [("2 earlier AI apps: ~$100 in total", 0.4, None)]}),
    (["E35"], ["w2"], "build", {}),
    (["E36"], ["w3"], "build", {"badges": [("typingmind.com", 0.6)], "sfx": [("click", 0.6)]}),
    (["E37"], ["w2"], "build", {}),
    (["E38", "E39", "E40", "E41"], ["call:t3|m1"], "build",
     {"chips": [("No server · your own OpenAI key", 0.35, None), ("Pay once, keep it", 0.8, None)],
      "sfx": [("pop", 0.0)]}),
    (["E42"], ["l2"], "hype", {"chapter": ("7", "LAUNCH WEEK"), "badges": [("Twitter", 0.4)]}),
    (["E43"], ["l1"], "hype", {"sfx": [("ping", 0.0)]}),
    (["E44"], ["w3"], "hype", {"chips": [("$1K → $2K → $4K a day", 0.45, "self-reported")], "sfx": PINGS}),
    (["E45"], ["o1"], "hype", {"badges": [("Product Hunt", 0.7)]}),
    (["E46"], ["l1"], "hype", {}),
    (["E47"], ["l2"], "hype", {"chips": [("$10,000 → $22,000 in one day", 0.4, "self-reported")]}),
    (["E48", "E49"], ["call:t3|m2"], "hype", {"sfx": [("pop", 0.0)]}),
    (["E50", "E51"], ["g1"], "climb", {"chapter": ("8", "GOING BIG"),
                                       "badges": [("Team version", 0.3), ("SOC 2", 0.62), ("HIPAA", 0.72),
                                                  ("GDPR", 0.82)]}),
    (["E52"], ["k1"], "climb", {"chips": [("Xnapper sold · $150,000", 0.5, None)]}),
    (["E53"], ["g2"], "grind", {}),
    (["E54"], ["l2"], "climb", {"chips": [("3,000 seats in one deal", 0.4, None)]}),
    (["E55"], ["g3"], "climb", {"caption": "November 2024",
                                "chips": [("$1M in 12 months · 20 months after launch", 0.45, "self-reported")]}),
    (["E56"], ["g3"], "climb", {}),
    (["E57", "E58"], ["e1"], "outro", {"chapter": ("", "LOOKING BACK"), "recap": True}),
    (["E59"], ["g3"], "outro", {}),
    (["E60", "E61"], ["call:t3|m1"], "outro", {"sfx": [("pop", 0.0)]}),
    (["E62"], ["end"], "outro", {}),
    (3.5, ["end"], "outro", {}),
]
RECAP = ["Built small things he could finish", "Shared his work in public for two years",
         "Lost a business to someone else's platform", "Built the next one with no server",
         "Charged once, from day one", "Posted every new feature"]
# who talks on screen: line -> shot id (solo close-up) or "L"/"R" (side of the call)
TALK = {"E02": "R", "E08": "R", "E09": "L", "E11": "d2", "E13": "d2", "E17": "R", "E18": "L", "E19": "R",
        "E20": "L", "E23": "k2", "E24": "R", "E25": "L", "E29": "x2", "E31": "R", "E32": "L", "E35": "w2",
        "E38": "R", "E39": "L", "E40": "R", "E41": "L", "E43": "l1", "E46": "l1", "E48": "R", "E49": "L",
        "E56": "g3", "E60": "R", "E61": "L"}
EXTRA = {"E02": {"smile": 0.3}, "E09": {"smile": 0.2}, "E11": {"smile": 0.3}, "E13": {"smile": 0.6, "brow": 0.4},
         "E17": {"brow": 0.6}, "E23": {"brow": 0.6}, "E24": {"brow": 0.6, "smile": 0.3}, "E43": {"smile": 0.5},
         "E46": {"smile": 0.6, "brow": 0.6}, "E48": {"brow": 0.6, "smile": 0.4}, "E49": {"smile": 0.3},
         "E56": {"smile": 0.4}, "E60": {"brow": 0.5, "smile": 0.3}, "E61": {"smile": 0.3}}
GAP_IN, GAP_LINE, GAP_OUT = 0.12, 0.16, 0.38  # tight: owner found longer pauses too slow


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


def clean_voice(a):
    """Every line at the same loudness and clarity: rumble cut, gentle compression, level match, presence lift."""
    # high-pass 80 Hz: removes rumble that muddies small speakers
    from scipy.signal import butter, sosfilt
    a = sosfilt(butter(2, 80, "highpass", fs=SR, output="sos"), a).astype(np.float32)
    # presence lift: add a little of the 2-5 kHz band (difference of two blurs)
    lo = cv2.GaussianBlur(a.reshape(1, -1), (0, 0), SR / (2 * math.pi * 5000)).ravel()
    lo2 = cv2.GaussianBlur(a.reshape(1, -1), (0, 0), SR / (2 * math.pi * 2000)).ravel()
    a = a + 0.35 * (lo - lo2)
    # gentle compression on a 20 ms loudness envelope
    env = np.sqrt(cv2.GaussianBlur((a * a).reshape(1, -1), (0, 0), 0.02 * SR).ravel() + 1e-9)
    gain = np.minimum(1.0, (env / 0.08) ** (1 / 2.5 - 1) * 1.0)
    gain = np.where(env > 0.08, gain, 1.0)
    a = a * gain
    # level match: same loudness for every line, measured on voiced parts
    env = np.sqrt(cv2.GaussianBlur((a * a).reshape(1, -1), (0, 0), 0.05 * SR).ravel())
    voiced = env > env.max() * 0.1
    rms = np.sqrt(np.mean(a[voiced] ** 2)) if voiced.any() else 0.05
    a = a * (0.11 / (rms + 1e-9))
    return np.tanh(a * 1.1) / np.tanh(1.1)  # soft safety limiter


def load_voices(kdir, variants=None):
    out = {}
    for lid in LINES:
        v = (variants or {}).get(LINES[lid][1], "")
        p = os.path.join(HERE, "voice_fix", f"{lid}{v}.wav")  # hand-fixed takes win
        if not os.path.exists(p):
            p = os.path.join(kdir, "voice", f"{lid}{v}.wav")
        a, sr = sf.read(p if os.path.exists(p) else os.path.join(kdir, "voice", f"{lid}.wav"), dtype="float32")
        a = np.asarray(a, np.float32).reshape(-1)
        idx = np.where(np.abs(a) > 0.012)[0]
        a = a[max(0, idx[0] - int(0.03 * sr)): idx[-1] + int(0.12 * sr)]
        if sr != SR:
            a = np.interp(np.arange(int(len(a) * SR / sr)) * sr / SR, np.arange(len(a)), a).astype(np.float32)
        out[lid] = clean_voice(a)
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


class Still:
    def __init__(self, sid, kdir, pick, tmp):
        p = pick.get(sid, {})
        take = str(p.get("take", 0))
        src = os.path.join(HERE, "ep1_extra") if take == "x" else os.path.join(kdir, "shots")
        name = "s5b_x" if take == "x" else p.get("src", f"{sid}_{take}")
        img = crop_img(os.path.join(src, f"{name}.png"), p.get("crop"), tmp, f"{sid}.png")
        dep = crop_img(os.path.join(src, f"{name}_depth.png"), p.get("crop"), tmp, f"{sid}_d.png")
        cam, fx = LOOK.get(sid, ("still", ["glow"]))
        self.shot = Shot({"cam": CAM[cam], "fx": fx}, img, dep, W, H)
        self.base = self.shot.img
        self.path = img
        self.talk = []  # (start time, frames)

    def render(self, u, t):
        self.shot.img = self.base
        for f0, frs in self.talk:
            if f0 <= t < f0 + len(frs) / FPS:
                fr = frs[int((t - f0) * FPS)]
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
                img = frs[int((t - f0) * FPS)].astype(np.float32) / 255
        h, w = img.shape[:2]
        ch = h
        cw = int(ch * pw / ph)
        cx = (self.face[0] + self.face[2] / 2) if self.face else w / 2
        x0 = int(min(max(cx - cw / 2, 0), w - cw))
        return cv2.resize(img[:, x0:x0 + cw], (pw, ph), interpolation=cv2.INTER_AREA)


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


def main(kdir, out_dir, rhubarb, face_model):
    t_start = time.time()
    os.makedirs(out_dir, exist_ok=True)
    tmp = os.path.join(out_dir, "_tmp")
    os.makedirs(tmp, exist_ok=True)
    pick = json.load(open(os.path.join(HERE, "ep2_pick.json")))
    voices = load_voices(kdir, pick.get("voices"))
    beats, total = build_timeline(voices)
    print(f"[ep2] {len(beats)} beats, {total:.1f}s", flush=True)

    clips = []  # [t0, t1, kind, obj, beat index]
    for bi, b in enumerate(beats):
        n = len(b["shots"])
        scene_change = bi == 0 or any(k in b["ex"] for k in ("caption", "bigtitle")) or \
            b["shots"][0].startswith("call:") != beats[bi - 1]["shots"][-1].startswith("call:") or \
            b["shots"][0] == "end" or b["lines"] and LINES[b["lines"][0][0]][1] == "narr"
        for j, sid in enumerate(b["shots"]):
            a = b["t0"] + (b["t1"] - b["t0"]) * j / n
            e = b["t0"] + (b["t1"] - b["t0"]) * (j + 1) / n
            lead = 0.6 if (j == 0 and scene_change) else 0.12  # soft fade between scenes, quick cut inside one
            if sid.startswith("call:"):
                ls, rs = sid[5:].split("|")
                obj = (Panel(ls, kdir, pick, tmp), Panel(rs, kdir, pick, tmp))
                bgimg = np.asarray(Image.open(obj[0].path).convert("RGB").resize((W, H)).filter(
                    ImageFilter.GaussianBlur(H * 0.03))).astype(np.float32) / 255 * 0.35
                clips.append([a, e, "call", (obj, bgimg), bi, lead])
            elif sid == "sheet":
                clips.append([a, e, "sheet", None, bi, lead])
            elif sid == "end":
                clips.append([a, e, "end", end_card(), bi, lead])
            else:
                clips.append([a, e, "still", Still(sid, kdir, pick, tmp), bi, lead])

    # talking faces: mouth + blinks only, head held still
    if os.environ.get("LP_DIR"):
        from lp_talk import Talker, controls
        talker = Talker(face_model)
        for bi, b in enumerate(beats):
            for lid, vs, ve in b["lines"]:
                who = TALK.get(lid)
                if not who:
                    continue
                if who in ("L", "R"):
                    call = next(c for c in clips if c[4] == bi and c[2] == "call")
                    target = call[3][0][0 if who == "L" else 1]
                    img_path, box = target.path, target.face
                else:
                    target = next(c[3] for c in clips if c[4] == bi and c[2] == "still" and
                                  os.path.basename(c[3].path).startswith(who))
                    img_path, box = target.path, pick.get(who, {}).get("face")
                img = np.asarray(Image.open(img_path).convert("RGB"))
                if not talker.prepare(img, tuple(box) if box else None):
                    print(f"[ep2] no face for {lid}", flush=True)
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
                        cache[key] = talker.frame(mouth=mq, blink=bq, brow=ex.get("brow", 0.0) + 0.3 * mq,
                                                  smile=ex.get("smile", 0.0), jaw=mq * JAW)  # uint8, source size
                    frs.append(cache[key])
                target.talk.append((f0, frs))
                print(f"[ep2] talking {lid}: {len(frs)} frames, {len(cache)} drawn ({time.time() - t_start:.0f}s)",
                      flush=True)

    fxe = Effects(W, H)
    yy, xx = np.mgrid[0:H, 0:W]
    dd = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    vig = (1 - 0.35 * np.clip(dd - 0.45, 0, 1) ** 1.4)[..., None].astype(np.float32)
    rng = np.random.default_rng(2)
    grains = [rng.normal(0, 0.009, (H, W, 1)).astype(np.float32) for _ in range(6)]
    bar = int(H * 0.09)
    f_sub = font(FONT_SUB, H * 0.042)
    f_tag = font(FONT_B, H * 0.026)
    f_cap = font(FONT_M, H * 0.026)
    f_lab = font(FONT_M, H * 0.019)
    f_title = font(FONT_B, H * 0.07)
    f_big = font(FONT_B, H * 0.12)
    f_name = font(FONT_B, H * 0.024)
    subs = []
    for b in beats:
        for lid, vs, ve in b["lines"]:
            spk = LINES[lid][1]
            for s, e, tx in caption_chunks(LINES[lid][3] or LINES[lid][2], vs, ve + 0.25):
                subs.append((s, e, tx, spk, lid in INNER))
    silent = os.path.join(tmp, "silent.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                           "-crf", "17", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    clean = os.path.join(out_dir, "clean_no_text.mp4")
    ffc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                            "-crf", "18", "-pix_fmt", "yuv420p", clean], stdin=subprocess.PIPE)
    nf = int(total * FPS)
    zero_w = np.zeros((H, W, 1), np.float32)
    zero_d = np.zeros((H, W), np.float32)
    for fi in range(nf):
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
            elif kind == "sheet":
                img = sheet_frame(u, t)
            else:
                img = obj
            w = 1.0 if not layers else min(1.0, max(0.0, (t - (a - lead)) / lead))
            layers.append((img, w))
        if not layers:
            layers = [(np.zeros((H, W, 3), np.float32), 1.0)]
        frame = layers[0][0]
        for img, w in layers[1:]:
            frame = frame * (1 - w) + img * w
        frame = grade(frame, vig, grains[fi % 6])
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
            draw_chapter(out, num, ttl, min(1, bt / 0.3, max(0, (1.9 - bt) / 0.35)))
        d = ImageDraw.Draw(out, "RGBA")
        for s, e, tx, spk, inner in subs:
            if s <= t < e:
                tag, col = NAME[spk]
                ytxt = H - bar - int(H * 0.075)
                lw = d.textlength(tx, font=f_sub)
                if tag:
                    tag = tag + (" (thinking)" if inner else "")
                    tagw = d.textlength(tag, font=f_tag)
                    d.text(((W - tagw) / 2, ytxt - H * 0.045), tag, font=f_tag, fill=col + (230,),
                           stroke_width=2, stroke_fill=(18, 12, 8))
                d.text(((W - lw) / 2, ytxt), tx, font=f_sub, fill=col if not inner else (225, 225, 235),
                       stroke_width=3, stroke_fill=(18, 12, 8))
        ff.stdin.write(out.convert("RGB").tobytes())
        if fi % 240 == 0:
            print(f"[ep2] frame {fi}/{nf} ({time.time() - t_start:.0f}s)", flush=True)
    ff.stdin.close()
    ff.wait()
    ffc.stdin.close()
    ffc.wait()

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
    duck = np.convolve(duck, np.ones(SR // 3) / (SR // 3), mode="same")
    sc_beats = [{"mood": "lift" if b["mood"] == "title" else b["mood"], "t0": b["t0"], "t1": b["t1"]} for b in beats]
    mix += score(sc_beats, total)[:N] * duck[:, None]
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
    wav = os.path.join(tmp, "mix.wav")
    sf.write(wav, np.clip(mix, -0.98, 0.98), SR)
    final = os.path.join(out_dir, FILM + ("_preview" if os.environ.get("FAST") == "1" else "") + ".mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-af",
                    "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "19", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", final],
                   check=True)
    json.dump([{k: v for k, v in b.items() if k != "ex"} for b in beats],
              open(os.path.join(out_dir, "timeline.json"), "w"), indent=1)
    print(f"[ep2] done: {final} ({total:.1f}s) in {time.time() - t_start:.0f}s", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:5])
