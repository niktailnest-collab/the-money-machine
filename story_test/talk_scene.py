"""Assemble the talking-scene test: characters speak with lip sync and blinks,
narrator in between, one real-motion shot, same living-painting treatment.

python talk_scene.py <kaggle_out_dir> <out_dir> <kokoro.onnx> <voices.bin> <rhubarb>
"""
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
from animate import FPS, SR, Effects, ambience, grade, music  # noqa: E402
from facerig import FaceRig, find_landmarks  # noqa: E402

FACE_MODEL = os.environ.get("FACE_MODEL", "face_landmarker.task")
OPEN = {"X": 0.0, "A": 0.05, "B": 0.3, "C": 0.6, "D": 0.95, "E": 0.55, "F": 0.35, "G": 0.25, "H": 0.55}
BROW = {"t04_mira_wow": 0.9}

VOICE = {"narrator": ("af_heart", 0.9), "mira": ("af_bella", 1.02), "tomas": ("bm_george", 0.88)}
LINES = [  # speaker, text, shot, camera (zoom0, zoom1, panx0, panx1), fx
    ("narrator", "The next evening, Mira went looking for the old lamplighter.", "t01_doorway",
     (1.0, 1.1, -0.02, 0.02), ["rain", "flicker", "glow"]),
    ("mira", "Mister Tomas? You never sell a single lamp. So how do you make any money?", "t02_mira_ask",
     (1.04, 1.1, 0.0, 0.0), ["rain", "flicker"]),
    ("tomas", "Ha! The town pays me a few coins... every single week. Just to keep the lights on.",
     "t03_tomas_answer", (1.04, 1.1, 0.0, 0.0), ["rain", "flicker"]),
    ("mira", "Every week? Even when nothing breaks?", "t04_mira_wow", (1.06, 1.14, 0.0, 0.0), ["rain", "flicker"]),
    ("tomas", "Especially then, little one.", "t05_tomas_wink", (1.04, 1.1, 0.0, 0.0), ["rain", "flicker"]),
    ("narrator", "And that... was the moment everything changed.", "t06_mira_smile",
     (1.0, 1.08, 0.0, 0.0), ["rain", "flicker", "glow"]),
]
MOUTH = {"X": "base", "A": "base", "B": "open", "C": "open", "D": "wide", "E": "open", "F": "open",
         "G": "open", "H": "open"}
XF = 0.45


def tts(model, voices, rhubarb, tmp):
    from kokoro_onnx import Kokoro
    k = Kokoro(model, voices)
    out = []
    for i, (spk, text, *_r) in enumerate(LINES):
        v, s = VOICE[spk]
        a, sr = k.create(text, voice=v, speed=s, lang="en-us")
        a = np.asarray(a, np.float32)
        idx = np.where(np.abs(a) > 0.01)[0]
        a = a[max(0, idx[0] - 600): idx[-1] + 2400]
        wav = os.path.join(tmp, f"l{i}.wav")
        sf.write(wav, a, sr)
        cues = []
        if spk != "narrator":
            open(wav + ".txt", "w").write(text)
            cues = json.loads(subprocess.run([rhubarb, "-f", "json", "-d", wav + ".txt", "-r", "phonetic", wav],
                                             capture_output=True, text=True, check=True).stdout)["mouthCues"]
        a48 = np.interp(np.arange(len(a) * 2) / 2, np.arange(len(a)), a).astype(np.float32)
        out.append((a48, cues))
    return out


