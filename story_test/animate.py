"""Bring the painted shots to life and cut the story together.

- depth-based parallax camera moves (near things move more than far things)
- gentle 'breathing' sway in the foreground
- rain, embers, dust motes, drifting mist, flickering warm light, soft bloom
- one shared colour grade, film grain, cinematic bars, storybook subtitles
- narrator voice (Kokoro), original music, rain/fire ambience, mixed to -14 LUFS

python animate.py <paint_dir> <out_dir> <kokoro.onnx> <voices.bin> [--pick s01_town=1 ...] [--w 1920]
"""
import argparse
import json
import math
import os
import subprocess
import sys
import time

import cv2
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from story import SHOTS  # noqa: E402

FPS = 24
SR = 48000
XFADE = 0.7


# ------------------------------------------------------------------ voice
def make_voice(shots, model, voices, out_dir):
    from kokoro_onnx import Kokoro
    k = Kokoro(model, voices)
    clips = []
    for s in shots:
        a, sr = k.create(s["text"], voice="af_heart", speed=0.88, lang="en-us")
        a = np.asarray(a, np.float32)
        idx = np.where(np.abs(a) > 0.01)[0]
        a = a[max(0, idx[0] - 600): idx[-1] + 2400]
        # 24k -> 48k
        a = np.interp(np.arange(len(a) * 2) / 2, np.arange(len(a)), a).astype(np.float32)
        clips.append(a)
    return clips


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


def music(total, hope_at):
    """Sad A-minor piano first, warm C-major after the idea moment."""
    out = np.zeros((int(total * SR) + SR * 4, 2))
    sad = [[45, 57, 60, 64], [41, 53, 57, 60], [48, 55, 60, 64], [43, 55, 59, 62]]
    happy = [[48, 55, 64, 67], [43, 55, 62, 67], [45, 57, 64, 69], [41, 53, 65, 69]]
    bar = 2.6
    t = 0.0
    k = 0
    rng = np.random.default_rng(3)
    while t < total:
        prog = happy if t >= hope_at else sad
        ch = prog[k % 4]
        s = int(t * SR)
        p = pad(ch, bar + 1.2)
        out[s:s + len(p)] += p[:, None]
        # broken-chord piano
        pat = [0, 2, 3, 1, 2, 3] if t >= hope_at else [0, 2, 3, 2]
        step = bar / len(pat)
        for j, idx in enumerate(pat):
            m = ch[idx] + 12
            pn = piano(m, 2.5, 0.45 + 0.1 * rng.random())
            st = int((t + j * step) * SR)
            pan = 0.35 + 0.3 * rng.random()
            e = min(len(out), st + len(pn))
            out[st:e, 0] += pn[: e - st] * (1 - pan)
            out[st:e, 1] += pn[: e - st] * pan
        if t >= hope_at:  # low warm bass note on each bar
            b = piano(ch[0] - 12, bar, 0.5)
            out[s:s + len(b)] += b[:, None] * 0.6
        t += bar
        k += 1
    out = out[: int(total * SR)]
    fo = int(2.5 * SR)
    out[-fo:] *= np.linspace(1, 0, fo)[:, None]
    out[: SR] *= np.linspace(0, 1, SR)[:, None]
    return out / (np.abs(out).max() + 1e-9)


