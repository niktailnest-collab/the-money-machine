"""Assemble talking test v2: LivePortrait faces for on-screen lines, staged shots
for the rest, narrator, voices, rain, music, subtitles.

python talk_v2.py <shots_dir> <out_dir> <kokoro.onnx> <voices.bin> <rhubarb> <face_landmarker.task>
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
from scene_v2 import LINES, VOICE  # noqa: E402

XF = 0.45
FX = ["rain", "flicker", "glow"]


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
        open(wav + ".txt", "w").write(text)
        cues = json.loads(subprocess.run([rhubarb, "-f", "json", "-d", wav + ".txt", "-r", "phonetic", wav],
                                         capture_output=True, text=True, check=True).stdout)["mouthCues"]
        out.append((np.interp(np.arange(len(a) * 2) / 2, np.arange(len(a)), a).astype(np.float32), cues))
    return out


def main(shots_dir, out_dir, model, voices, rhubarb, face_model, W=1920):
    H = W * 9 // 16
    os.makedirs(out_dir, exist_ok=True)
    t0 = time.time()
    # if a shot failed to paint, borrow the closest similar one so the test still runs
    backup = {"s5_mira_wow": "s4_mira_listen", "s4_mira_listen": "s2_mira_ask", "s2_mira_ask": "s4_mira_listen",
              "s7_mira_smile": "s2_mira_ask", "s6_tomas_cu": "s3_tomas_back", "s1_wide": "s3_tomas_back",
              "s3_tomas_back": "s1_wide"}
    import shutil
    for sid, alt in backup.items():
        p, q = os.path.join(shots_dir, f"{sid}.png"), os.path.join(shots_dir, f"{alt}.png")
        if not os.path.exists(p) and os.path.exists(q):
            shutil.copy(q, p)
            print(f"[v2] {sid} missing, using {alt}", flush=True)
    clips = tts(model, voices, rhubarb, out_dir)
    starts, t = [], 0.6
    for a, _ in clips:
        starts.append(t)
        t += len(a) / SR + 0.55
    total = t + 1.2
    bounds = [(starts[i] - (0.6 if i == 0 else 0.3), (starts[i + 1] - 0.3) if i + 1 < len(starts) else total)
              for i in range(len(starts))]
    # ---- 1) animate the faces with LivePortrait
    from lp_talk import Talker, controls
    talker = Talker(face_model)
    face_frames = {}
    stats = {"lp_frames": 0, "lp_seconds": 0.0}
    for k, (spk, text, sid, mode, cam, extras) in enumerate(LINES):
        if not mode:
            continue
        img = np.asarray(Image.open(os.path.join(shots_dir, f"{sid}.png")).convert("RGB"))
        if not talker.prepare(img):
            print(f"[v2] no face found in {sid}; showing it still", flush=True)
            continue
        a, b = bounds[k]
        n = int(math.ceil((b - a + XF + 0.1) * FPS))
        frames = []
        ts = time.time()
        for j in range(n):
            tt = a - XF + j / FPS
            c = controls(tt, starts[k], starts[k] + len(clips[k][0]) / SR, clips[k][1], mode, extras, seed=k)
            frames.append(talker.frame(**c))
        stats["lp_frames"] += n
        stats["lp_seconds"] += time.time() - ts
        face_frames[k] = (a - XF, frames)
        cv2.imwrite(os.path.join(out_dir, f"lp_{sid}.jpg"), cv2.cvtColor(frames[len(frames) // 2], cv2.COLOR_RGB2BGR))
        print(f"[v2] {sid}: {n} face frames in {time.time() - ts:.0f}s", flush=True)
    # ---- 2) composite the whole scene
    cw, ch = int(W * 1.15), int(H * 1.15)
    stills = {}
    for spk, text, sid, *_r in LINES:
        im = Image.open(os.path.join(shots_dir, f"{sid}.png")).convert("RGB").resize((cw, ch), Image.LANCZOS)
        stills[sid] = np.asarray(im).astype(np.float32) / 255
    fx = Effects(W, H)
    yy, xx = np.mgrid[0:H, 0:W]
    dd = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    vig = (1 - 0.35 * np.clip(dd - 0.45, 0, 1) ** 1.4)[..., None].astype(np.float32)
    rng = np.random.default_rng(2)
    grains = [rng.normal(0, 0.012, (H, W, 1)).astype(np.float32) for _ in range(6)]
    depth = np.tile(np.linspace(0.2, 0.9, H)[:, None], (1, W)).astype(np.float32)
    bar = int(H * 0.09)
    font = ImageFont.truetype(os.path.join(HERE, "assets", "Lora-Italic-Variable.ttf"), int(H * 0.036))
    silent = os.path.join(out_dir, "silent.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                           "-crf", "18", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    n = int(total * FPS)
    for i in range(n):
        t = i / FPS
        layers = []
        for k, ((spk, text, sid, mode, cam, extras), (a, b)) in enumerate(zip(LINES, bounds)):
            if not (a - XF <= t < b):
                continue
            u = min(max((t - a) / (b - a), 0), 1)
            e = 0.5 - 0.5 * math.cos(math.pi * u)
            z = cam[0] + (cam[1] - cam[0]) * e
            px = cam[2] + (cam[3] - cam[2]) * e
            if k in face_frames:
                f0, frs = face_frames[k]
                fr = frs[min(max(int((t - f0) * FPS), 0), len(frs) - 1)]
                src = cv2.resize(fr, (cw, ch), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255
            else:
                src = stills[sid]
            M = cv2.getRotationMatrix2D((cw / 2, ch / 2), 0, z)
            M[0, 2] += px * W
            warped = cv2.warpAffine(src, M, (cw, ch), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            x0, y0 = (cw - W) // 2, (ch - H) // 2
            img = warped[y0:y0 + H, x0:x0 + W]
            lum = img.max(-1)
            warm = cv2.GaussianBlur(np.clip((img[..., 0] - img[..., 2]) * 2.5, 0, 1) *
                                    np.clip((lum - 0.45) * 3, 0, 1), (0, 0), 10)[..., None]
            img = fx.apply(img, warm, depth, t, FX)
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
                txt = ("" if spk == "narrator" else spk.upper() + ": ") + text
                words = txt.split()
                lines = [txt] if d.textlength(txt, font=font) < W * 0.88 else \
                    [" ".join(words[:len(words) // 2]), " ".join(words[len(words) // 2:])]
                for j, line in enumerate(lines):
                    lw = d.textlength(line, font=font)
                    y = H - bar - int(H * 0.06) * (len(lines) - j) - int(H * 0.012)
                    col = (240, 225, 200) if spk == "narrator" else ((255, 214, 150) if spk == "mira" else (190, 225, 205))
                    d.text(((W - lw) / 2, y), line, font=font, fill=col, stroke_width=3, stroke_fill=(20, 14, 10))
        ff.stdin.write(out.tobytes())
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
    mix += music(total, starts[5])[:N] * duck[:, None] * 0.9
    amb = ambience("rain", N, np.random.default_rng(4))
    mix[:, 0] += amb
    mix[:, 1] += np.roll(amb, 300)
    wav = os.path.join(out_dir, "mix.wav")
    sf.write(wav, np.clip(mix, -0.98, 0.98), SR)
    final = os.path.join(out_dir, "talking_scene_v2.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-af",
                    "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", final], check=True)
    stats["total_seconds"] = round(time.time() - t0, 1)
    stats["video_seconds"] = round(total, 1)
    stats["lp_seconds"] = round(stats["lp_seconds"], 1)
    json.dump(stats, open(os.path.join(out_dir, "stats.json"), "w"), indent=1)
    os.remove(silent)
    print("[v2] done", stats, flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:7])
