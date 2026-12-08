"""Turn one rendered anime-street plate into a few seconds of moving footage:
bloom glow, falling rain, drifting light specks, flickering lanterns,
ripples of light and a slow camera push.  python anime_post.py plate.png out.mp4 [seconds]
"""
import math
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H, FPS = 1280, 720, 24


def bloom(img):
    a = np.asarray(img).astype(np.float32) / 255
    lum = a.max(-1, keepdims=True)
    bright = np.clip((lum - 0.55) / 0.45, 0, 1) * a
    b = Image.fromarray((bright * 255).astype(np.uint8))
    acc = np.zeros_like(a)
    for r, w in ((6, 0.5), (18, 0.45), (48, 0.4)):
        acc += np.asarray(b.filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255 * w
    return np.clip(a + acc * 1.1, 0, 1)


def grade(a):
    # anime night grade: cool blue shadows, warm orange highlights, a bit more saturation
    lum = a.mean(-1, keepdims=True)
    shadow = np.array([0.10, 0.16, 0.32]) * (1 - lum) ** 2 * 0.35
    warm = np.array([1.06, 1.0, 0.9])
    out = (a * warm + shadow)
    grey = out.mean(-1, keepdims=True)
    out = grey + (out - grey) * 1.18
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    out *= (1 - 0.35 * np.clip(d - 0.5, 0, 1) ** 1.5)[..., None]
    return np.clip(out, 0, 1)


def main(plate, out, seconds=5.0):
    base = Image.open(plate).convert("RGB")
    if base.size != (W, H):
        base = base.resize((W, H), Image.LANCZOS)
    # oversize so the camera can push in
    big = base.resize((int(W * 1.12), int(H * 1.12)), Image.LANCZOS)
    rng = np.random.default_rng(7)
    n_drops = 900
    drops = np.c_[rng.uniform(0, W, n_drops), rng.uniform(-H, H, n_drops),
                  rng.uniform(14, 34, n_drops), rng.uniform(900, 1500, n_drops),
                  rng.uniform(0.25, 0.7, n_drops)]
    specks = np.c_[rng.uniform(0, W, 70), rng.uniform(0, H, 70), rng.uniform(1.5, 4.5, 70),
                   rng.uniform(0, 6.28, 70), rng.uniform(-6, 6, 70), rng.uniform(-14, -4, 70)]
    # where the lanterns are (bright warm pixels) for flicker
    arr = np.asarray(base).astype(np.float32) / 255
    warm_mask = np.clip((arr[..., 0] - arr[..., 2] - 0.25) * 3, 0, 1) * (arr.max(-1) > 0.6)
    warm_mask = np.asarray(Image.fromarray((warm_mask * 255).astype(np.uint8))
                           .filter(ImageFilter.GaussianBlur(6))).astype(np.float32)[..., None] / 255
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset",
                           "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    n = int(seconds * FPS)
    for i in range(n):
        t = i / FPS
        u = 0.5 - 0.5 * math.cos(math.pi * i / max(n - 1, 1))
        z = 1.0 + 0.08 * u
        cw, ch = big.width / (1.12 / 1.0) / z, big.height / (1.12 / 1.0) / z
        cx, cy = big.width / 2 + 6 * u, big.height / 2 - 4 * u
        fr = big.transform((W, H), Image.EXTENT, (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2),
                           Image.BICUBIC)
        a = np.asarray(fr).astype(np.float32) / 255
        flick = 1 + 0.06 * math.sin(t * 13.0) * math.sin(t * 5.3 + 1)
        a = a * (1 + (flick - 1) * warm_mask[: a.shape[0], : a.shape[1]])
        a = bloom(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)))
        a = grade(a)
        img = Image.fromarray((a * 255).astype(np.uint8))
        # rain
        rain = Image.new("L", (W, H), 0)
        rd = ImageDraw.Draw(rain)
        for x, y0, ln, sp, al in drops:
            y = (y0 + sp * t) % (2 * H) - H * 0.5
            x2 = x - ln * 0.12
            rd.line((x, y, x2, y + ln), fill=int(al * 150), width=1)
        rain = rain.filter(ImageFilter.GaussianBlur(0.6))
        img.paste((200, 215, 240), (0, 0), rain)
        # drifting glowing specks (bokeh)
        glow = Image.new("RGB", (W, H), (0, 0, 0))
        gd = ImageDraw.Draw(glow)
        for x, y, r, ph, vx, vy in specks:
            px = (x + vx * t + 8 * math.sin(t * 0.8 + ph)) % W
            py = (y + vy * t) % H
            k = 0.5 + 0.5 * math.sin(t * 2 + ph)
            col = (int(255 * k), int(170 * k), int(70 * k))
            gd.ellipse((px - r, py - r, px + r, py + r), fill=col)
        glow = glow.filter(ImageFilter.GaussianBlur(2.2))
        g = np.asarray(glow).astype(np.float32)
        out_a = np.clip(np.asarray(img).astype(np.float32) + g * 0.9, 0, 255)
        # fade in/out
        f = min(1.0, t / 0.5, (seconds - t) / 0.5)
        ff.stdin.write((out_a * max(f, 0)).astype(np.uint8).tobytes())
    ff.stdin.close()
    ff.wait()
    print("[post] wrote", out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 5.0)
