"""Cut the moving tests for the two chosen styles.

python anime_paper.py <kaggle_out_dir> <out_dir> <kokoro.onnx> <voices.bin> <rhubarb> [face_landmarker.task]

anime: depth parallax on stills, AI motion clips, a talking close-up (LivePortrait, if LP_DIR is set),
       rain, light flicker, bloom, letterbox, subtitles, narrator + character voice, music, rain sound.
paper: layered paper diorama with strong depth parallax, light glowing through paper, drifting dust.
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
from animate import Effects, Shot, ambience, grade, music  # noqa: E402

W, H, FPS, SR = 1920, 1080, 24, 48000
# reframe shots that came out with a problem (an5: a second boy appeared on the left)
CROP = {"an5_sunrise": (0.47, 0.16, 1.0, 0.76)}
# face boxes (x, y, w, h in the 1344x768 painting) for anime close-ups MediaPipe can't detect.
# Test only: production needs an anime face detector with a business-friendly licence.
FACE_BOX = {"an3_close": (692, 82, 369, 369)}
VOICE = {"narrator": ("af_heart", 0.92), "dev": ("am_michael", 0.95)}
FILMS = {
    "anime": [  # shot, speaker, line, camera (z0, z1, px0, px1, py0, py1), effects
        ("an1_city", "narrator", "Two in the morning. A small apartment, in a very big city.",
         (1.0, 1.12, -0.02, 0.02, 0.0, 0.0), ["rain", "glow", "flicker"]),
        ("an2_desk", "narrator", "Dev had one idea... and forty-one reasons to give up.",
         (1.0, 1.06, 0.0, 0.0, 0.0, 0.0), ["glow", "flicker"]),
        ("an3_close", "dev", "If this works... I never have to go back to that office.",
         (1.02, 1.08, 0.0, 0.0, 0.0, 0.0), ["glow", "dust"]),
        ("an4_walk", "narrator", "So he kept going. Night after night.",
         (1.0, 1.05, 0.0, 0.0, 0.0, 0.0), ["rain", "glow"]),
        ("an5_sunrise", "narrator", "Until one morning... the first payment arrived.",
         (1.0, 1.06, 0.0, 0.0, 0.0, 0.0), ["glow", "dust"]),
    ],
    "paper": [
        ("pc1_city", "narrator", "Every city is full of people with an idea.",
         (1.0, 1.1, -0.05, 0.05, 0.0, 0.0), ["glow", "flicker", "dust"]),
        ("pc2_room", "narrator", "Most of them... never build it.",
         (1.12, 1.0, 0.04, -0.04, 0.0, 0.0), ["glow", "flicker", "dust"]),
        ("pc3_dawn", "narrator", "The ones who do... change everything.",
         (1.0, 1.1, 0.0, 0.0, 0.03, -0.03), ["glow", "dust"]),
    ],
}


def tts(lines, model, voices, rhubarb, tmp):
    from kokoro_onnx import Kokoro
    k = Kokoro(model, voices)
    out = []
    for i, (_s, spk, text, *_r) in enumerate(lines):
        v, sp = VOICE[spk]
        a, sr = k.create(text, voice=v, speed=sp, lang="en-us")
        a = np.asarray(a, np.float32)
        idx = np.where(np.abs(a) > 0.01)[0]
        a = a[max(0, idx[0] - 600): idx[-1] + 2400]
        cues = []
        if spk != "narrator" and rhubarb:
            wav = os.path.join(tmp, f"l{i}.wav")
            sf.write(wav, a, sr)
            open(wav + ".txt", "w").write(text)
            cues = json.loads(subprocess.run([rhubarb, "-f", "json", "-d", wav + ".txt", "-r", "phonetic", wav],
                                             capture_output=True, text=True, check=True).stdout)["mouthCues"]
        out.append((np.interp(np.arange(len(a) * 2) / 2, np.arange(len(a)), a).astype(np.float32), cues))
    return out


def crop_arr(a, box):
    if not box:
        return a
    h, w = a.shape[:2]
    x0, y0, x1, y1 = box
    return a[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]


def read_video(path, size, box=None):
    cap, frs = cv2.VideoCapture(path), []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        f = crop_arr(cv2.cvtColor(f, cv2.COLOR_BGR2RGB), box)
        frs.append(cv2.resize(f, size, interpolation=cv2.INTER_CUBIC))
    return frs


def prepare_crops(kdir, tmp):
    """Write cropped copies of the still and depth for reframed shots; return the folder to read from."""
    import shutil
    os.makedirs(tmp, exist_ok=True)
    for f in os.listdir(kdir):
        src = os.path.join(kdir, f)
        if os.path.isfile(src):
            shutil.copy(src, os.path.join(tmp, f))
    for sid, box in CROP.items():
        for suffix in ("", "_depth"):
            p = os.path.join(kdir, f"{sid}{suffix}.png")
            if os.path.exists(p):
                im = Image.open(p)
                w, h = im.size
                im.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h))).save(
                    os.path.join(tmp, f"{sid}{suffix}.png"))
    return tmp


def make(film, kdir, out_dir, model, voices, rhubarb, face_model):
    lines = FILMS[film]
    clips = tts(lines, model, voices, rhubarb, out_dir)
    starts, t = [], 0.8
    for a, _ in clips:
        starts.append(t)
        t += len(a) / SR + (1.1 if film == "paper" else 0.8)
    total = t + 1.4
    xf = 0.7
    bounds = [(0.0 if i == 0 else starts[i] - 0.5, starts[i + 1] - 0.5 if i + 1 < len(starts) else total)
              for i in range(len(starts))]
    shots, videos, talk = [], {}, {}
    for i, (sid, spk, text, cam, fx) in enumerate(lines):
        spec = {"cam": cam, "fx": fx, "len": bounds[i][1] - bounds[i][0]}
        shots.append(Shot(spec, os.path.join(kdir, f"{sid}.png"), os.path.join(kdir, f"{sid}_depth.png"), W, H))
        mp4 = os.path.join(kdir, f"{sid}_motion.mp4")
        if os.path.exists(mp4):
            videos[i] = read_video(mp4, (shots[-1].cw, shots[-1].ch), CROP.get(sid))
    # talking close-up with LivePortrait (whole face moves), if available
    if os.environ.get("LP_DIR") and face_model:
        from lp_talk import Talker, controls
        talker = Talker(face_model)
        for i, (sid, spk, text, cam, fx) in enumerate(lines):
            if spk == "narrator":
                continue
            img = np.asarray(Image.open(os.path.join(kdir, f"{sid}.png")).convert("RGB"))
            if not talker.prepare(img, FACE_BOX.get(sid)):
                print(f"[film] no face found in {sid}", flush=True)
                continue
            a, b = bounds[i]
            frs = []
            for j in range(int((b - a + xf) * FPS) + 2):
                tt = a - xf + j / FPS
                c = controls(tt, starts[i], starts[i] + len(clips[i][0]) / SR, clips[i][1], "speak",
                             {"brow": 0.3}, seed=i)
                frs.append(cv2.resize(talker.frame(**c), (shots[i].cw, shots[i].ch), interpolation=cv2.INTER_CUBIC))
            talk[i] = (a - xf, frs)
            print(f"[film] talking face {sid}: {len(frs)} frames", flush=True)
    fxe = Effects(W, H)
    yy, xx = np.mgrid[0:H, 0:W]
    dd = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    vig = (1 - 0.35 * np.clip(dd - 0.45, 0, 1) ** 1.4)[..., None].astype(np.float32)
    rng = np.random.default_rng(2)
    grains = [rng.normal(0, 0.012, (H, W, 1)).astype(np.float32) for _ in range(6)]
    bar = int(H * 0.09)
    font = ImageFont.truetype(os.path.join(HERE, "assets", "Lora-Italic-Variable.ttf"), int(H * 0.036))
    silent = os.path.join(out_dir, f"{film}_silent.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                           "-crf", "18", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    for fi in range(int(total * FPS)):
        t = fi / FPS
        layers = []
        for i, (a, b) in enumerate(bounds):
            if not (a - xf <= t < b):
                continue
            sh = shots[i]
            u = (t - a) / (b - a)
            if i in talk:
                f0, frs = talk[i]
                sh_img = frs[min(max(int((t - f0) * FPS), 0), len(frs) - 1)].astype(np.float32) / 255
                sh.img = sh_img
            elif i in videos:
                frs = videos[i]
                k = min(int(max(u, 0) * (len(frs) - 1)), len(frs) - 1)
                sh.img = frs[k].astype(np.float32) / 255
            img, warm, depth = sh.frame(u, t, W, H)
            img = fxe.apply(img, warm, depth, t, sh.spec["fx"])
            w = 1.0 if i == 0 else min(1.0, max(0.0, (t - (a - xf)) / xf))
            layers.append((img, w))
        frame = layers[0][0]
        for img, w in layers[1:]:
            frame = frame * (1 - w) + img * w
        frame = grade(frame, vig, grains[fi % 6])
        frame = frame * max(min(1.0, t / 1.0, (total - t) / 1.2), 0)
        frame[:bar] = 0
        frame[H - bar:] = 0
        out = Image.fromarray((np.clip(frame, 0, 1) * 255).astype(np.uint8))
        for i, (sid, spk, text, *_r) in enumerate(lines):
            vs, ve = starts[i], starts[i] + len(clips[i][0]) / SR + 0.3
            if vs <= t < ve:
                d = ImageDraw.Draw(out)
                txt = ("" if spk == "narrator" else "DEV: ") + text
                lw = d.textlength(txt, font=font)
                col = (240, 225, 200) if spk == "narrator" else (255, 214, 150)
                d.text(((W - lw) / 2, H - bar - int(H * 0.072)), txt, font=font, fill=col, stroke_width=3,
                       stroke_fill=(20, 14, 10))
        ff.stdin.write(out.tobytes())
    ff.stdin.close()
    ff.wait()
    N = int(total * SR)
    mix = np.zeros((N, 2), np.float32)
    duck = np.full(N, 0.32, np.float32)
    for i, (a, _) in enumerate(clips):
        s = int(starts[i] * SR)
        e = min(N, s + len(a))
        mix[s:e] += a[: e - s, None]
        duck[max(0, s - SR // 4): min(N, e + SR // 3)] = 0.15
    duck = np.convolve(duck, np.ones(SR // 3) / (SR // 3), mode="same")
    mix += music(total, starts[-1] if film == "anime" else starts[-1])[:N] * duck[:, None] * 0.9
    amb = ambience("rain" if film == "anime" else "room", N, np.random.default_rng(5))
    mix[:, 0] += amb * (1.0 if film == "anime" else 2.5)
    mix[:, 1] += np.roll(amb, 300) * (1.0 if film == "anime" else 2.5)
    wav = os.path.join(out_dir, f"{film}_mix.wav")
    sf.write(wav, np.clip(mix, -0.98, 0.98), SR)
    final = os.path.join(out_dir, f"{film}_style_test.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-af",
                    "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "22", "-c:a", "aac", "-b:a", "192k", "-shortest", final], check=True)
    os.remove(silent)
    print(f"[film] {film} done: {final} ({total:.1f}s)", flush=True)


def main(kdir, out_dir, model, voices, rhubarb, face_model=None):
    os.makedirs(out_dir, exist_ok=True)
    t0 = time.time()
    kdir_c = prepare_crops(kdir, os.path.join(out_dir, "_shots"))
    for film in ("anime", "paper"):
        make(film, kdir_c, out_dir, model, voices, rhubarb if rhubarb != "-" else None, face_model)
    print(f"[film] all done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main(*sys.argv[1:7])
