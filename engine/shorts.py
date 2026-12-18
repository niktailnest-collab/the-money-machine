"""Vertical Shorts (1080x1920) helpers for Money & Machines, used by studio/trailer.py.

Big word-group captions, a hook line at the top, a closing card, face-centred 9:16 framing, the video writer and the
final loudness-normalised mux. (The first episode's hand-made Short builders live only in git history.)
"""
import os
import subprocess
import sys

import cv2
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
W, H, FPS, SR = 1080, 1920, 24, 48000
os.environ.setdefault("FAST", "0")
from ep1 import FONT_B, FONT_M, font  # noqa: E402


# ------------------------------------------------------------------ drawing
def wrap(d, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def caption_groups(text, vs, ve, n=3):
    words = text.split()
    groups = [words[i:i + n] for i in range(0, len(words), n)]
    if len(groups) > 1 and len(groups[-1]) == 1:
        groups[-2] += groups.pop()
    tot = sum(len(g) for g in groups)
    out, t = [], vs
    for g in groups:
        d = (ve - vs) * len(g) / tot
        out.append((t, t + d, " ".join(g)))
        t += d
    return out


def draw_caption(img, text, color=(255, 255, 255), y=H * 0.70):
    if y is None:
        y = H * 0.70
    d = ImageDraw.Draw(img)
    f = font(FONT_B, 92)
    for i, ln in enumerate(wrap(d, text.upper(), f, W * 0.86)):
        tw = d.textlength(ln, font=f)
        d.text(((W - tw) / 2, y + i * 104), ln, font=f, fill=color, stroke_width=9, stroke_fill=(10, 8, 12))


def draw_hook(img, text, alpha=1.0):
    d = ImageDraw.Draw(img, "RGBA")
    f = font(FONT_B, 62)
    lines = wrap(d, text, f, W * 0.86)
    y = 150
    for i, ln in enumerate(lines):
        tw = d.textlength(ln, font=f)
        d.rounded_rectangle([(W - tw) / 2 - 22, y + i * 78 - 8, (W + tw) / 2 + 22, y + i * 78 + 70], radius=18,
                            fill=(250, 244, 230, int(235 * alpha)))
        d.text(((W - tw) / 2, y + i * 78), ln, font=f, fill=(25, 20, 30, int(255 * alpha)))


def end_card(base, line1, line2):
    img = Image.fromarray((base * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(24))
    img = Image.blend(img, Image.new("RGB", (W, H), (8, 9, 14)), 0.55)
    d = ImageDraw.Draw(img)
    f1, f2 = font(FONT_B, 88), font(FONT_M, 50)
    for i, ln in enumerate(wrap(d, line1, f1, W * 0.86)):
        tw = d.textlength(ln, font=f1)
        d.text(((W - tw) / 2, H * 0.38 + i * 100), ln, font=f1, fill=(255, 226, 180))
    tw = d.textlength(line2, font=f2)
    d.text(((W - tw) / 2, H * 0.58), line2, font=f2, fill=(235, 230, 220))
    return img


def blurred_bg(frame):
    """Fill the vertical frame with a soft, darker blow-up of the picture."""
    h, w = frame.shape[:2]
    s = max(W / w, H / h)
    big = cv2.resize(frame, (int(w * s) + 2, int(h * s) + 2))
    y0, x0 = (big.shape[0] - H) // 2, (big.shape[1] - W) // 2
    big = big[y0:y0 + H, x0:x0 + W]
    return cv2.GaussianBlur(big, (0, 0), 28) * 0.45


def place(frame, mode, cx=0.5):
    """16:9 picture into 9:16: 'full' = whole width over a blurred background; 'crop' = 4:5 window around cx."""
    out = blurred_bg(frame)
    h, w = frame.shape[:2]
    if mode == "call":  # split-screen call from the long video: stack the two panels, one above the other
        sc = w / 1920
        cy = (0.47 * 1080 - int(1080 * 0.09)) * sc
        for k, cx in enumerate((0.27, 0.73)):
            x0, y0 = int((cx * 1920 - 446) * sc), int(cy - 345 * sc)
            pan = frame[max(y0, 0):y0 + int(690 * sc), max(x0, 0):x0 + int(892 * sc)]
            pan = cv2.resize(pan, (W, 810), interpolation=cv2.INTER_CUBIC)
            y = 40 + k * 810
            out[y:y + 810] = pan
        return out
    if mode == "full":
        nh = int(h * W / w)
        pic = cv2.resize(frame, (W, nh), interpolation=cv2.INTER_AREA)
        y = int(H * 0.44 - nh / 2)
        out[y:y + nh] = pic
    elif mode == "square":  # no face to follow: the middle of the picture as a large square (the whole scene
        side = min(h, w)    # stays readable, nothing is cut to a sliver), over its own blurred background
        x0 = int(min(max(cx * w - side / 2, 0), w - side))
        pic = cv2.resize(frame[:, x0:x0 + side], (W, W), interpolation=cv2.INTER_LANCZOS4)
        y = int(H * 0.42 - W / 2)
        out[y:y + W] = pic
    else:  # 'crop': a true full-screen 9:16 window, the whole height of the picture, centred on cx (a face)
        cw = int(round(h * W / H))
        x0 = int(min(max(cx * w - cw / 2, 0), w - cw))
        pic = cv2.resize(frame[:, x0:x0 + cw], (W, H), interpolation=cv2.INTER_LANCZOS4)
        soft = cv2.GaussianBlur(pic, (0, 0), 2.0)
        out = np.clip(cv2.addWeighted(pic, 1.45, soft, -0.45, 0), 0, 1)  # gentle sharpen after the blow-up
    return out


_CASC = None


def face_cx(frame):
    """Centre (0-1 of the width) of the biggest anime face in a frame, or None. frame: float RGB 0-1."""
    global _CASC
    if _CASC is None:
        _CASC = cv2.CascadeClassifier(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                                   "assets", "lbpcascade_animeface.xml"))
    g = cv2.cvtColor((frame * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    for hh, mn in ((480, 3), (640, 3), (360, 2)):  # a few sizes: close-ups and small faces need different ones
        s = hh / g.shape[0]
        gg = cv2.equalizeHist(cv2.resize(g, None, fx=s, fy=s))
        # padding on top: close-ups often cut the forehead, and the detector needs the whole head shape
        gg = cv2.copyMakeBorder(gg, int(hh * 0.3), 0, 0, 0, cv2.BORDER_REPLICATE)
        faces = _CASC.detectMultiScale(gg, 1.05, mn, minSize=(30, 30))
        if len(faces):
            x, y, fw, fh = max(faces, key=lambda f: f[2] * f[3])
            return (x + fw / 2) / gg.shape[1]
    return None


class Writer:
    def __init__(self, path):
        self.p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                   "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset",
                                   "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)

    def write(self, img):
        self.p.stdin.write(img.convert("RGB").tobytes())

    def close(self):
        self.p.stdin.close()
        self.p.wait()


def finish(silent, mix, out):
    wav = out + ".wav"
    sf.write(wav, np.clip(mix, -0.98, 0.98), SR)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-af",
                    "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", out], check=True)
    os.remove(wav)
