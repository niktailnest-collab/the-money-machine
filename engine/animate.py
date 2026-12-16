"""Picture and music building blocks shared by the film cutter (studio/film.py) and engine/ep1.py.

- Shot / Effects: depth-based parallax camera moves, gentle 'breathing' sway, rain, embers, dust motes, mist,
  flickering warm light, soft bloom
- grade: one shared colour grade, film grain
- note / piano / pad: the instruments of the original synthesised music (studio/looks.py can swap them)
"""
import math
import os

import cv2
import numpy as np
from PIL import Image

SR = 48000


# ------------------------------------------------------------------ music (original, synthesised)
def note(m):
    return 440 * 2 ** ((m - 69) / 12)


def piano(m, dur, vel=0.5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = note(m)
    s = np.zeros(n)
    for h, amp in ((1, 1.0), (2, 0.45), (3, 0.22), (4, 0.12), (5, 0.06)):
        s += amp * np.sin(2 * np.pi * f * h * t * (1 + 0.0004 * h)) * np.exp(-t * (1.2 + h * 0.9))
    att = np.minimum(1, t / 0.005)
    return s * att * vel * 0.35


def pad(ms, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for m in ms:
        for d in (-0.08, 0, 0.08):
            s += np.sin(2 * np.pi * note(m) * 2 ** (d / 12) * t)
    env = np.minimum(1, t / 1.2) * np.minimum(1, (dur - t) / 1.2)
    return s * env / (len(ms) * 3) * 0.25


# ------------------------------------------------------------------ picture
class Shot:
    def __init__(self, spec, img_path, depth_path, W, H):
        self.spec = spec
        img = Image.open(img_path).convert("RGB")
        # work canvas a bit larger than output for camera moves
        self.cw, self.ch = int(W * 1.25), int(H * 1.25)
        self.img = np.asarray(img.resize((self.cw, self.ch), Image.LANCZOS)).astype(np.float32) / 255
        if depth_path and os.path.exists(depth_path):
            d = np.asarray(Image.open(depth_path).convert("L").resize((self.cw, self.ch), Image.BICUBIC))
            d = d.astype(np.float32) / 255
        else:  # fallback: lower part of the frame is nearer
            d = np.tile(np.linspace(0.2, 0.9, self.ch)[:, None], (1, self.cw)).astype(np.float32)
        d = cv2.GaussianBlur(d, (0, 0), 6)
        self.depth = (d - d.min()) / (d.max() - d.min() + 1e-6)
        lum = self.img.max(-1)
        warm = np.clip((self.img[..., 0] - self.img[..., 2]) * 2.5, 0, 1) * np.clip((lum - 0.45) * 3, 0, 1)
        self.warm = cv2.GaussianBlur(warm, (0, 0), 10)[..., None]
        yy, xx = np.mgrid[0:self.ch, 0:self.cw].astype(np.float32)
        self.xx, self.yy = xx, yy

    def frame(self, u, t, W, H):
        z0, z1, px0, px1, py0, py1 = self.spec["cam"]
        e = 0.5 - 0.5 * math.cos(math.pi * min(max(u, 0), 1))
        z = z0 + (z1 - z0) * e
        px = (px0 + (px1 - px0) * e) * W
        py = (py0 + (py1 - py0) * e) * H
        d = self.depth
        # parallax: near pixels shift more with the pan; dolly zoom pushes near pixels outward
        strength = 1.0 + (z - 1.0) * 0.9
        sway = 1.6 * math.sin(t * 1.3) * (d > 0.6)
        mx = self.xx - px * (d - 0.4) * 0.9 + sway
        my = self.yy - py * (d - 0.4) * 0.9
        cx, cy = self.cw / 2, self.ch / 2
        zf = 1.0 + (strength - 1.0) * (0.6 + 0.8 * d)
        mx = cx + (mx - cx) / zf
        my = cy + (my - cy) / zf
        warped = cv2.remap(self.img, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        x0, y0 = (self.cw - W) // 2, (self.ch - H) // 2
        out = warped[y0:y0 + H, x0:x0 + W]
        warm = self.warm[y0:y0 + H, x0:x0 + W]
        return out, warm, d[y0:y0 + H, x0:x0 + W]


class Effects:
    def __init__(self, W, H, seed=5):
        self.W, self.H = W, H
        r = np.random.default_rng(seed)
        self.rain = [np.c_[r.uniform(0, W, n), r.uniform(0, H, n), r.uniform(*ln, n), r.uniform(*sp, n)]
                     for n, ln, sp in ((500, (20, 40), (1500, 2000)), (160, (60, 110), (2600, 3400)))]
        self.embers = np.c_[r.uniform(0, W, 90), r.uniform(0, H, 90), r.uniform(1.5, 4, 90),
                            r.uniform(0, 6.3, 90), r.uniform(30, 90, 90)]
        self.dust = np.c_[r.uniform(0, W, 80), r.uniform(0, H, 80), r.uniform(1, 3, 80), r.uniform(0, 6.3, 80)]
        # rain: two pre-drawn layers that scroll (fast), far = fine and slow, near = bold and fast
        self.rain_tex = []
        for n, ln, th, al, sp in ((900, (20, 40), 1, 0.22, 1700), (220, (60, 110), 2, 0.35, 3000)):
            tex = np.zeros((2 * H, W + 200), np.float32)
            for _ in range(n):
                x, y, l = r.uniform(0, W + 200), r.uniform(0, 2 * H), r.uniform(*ln)
                cv2.line(tex, (int(x), int(y)), (int(x - l * 0.08), int(y + l)), al, th, cv2.LINE_AA)
            tex = cv2.GaussianBlur(tex, (0, 0), 0.8)
            self.rain_tex.append((np.concatenate([tex, tex], 0), sp))
        mist = cv2.resize(r.random((12, 20)).astype(np.float32), (W * 2, H), interpolation=cv2.INTER_CUBIC)
        self.mist = cv2.GaussianBlur(mist, (0, 0), 40)

    def apply(self, img, warm, depth, t, fx):
        W, H = self.W, self.H
        if "flicker" in fx:
            f = 0.07 * math.sin(t * 11) * math.sin(t * 4.1 + 1.3) + 0.03 * math.sin(t * 23)
            img = img * (1 + f * warm)
        if "rain" in fx or "glow" in fx:
            off = int(t * 18) % W
            m = self.mist[:, off:off + W]
            if m.shape[1] < W:
                m = np.concatenate([m, self.mist[:, : W - m.shape[1]]], 1)
            img = img + (m[..., None] * 0.06 * (1 - depth[..., None])) * np.array([0.6, 0.7, 0.9], np.float32)
        if "glow" in fx or "flicker" in fx:
            small = cv2.resize(np.clip(img - 0.62, 0, 1).astype(np.float32), (W // 4, H // 4),
                               interpolation=cv2.INTER_AREA)
            bloom = cv2.GaussianBlur(small, (0, 0), 4.5) * 0.9 + cv2.GaussianBlur(small, (0, 0), 12) * 0.8
            img = img + cv2.resize(bloom, (W, H), interpolation=cv2.INTER_LINEAR)
        if "rain" in fx:
            layer = np.zeros((H, W), np.float32)
            for tex, sp in self.rain_tex:
                off = int(sp * t) % (2 * H)
                layer += tex[2 * H - off: 3 * H - off, 100:100 + W]
            img = img + layer[..., None] * np.array([0.75, 0.82, 0.95], np.float32)
        if "embers" in fx:
            em = np.zeros((H, W), np.float32)
            for x, y, r, ph, sp in self.embers:
                yy = (y - sp * t) % H
                xx = x + 25 * math.sin(t * 0.9 + ph)
                a = 0.5 + 0.5 * math.sin(t * 6 + ph * 3)
                cv2.circle(em, (int(xx), int(yy)), int(r), a, -1, cv2.LINE_AA)
            em = cv2.GaussianBlur(em, (0, 0), 1.2) + cv2.GaussianBlur(em, (0, 0), 6) * 1.5
            img = img + em[..., None] * np.array([1.0, 0.55, 0.15], np.float32)
        if "dust" in fx:
            du = np.zeros((H, W), np.float32)
            for x, y, r, ph in self.dust:
                xx = (x + 12 * t + 20 * math.sin(t * 0.4 + ph)) % W
                yy = (y + 8 * math.sin(t * 0.3 + ph * 2)) % H
                cv2.circle(du, (int(xx), int(yy)), int(r), 0.5 + 0.5 * math.sin(t + ph), -1, cv2.LINE_AA)
            du = cv2.GaussianBlur(du, (0, 0), 1.5) * warm[..., 0] * 2.5
            img = img + du[..., None] * np.array([1.0, 0.85, 0.6], np.float32)
        return img


def grade(img, vig, grain):
    lum = img.mean(-1, keepdims=True)
    img = img + np.array([0.0, 0.015, 0.045], np.float32) * (1 - lum) ** 2      # cool shadows
    img = img * np.array([1.03, 1.0, 0.96], np.float32)                          # warm overall
    grey = img.mean(-1, keepdims=True)
    img = grey + (img - grey) * 1.08
    img = img / (1 + 0.25 * np.clip(img - 0.8, 0, None))             # soft highlight roll-off
    return np.clip(img * vig + grain, 0, 1)
