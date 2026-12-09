"""Cut the action test into a vertical Short (1080x1920): painted keyframes and
motion clips, fast cuts, punch-in zooms, rain/glow effects, narrator, big
word-by-word captions, music and whooshes.

python short_action.py <kaggle_out_dir> <out_dir> <kokoro.onnx> <voices.bin>
"""
import math
import os
import re
import subprocess
import sys
import time

import cv2
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "stage0"))
from animate import Effects, grade  # noqa: E402
import audio_mix  # noqa: E402

W, H, FPS, SR = 1080, 1920, 24, 48000
# which part of each motion clip is clean enough to use (the rest smears or morphs)
USE = {"a1_pacing": (0.0, 0.4), "a2_slam": (0.0, 0.32), "a3_walk_rain": (0.0, 0.45)}
LINES = [  # shot, narration, effects, camera (zoom from, to), punch-in?
    ("a1_pacing", "3 A.M. Forty-one rejections. Zero dollars left.", ["flicker", "rain"], (1.0, 1.08), False),
    ("a2_slam", "Most people would quit right here.", ["flicker"], (1.05, 1.12), False),
    ("a3_walk_rain", "Dev went for a walk instead.", ["rain", "glow"], (1.0, 1.06), False),
    ("a4_idea", "And somewhere in the rain... the idea hit him.", ["rain", "glow"], (1.3, 1.06), True),
    ("a5_run", "What if A.I. did all the boring work?", ["rain", "glow"], (1.0, 1.08), False),
    ("a6_typing", "He built it in one weekend.", ["dust", "glow"], (1.0, 1.1), False),
    ("a7_sunrise", "Monday morning: his first paying customer. Follow for the full story.", ["glow", "dust"],
     (1.12, 1.0), True),
]


def words_timed(text, start, dur):
    ws = text.split()
    wts = [len(re.sub(r"\W", "", w)) + 2 + (3 if w[-1] in ".?!:" else (1.5 if w[-1] == "," else 0)) for w in ws]
    tot = sum(wts)
    out, t = [], start
    for w, k in zip(ws, wts):
        d = dur * k / tot
        out.append((w, t, t + d))
        t += d
    return out


