"""Shared film helpers: fonts, frame size, captions, chips, lip-sync cues, the music score, sound effects and ambience.

Used by studio/film.py (the long film), studio/trailer.py (Shorts) and studio/looks.py (music styles).
It started as the cutter of the first episode; that episode-specific code now lives only in archive/ and git history.
FAST=1 renders a quick 960x540 preview.
"""
import json
import os
import subprocess
import sys

import cv2
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from animate import pad, piano  # noqa: E402

FAST = os.environ.get("FAST") == "1"
W, H = (960, 540) if FAST else (1920, 1080)
FPS, SR = 24, 48000
FONT_SUB = os.path.join(HERE, "assets", "Lora-Italic-Variable.ttf")
FONT_B = os.path.join(ROOT, "assets", "fonts", "Poppins-Bold.ttf")
FONT_M = os.path.join(ROOT, "assets", "fonts", "Poppins-Medium.ttf")


# ------------------------------------------------------------------ voices


def lip_cues(a, text, rhubarb, tmp, lid):
    wav = os.path.join(tmp, f"{lid}.wav")
    sf.write(wav, a, SR)
    open(wav + ".txt", "w").write(text)
    r = subprocess.run([rhubarb, "-f", "json", "-d", wav + ".txt", "-r", "phonetic", wav],
                       capture_output=True, text=True)
    return json.loads(r.stdout)["mouthCues"] if r.returncode == 0 else []


# ------------------------------------------------------------------ pictures


def crop_img(path, box, tmp, name):
    if not box:
        return path
    im = Image.open(path)
    w, h = im.size
    p = os.path.join(tmp, name)
    im.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h))).save(p)
    return p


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
    try:  # sounds the studio built for itself (engine/extras)
        from engine import extras
        m = extras.load()["sounds"].get(kind)
        if m is not None:
            a = np.asarray(m.make(SR, rng), dtype=np.float32).ravel()[: int(4 * SR)]
            if a.size and np.isfinite(a).all():
                return np.clip(a, -1, 1) * 0.6
    except Exception as ex:
        print(f"[ep1] built sound {kind}: {type(ex).__name__}", flush=True)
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