class Plate:
    def __init__(self, paths, W, H):
        self.cw, self.ch = int(W * 1.15), int(H * 1.15)
        self.v = {k: np.asarray(Image.open(p).convert("RGB").resize((self.cw, self.ch), Image.LANCZOS))
                  .astype(np.float32) / 255 for k, p in paths.items()}
        base = self.v["base"]
        lum = base.max(-1)
        warm = np.clip((base[..., 0] - base[..., 2]) * 2.5, 0, 1) * np.clip((lum - 0.45) * 3, 0, 1)
        self.warm = cv2.GaussianBlur(warm, (0, 0), 10)[..., None]
        self.rig = None

    def add_rig(self):
        lm = find_landmarks((self.v["base"] * 255).astype(np.uint8), FACE_MODEL)
        if lm is not None:
            self.rig = FaceRig(self.v["base"], lm)
        return self.rig is not None

    def frame(self, key, z, px, W, H, img=None, face=None):
        src = self.v.get(key, self.v["base"]) if img is None else img
        if face is not None and self.rig is not None and img is None:
            src = self.rig.render(self.v["base"], *face)
        M = cv2.getRotationMatrix2D((self.cw / 2, self.ch / 2), 0, z)
        M[0, 2] += px * W
        warped = cv2.warpAffine(src, M, (self.cw, self.ch), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        x0, y0 = (self.cw - W) // 2, (self.ch - H) // 2
        return warped[y0:y0 + H, x0:x0 + W], self.warm[y0:y0 + H, x0:x0 + W]


def main(kdir, out_dir, model, voices, rhubarb, W=1920):
    H = W * 9 // 16
    os.makedirs(out_dir, exist_ok=True)
    t_start = time.time()
    clips = tts(model, voices, rhubarb, out_dir)
    starts, t = [], 0.6
    for a, _ in clips:
        starts.append(t)
        t += len(a) / SR + 0.55
    total = t + 1.2
    plates = []
    for spk, text, sid, cam, fx in LINES:
        paths = {"base": os.path.join(kdir, f"{sid}.png")}
        for v in ("open", "wide", "blink"):
            p = os.path.join(kdir, f"{sid}__{v}.png")
            if os.path.exists(p):
                paths[v] = p
        pl = Plate(paths, W, H)
        if spk != "narrator":
            print(f"[talk] face rig for {sid}: {pl.add_rig()}", flush=True)
        plates.append(pl)
    motion = None
    mp4 = os.path.join(kdir, "t06_motion.mp4")
    if os.path.exists(mp4):
        cap = cv2.VideoCapture(mp4)
        motion = []
        while True:
            ok, f = cap.read()
            if not ok:
                break
            f = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
            motion.append(cv2.resize(f, (plates[-1].cw, plates[-1].ch)).astype(np.float32) / 255)
    fx_eng = Effects(W, H)
    yy, xx = np.mgrid[0:H, 0:W]
    dd = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    vig = (1 - 0.35 * np.clip(dd - 0.45, 0, 1) ** 1.4)[..., None].astype(np.float32)
    rng = np.random.default_rng(2)
    grains = [rng.normal(0, 0.012, (H, W, 1)).astype(np.float32) for _ in range(6)]
    bar = int(H * 0.09)
    font = ImageFont.truetype(os.path.join(HERE, "assets", "Lora-Italic-Variable.ttf"), int(H * 0.036))
    silent = os.path.join(out_dir, "silent.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                           "-crf", "18", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    blinks = [1.3, 3.9, 6.2, 8.8, 11.5, 14.1, 16.6, 19.4, 22.0]
    n = int(total * FPS)
    shot_bounds = [(starts[i] - (0.6 if i == 0 else 0.3), (starts[i + 1] - 0.3) if i + 1 < len(starts) else total)
                   for i in range(len(starts))]
    depth_dummy = np.tile(np.linspace(0.2, 0.9, H)[:, None], (1, W)).astype(np.float32)
    for i in range(n):
        t = i / FPS
        layers = []
        for k, ((spk, text, sid, cam, fx), (a, b)) in enumerate(zip(LINES, shot_bounds)):
            if a - XF <= t < b:
                u = min(max((t - a) / (b - a), 0), 1)
                e = 0.5 - 0.5 * math.cos(math.pi * u)
                z = cam[0] + (cam[1] - cam[0]) * e
                px = cam[2] + (cam[3] - cam[2]) * e
                key = "base"
                voice, cues = clips[k]
                ls = starts[k]
                mouth = 0.0
                speaking = spk != "narrator" and ls <= t < ls + len(voice) / SR
                if speaking:
                    for dt in (0.0, -1.0 / FPS):  # average with the previous frame for smoother lips
                        for c in cues:
                            if c["start"] <= t - ls + dt < c["end"]:
                                mouth += OPEN.get(c["value"], 0.0) * 0.5
                blink = 0.0
                for bt in blinks:
                    if 0 <= t - bt < 0.16:
                        blink = 1 - abs(1 - 2 * (t - bt) / 0.16)
                brow = BROW.get(sid, 0.0) + (0.25 * max(0.0, math.sin((t - ls) * 2.2)) if speaking else 0.0)
                face = (mouth, blink, brow)
                src = None
                if sid == "t06_mira_smile" and motion:
                    fi = min(int((t - a) * 16), len(motion) - 1)  # play the 2 s clip slowed to ~3 s
                    src = motion[max(fi, 0)]
                img, warm = plates[k].frame(key, z, px, W, H, src, face)
                img = fx_eng.apply(img, warm, depth_dummy, t, fx)
                w = 1.0 if k == 0 else min(1.0, max(0.0, (t - (a - XF)) / XF))
                layers.append((img, w))
        frame = layers[0][0] if layers else np.zeros((H, W, 3), np.float32)
        for img, w in layers[1:]:
            frame = frame * (1 - w) + img * w
        frame = grade(frame, vig, grains[i % 6])
        frame = frame * max(min(1.0, t / 0.8, (total - t) / 1.0), 0)
        frame[:bar] = 0
        frame[H - bar:] = 0
        out = Image.fromarray((frame * 255).astype(np.uint8))
        for k, (spk, text, *_r) in enumerate(LINES):
            vs, ve = starts[k], starts[k] + len(clips[k][0]) / SR + 0.2
            if vs <= t < ve:
                d = ImageDraw.Draw(out)
                label = "" if spk == "narrator" else ("MIRA: " if spk == "mira" else "TOMAS: ")
                txt = label + text
                words = txt.split()
                lines = [txt] if d.textlength(txt, font=font) < W * 0.88 else \
                    [" ".join(words[:len(words) // 2]), " ".join(words[len(words) // 2:])]
                for j, line in enumerate(lines):
                    lw = d.textlength(line, font=font)
                    y = H - bar - int(H * 0.06) * (len(lines) - j) - int(H * 0.012)
                    col = (240, 225, 200) if spk == "narrator" else ((255, 214, 150) if spk == "mira" else (190, 225, 205))
                    d.text(((W - lw) / 2, y), line, font=font, fill=col, stroke_width=3, stroke_fill=(20, 14, 10))
        ff.stdin.write(out.tobytes())
        if i % (FPS * 5) == 0:
            print(f"[talk] {t:.1f}/{total:.1f}", flush=True)
    ff.stdin.close()
    ff.wait()
    N = int(total * SR)
    mix = np.zeros((N, 2), np.float32)
    duck = np.full(N, 0.3, np.float32)
    for k, (a, _) in enumerate(clips):
        s = int(starts[k] * SR)
        e = min(N, s + len(a))
        mix[s:e] += a[: e - s, None]
        duck[max(0, s - SR // 4): min(N, e + SR // 3)] = 0.14
    duck = np.convolve(duck, np.ones(SR // 3) / (SR // 3), mode="same")
    mix += music(total, starts[4])[:N] * duck[:, None] * 0.9
    amb = ambience("rain", N, np.random.default_rng(4))
    mix[:, 0] += amb
    mix[:, 1] += np.roll(amb, 300)
    wav = os.path.join(out_dir, "mix.wav")
    sf.write(wav, np.clip(mix, -0.98, 0.98), SR)
    final = os.path.join(out_dir, "talking_scene_test.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-af",
                    "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", final], check=True)
    print("[talk] done", final, round(time.time() - t_start), "s")


if __name__ == "__main__":
    main(*sys.argv[1:6])