def main(kdir, out_dir, model, voices):
    from kokoro_onnx import Kokoro
    os.makedirs(out_dir, exist_ok=True)
    t0 = time.time()
    k = Kokoro(model, voices)
    clips = []
    for shot, text, *_ in LINES:
        a, sr = k.create(text, voice="am_michael", speed=1.1, lang="en-us")
        a = np.asarray(a, np.float32)
        idx = np.where(np.abs(a) > 0.01)[0]
        a = a[max(0, idx[0] - 400): idx[-1] + 1200]
        clips.append(np.interp(np.arange(len(a) * 2) / 2, np.arange(len(a)), a).astype(np.float32))
    starts, t = [], 0.25
    for a in clips:
        starts.append(t)
        t += len(a) / SR + 0.25
    total = t + 0.8
    bounds = [(0.0 if i == 0 else starts[i] - 0.12, starts[i + 1] - 0.12 if i + 1 < len(starts) else total)
              for i in range(len(starts))]
    # sources: motion clip frames if present, else the still keyframe
    srcs = []
    for shot, *_ in LINES:
        mp4 = os.path.join(kdir, f"{shot}_motion.mp4")
        if os.path.exists(mp4):
            cap, frs = cv2.VideoCapture(mp4), []
            while True:
                ok, f = cap.read()
                if not ok:
                    break
                frs.append(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
            srcs.append(("video", frs))
        else:
            srcs.append(("still", np.asarray(Image.open(os.path.join(kdir, f"{shot}.png")).convert("RGB"))))
    fx = Effects(W, H)
    yy, xx = np.mgrid[0:H, 0:W]
    dd = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    vig = (1 - 0.3 * np.clip(dd - 0.5, 0, 1) ** 1.4)[..., None].astype(np.float32)
    rng = np.random.default_rng(3)
    grains = [rng.normal(0, 0.012, (H, W, 1)).astype(np.float32) for _ in range(6)]
    depth = np.tile(np.linspace(0.2, 0.9, H)[:, None], (1, W)).astype(np.float32)
    font = ImageFont.truetype(os.path.join(HERE, "..", "stage0", "assets", "fonts", "Poppins-Bold.ttf"), 92)
    words = []
    for i, (shot, text, *_r) in enumerate(LINES):
        words += words_timed(text, starts[i], len(clips[i]) / SR)
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) == 3 or w[0][-1] in ".?!:,":
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    silent = os.path.join(out_dir, "silent.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                           "-crf", "18", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    n = int(total * FPS)
    for i in range(n):
        t = i / FPS
        k_ = max(j for j, (a, b) in enumerate(bounds) if a <= t or j == 0)
        a, b = bounds[k_]
        shot, text, fxs, cam, punch = LINES[k_]
        u = min(max((t - a) / (b - a), 0), 1)
        kind, src = srcs[k_]
        if kind == "video":
            # stretch the 4 s clip over the shot length (slower = calmer motion when the line is long)
            lo, hi = USE.get(shot, (0.0, 1.0))
            fi = min(int((lo + u * (hi - lo)) * (len(src) - 1)), len(src) - 1)
            img = src[fi]
        else:
            img = src
        img = cv2.resize(img, (int(W * 1.15), int(H * 1.15)), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255
        e = 1 - (1 - u) ** 3 if punch else 0.5 - 0.5 * math.cos(math.pi * u)
        z = cam[0] + (cam[1] - cam[0]) * e
        if punch and u < 0.08:  # tiny shake on impact
            shx, shy = 6 * math.sin(t * 90), 6 * math.cos(t * 70)
        else:
            shx = shy = 0
        M = cv2.getRotationMatrix2D((img.shape[1] / 2, img.shape[0] / 2), 0, z)
        M[0, 2] += shx
        M[1, 2] += shy
        img = cv2.warpAffine(img, M, (img.shape[1], img.shape[0]), borderMode=cv2.BORDER_REFLECT)
        y0, x0 = (img.shape[0] - H) // 2, (img.shape[1] - W) // 2
        img = img[y0:y0 + H, x0:x0 + W]
        lum = img.max(-1)
        warm = cv2.GaussianBlur(np.clip((img[..., 0] - img[..., 2]) * 2.5, 0, 1) * np.clip((lum - 0.45) * 3, 0, 1),
                                (0, 0), 10)[..., None]
        img = fx.apply(img, warm, depth, t, fxs)
        if t - a < 0.1 and k_ > 0:  # flash on the cut
            img = img + (0.1 - (t - a)) * 3.0
        frame = grade(img, vig, grains[i % 6])
        frame = frame * max(min(1.0, t / 0.3, (total - t) / 0.5), 0)
        out = Image.fromarray((np.clip(frame, 0, 1) * 255).astype(np.uint8))
        for ch in chunks:
            if ch[0][1] - 0.05 <= t < ch[-1][2] + 0.05:
                d = ImageDraw.Draw(out)
                txt = [w[0].upper() for w in ch]
                f = font
                size = 92
                while sum(d.textlength(x + " ", font=f) for x in txt) > W * 0.9 and size > 50:
                    size -= 6
                    f = ImageFont.truetype(font.path, size)
                widths = [d.textlength(x + " ", font=f) for x in txt]
                x = (W - sum(widths) + d.textlength(" ", font=f)) / 2
                pop = min(1.0, (t - ch[0][1] + 0.05) / 0.1)
                y = int(H * 0.68 - 18 * (1 - pop))
                for (wd, ws, we), s, wdt in zip(ch, txt, widths):
                    col = (245, 196, 80) if ws <= t < we else (255, 255, 255)
                    d.text((x, y), s, font=f, fill=col, stroke_width=9, stroke_fill=(20, 16, 24))
                    x += wdt
                break
        ff.stdin.write(out.tobytes())
    ff.stdin.close()
    ff.wait()
    # sound: narration + music (ducked) + whooshes on cuts
    N = int(total * SR)
    mix = np.zeros((N, 2), np.float32)
    duck = np.full(N, 0.35, np.float32)
    for i, a in enumerate(clips):
        s = int(starts[i] * SR)
        e = min(N, s + len(a))
        mix[s:e] += a[: e - s, None]
        duck[max(0, s - SR // 6): min(N, e + SR // 5)] = 0.17
    duck = np.convolve(duck, np.ones(SR // 4) / (SR // 4), mode="same")
    mus = audio_mix.music(total)
    mix += mus[:N] * duck[:, None]
    for a, _b in bounds[1:]:
        w = audio_mix.whoosh(0.45)
        s = max(0, int((a - 0.3) * SR))
        e = min(N, s + len(w))
        mix[s:e] += w[: e - s, None] * 0.18
    wav = os.path.join(out_dir, "mix.wav")
    sf.write(wav, np.clip(mix, -0.98, 0.98), SR)
    final = os.path.join(out_dir, "action_short_test.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-af",
                    "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", final], check=True)
    os.remove(silent)
    print("[short] done", final, f"{total:.1f}s video in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main(*sys.argv[1:5])