def ambience(kind, n, rng):
    noise = rng.normal(0, 1, n)
    if kind == "rain":
        # filtered noise + random droplet ticks
        x = cv2.GaussianBlur(noise.reshape(1, -1).astype(np.float32), (0, 0), 1.2).ravel()
        drops = np.zeros(n)
        for p in rng.integers(0, n, n // 900):
            ln = 200
            drops[p:p + ln] += rng.normal(0, 1, len(drops[p:p + ln])) * np.exp(-np.arange(len(drops[p:p + ln])) / 40)
        return x * 0.10 + drops * 0.05
    if kind == "fire":
        x = cv2.GaussianBlur(noise.reshape(1, -1).astype(np.float32), (0, 0), 25).ravel() * 0.6
        crack = np.zeros(n)
        for p in rng.integers(0, n, n // 6000):
            ln = 300
            seg = crack[p:p + ln]
            crack[p:p + ln] += rng.normal(0, 1, len(seg)) * np.exp(-np.arange(len(seg)) / 30)
        return x * 0.05 + crack * 0.09
    return cv2.GaussianBlur(noise.reshape(1, -1).astype(np.float32), (0, 0), 8).ravel() * 0.03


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paint_dir")
    ap.add_argument("out_dir")
    ap.add_argument("model")
    ap.add_argument("voices")
    ap.add_argument("--pick", nargs="*", default=[])
    ap.add_argument("--w", type=int, default=1920)
    a = ap.parse_args()
    W, H = a.w, a.w * 9 // 16
    os.makedirs(a.out_dir, exist_ok=True)
    picks = dict(p.split("=") for p in a.pick)
    t0 = time.time()
    voice = make_voice(SHOTS, a.model, a.voices, a.out_dir)
    # timing: each shot lasts at least its narration + breathing room
    starts, t = [], 0.0
    for s, v in zip(SHOTS, voice):
        s["len"] = max(s["dur"], len(v) / SR + 1.6)
        starts.append(t)
        t += s["len"] - XFADE
    total = t + XFADE + 0.8
    shots = []
    for s in SHOTS:
        v = picks.get(s["id"], "0")
        base = os.path.join(a.paint_dir, f"{s['id']}_v{v}")
        shots.append(Shot(s, base + ".png", base + "_depth.png", W, H))
    fx = Effects(W, H)
    yy, xx = np.mgrid[0:H, 0:W]
    dd = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    vig = (1 - 0.35 * np.clip(dd - 0.45, 0, 1) ** 1.4)[..., None].astype(np.float32)
    rng = np.random.default_rng(2)
    grains = [rng.normal(0, 0.012, (H, W, 1)).astype(np.float32) for _ in range(6)]
    bar = int(H * 0.09)
    font = ImageFont.truetype(os.path.join(HERE, "assets", "Lora-Italic-Variable.ttf"), int(H * 0.036))
    silent = os.path.join(a.out_dir, "silent.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                           "-crf", "17", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    n = int(total * FPS)
    for i in range(n):
        t = i / FPS
        layers = []
        for k, (s, st) in enumerate(zip(shots, starts)):
            ln = s.spec["len"]
            if st - 1e-6 <= t < st + ln:
                u = (t - st) / ln
                img, warm, depth = s.frame(u, t, W, H)
                img = fx.apply(img, warm, depth, t, s.spec["fx"])
                w = min(1.0, (t - st) / XFADE) if k > 0 else 1.0
                layers.append((img, w))
        if not layers:
            frame = np.zeros((H, W, 3), np.float32)
        else:
            frame = layers[0][0]
            for img, w in layers[1:]:
                frame = frame * (1 - w) + img * w
        frame = grade(frame, vig, grains[i % 6])
        f = min(1.0, t / 1.0, (total - t) / 1.2)
        frame = frame * max(f, 0)
        frame[:bar] = 0
        frame[H - bar:] = 0
        out = Image.fromarray((frame * 255).astype(np.uint8))
        # storybook subtitle for the current narration
        for k, (s, st) in enumerate(zip(SHOTS, starts)):
            vs = st + 0.5
            ve = vs + len(voice[k]) / SR + 0.3
            if vs <= t < ve:
                al = min(1, (t - vs) / 0.3, (ve - t) / 0.3)
                d = ImageDraw.Draw(out)
                txt = s["text"]
                tw = d.textlength(txt, font=font)
                if tw > W * 0.9:
                    words = txt.split()
                    half = len(words) // 2
                    lines = [" ".join(words[:half]), " ".join(words[half:])]
                else:
                    lines = [txt]
                for j, line in enumerate(lines):
                    lw = d.textlength(line, font=font)
                    y = H - bar - int(H * 0.06) * (len(lines) - j) - int(H * 0.012)
                    c = int(240 * al)
                    d.text(((W - lw) / 2, y), line, font=font, fill=(c, int(c * 0.93), int(c * 0.82)),
                           stroke_width=3, stroke_fill=(int(20 * al), int(14 * al), int(10 * al)))
        ff.stdin.write(out.tobytes())
        if i % (FPS * 4) == 0:
            print(f"[anim] {t:.1f}/{total:.1f}s  {time.time() - t0:.0f}s", flush=True)
            out.save(os.path.join(a.out_dir, f"preview_{i:05d}.jpg"), quality=88)
    ff.stdin.close()
    ff.wait()
    # ---------------- sound
    N = int(total * SR)
    mix = np.zeros((N, 2), np.float32)
    hope = starts[5]
    mus = music(total, hope)
    duck = np.full(N, 0.32, np.float32)
    for k, v in enumerate(voice):
        vs = int((starts[k] + 0.5) * SR)
        e = min(N, vs + len(v))
        mix[vs:e] += v[: e - vs, None] * 1.0
        duck[max(0, vs - SR // 4):min(N, e + SR // 3)] = 0.16
    duck = np.convolve(duck, np.ones(SR // 3) / (SR // 3), mode="same")
    mix += mus[:N] * duck[:, None] * 0.9
    r = np.random.default_rng(9)
    for k, s in enumerate(SHOTS):
        st, en = int(starts[k] * SR), int((starts[k] + s["len"]) * SR)
        en = min(en, N)
        kind = "rain" if "rain" in s["fx"] else ("fire" if "embers" in s["fx"] or "flicker" in s["fx"] else "room")
        amb = ambience(kind, en - st, r)
        env = np.minimum(1, np.minimum(np.arange(en - st), np.arange(en - st)[::-1]) / (XFADE * SR))
        mix[st:en, 0] += amb * env
        mix[st:en, 1] += np.roll(amb, 300) * env
    mix = np.clip(mix, -0.98, 0.98)
    wav = os.path.join(a.out_dir, "mix.wav")
    sf.write(wav, mix, SR)
    final = os.path.join(a.out_dir, "the_lantern_maker.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-af",
                    "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", final], check=True)
    json.dump({"seconds": round(total, 1), "frames": n, "render_seconds": round(time.time() - t0, 1)},
              open(os.path.join(a.out_dir, "anim_stats.json"), "w"))
    print("[anim] done", final, round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
