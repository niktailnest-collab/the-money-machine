"""5-second talking clip of the polished cartoon character.
python cartoon_clip.py <kokoro.onnx> <voices.bin> <rhubarb> <out.mp4>
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cartoon_v2 import Pose2, render  # noqa: E402

W, H, FPS = 1280, 720, 24
LINE = "Want to know how two friends in a garage built a giant company? Stay with me."
OPEN = {"X": 0, "A": 0.05, "B": 0.3, "C": 0.6, "D": 1.0, "E": 0.7, "F": 0.45, "G": 0.3, "H": 0.6}


def background():
    # soft warm studio backdrop with a floor glow, like a sticker-art sheet
    yy, xx = np.mgrid[0:H, 0:W]
    top = np.array([252, 240, 222], np.float32)
    bot = np.array([240, 214, 180], np.float32)
    k = (yy / H)[..., None]
    a = top * (1 - k) + bot * k
    d = np.sqrt(((xx - W * 0.5) / W) ** 2 + ((yy - H * 0.45) / H) ** 2)[..., None]
    a *= 1 - 0.25 * np.clip(d - 0.2, 0, 1)
    img = Image.fromarray(a.astype(np.uint8))
    dr = ImageDraw.Draw(img, "RGBA")
    for i, (x, y, r, c) in enumerate([(220, 160, 90, (246, 181, 60, 60)), (1080, 220, 120, (42, 127, 122, 45)),
                                      (1000, 560, 70, (226, 105, 79, 50)), (160, 560, 60, (42, 127, 122, 40))]):
        dr.ellipse((x - r, y - r, x + r, y + r), fill=c)
    return img.filter(ImageFilter.GaussianBlur(2))


def main(model, voices, rhubarb, out):
    from kokoro_onnx import Kokoro
    k = Kokoro(model, voices)
    audio, sr = k.create(LINE, voice="am_puck", speed=1.0, lang="en-us")
    lead = 0.5
    audio = np.concatenate([np.zeros(int(lead * sr)), audio, np.zeros(int(0.8 * sr))]).astype(np.float32)
    wav = "/tmp/cartoon_line.wav"
    sf.write(wav, audio, sr)
    open(wav + ".txt", "w").write(LINE)
    cues = json.loads(subprocess.run([rhubarb, "-f", "json", "-d", wav + ".txt", "-r", "phonetic", wav],
                                     capture_output=True, text=True, check=True).stdout)["mouthCues"]
    dur = len(audio) / sr
    bg = background()
    silent = "/tmp/cartoon_silent.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                           "-crf", "17", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    n = int(dur * FPS)
    for i in range(n):
        t = i / FPS
        p = Pose2()
        p.breath = 0.5 + 0.5 * math.sin(t * 2 * math.pi / 3.2)
        p.sway = 0.8 * math.sin(t * 2 * math.pi / 4.5)
        mouth = "X"
        for c in cues:
            if c["start"] <= t < c["end"]:
                mouth = c["value"]
        p.talk = OPEN.get(mouth, 0)
        speaking = lead < t < dur - 0.8
        p.tilt = (3 * math.sin(t * 2.4) if speaking else 0) - 2
        p.brow = 0.6 if 0.6 < t < 1.6 else (0.3 if speaking else 0)
        p.smile = 0.8 if t > dur - 1.6 else 0.55
        p.look_x = -0.3 if 2.4 < t < 3.4 else 0.0
        for bt in (1.9, 4.1, 5.6):
            if 0 <= t - bt < 0.15:
                p.blink = 1 - abs(1 - 2 * (t - bt) / 0.15)
        # subtle camera push
        z = 1.0 + 0.05 * t / dur
        fr = bg.copy()
        ch = render(p, int(680 * z))
        fr.paste(ch, (int(W * 0.5 - ch.width / 2), int(H - ch.height - 14)), ch)
        ff.stdin.write(fr.tobytes())
        if i == int(n * 0.35):
            fr.save(out.replace(".mp4", "_still.jpg"), quality=92)
    ff.stdin.close()
    ff.wait()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav,
                    "-af", "loudnorm=I=-14:TP=-1.5", "-ar", "48000", "-c:v", "copy", "-c:a", "aac",
                    "-b:a", "192k", "-shortest", out], check=True)
    print("[cartoon] wrote", out)


if __name__ == "__main__":
    main(*sys.argv[1:5])
