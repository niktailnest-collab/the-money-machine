"""Vertical Shorts (1080x1920) for Money & Machines.

python shorts.py A <long_dir> <sh1_dir> <out_dir>                 trailer cut from the long video (One Laptop v3.1)
python shorts.py B <sh1_dir> <out_dir> <rhubarb> <face_model>     AI tool short (Zapier Next Gen Zaps), host Sanne

<long_dir> holds clean_no_text.mp4, mix.wav, timeline.json from an ol3-cut release; <sh1_dir> holds the sh1 Kaggle
outputs (shots/, voice/). Big word-group captions, a hook line at the top, a closing card. Every voice line is
level-matched like the long videos.
"""
import importlib.util
import json
import os
import subprocess
import sys

import cv2
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
W, H, FPS, SR = 1080, 1920, 24, 48000
os.environ.setdefault("FAST", "0")
from animate import Effects, Shot  # noqa: E402
import ep1  # noqa: E402
from ep1 import FONT_B, FONT_M, ambience, font, lip_cues, score, sfx  # noqa: E402
from ol2 import clean_voice  # noqa: E402


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


SH = load_mod("sh1", os.path.join(ROOT, "archive", "kaggle", "sh1", "run.py"))
OL3 = load_mod("ol3d", os.path.join(ROOT, "archive", "kaggle", "ol3", "run.py"))
LINES = {l[0]: l for l in SH.LINES + OL3.LINES}


def voice(path, tempo=1.0):
    if tempo != 1.0:  # a touch faster, same pitch
        fast = path[:-4] + f"_t{tempo}.wav"
        if not os.path.exists(fast):
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-af", f"atempo={tempo}", fast],
                           check=True)
        path = fast
    a, sr = sf.read(path, dtype="float32")
    a = np.asarray(a, np.float32).reshape(-1)
    idx = np.where(np.abs(a) > 0.012)[0]
    a = a[max(0, idx[0] - int(0.03 * sr)): idx[-1] + int(0.1 * sr)]
    if sr != SR:
        a = np.interp(np.arange(int(len(a) * SR / sr)) * sr / SR, np.arange(len(a)), a).astype(np.float32)
    return clean_voice(a)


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


def draw_card(img, title, rows, alpha=1.0, y0=None, note=None):
    """A clean explainer card: title + rows (step arrows)."""
    d = ImageDraw.Draw(img, "RGBA")
    ft, fr, fn = font(FONT_B, 54), font(FONT_M, 46), font(FONT_M, 30)
    y0 = y0 or H * 0.38
    wrapped = [wrap(d, r, fr, W * 0.68)[:2] for r in rows]
    h = 110 + sum(30 + 54 * len(w) for w in wrapped) + (60 if note else 0)
    d.rounded_rectangle([W * 0.07, y0, W * 0.93, y0 + h], radius=36, fill=(12, 14, 22, int(215 * alpha)),
                        outline=(255, 200, 120, int(220 * alpha)), width=4)
    d.text((W * 0.12, y0 + 34), title, font=ft, fill=(255, 210, 140, int(255 * alpha)))
    y = y0 + 115
    for w in wrapped:
        d.ellipse([W * 0.12, y + 14, W * 0.12 + 30, y + 44], fill=(255, 196, 120, int(255 * alpha)))
        for j, ln in enumerate(w):
            d.text((W * 0.12 + 56, y + j * 54), ln, font=fr, fill=(248, 244, 236, int(255 * alpha)))
        y += 30 + 54 * len(w)
    if note:
        d.text((W * 0.12, y0 + h - 56), note, font=fn, fill=(170, 170, 180, int(255 * alpha)))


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


def to_np(img):
    return np.asarray(img.convert("RGB")).astype(np.float32) / 255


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


# ------------------------------------------------------------------ Short A: trailer from the long video
SEG_A = [  # (line ids from the long video, layout, crop centre, overlay title)
    (["V10", "V11"], "call", 0.5, None),
    (["V14"], "crop", 0.5, "12 STARTUPS IN 12 MONTHS"),
    (["V18"], "call", 0.5, None),
    (["V19"], "call", 0.5, None),
    (["V23"], "crop", 0.58, None),
    (["V32"], "crop", 0.42, None),
    (["V36"], "crop", 0.5, None),
    (["V43", "V44"], "call", 0.5, None),
]
HOOK_A = "$500/month to a solo AI app making six figures"


def build_A(long_dir, sh_dir, out_dir):
    tl = json.load(open(os.path.join(long_dir, "timeline.json")))
    lt = {l[0]: (l[1], l[2]) for b in tl for l in b["lines"]}
    beat_of = {l[0]: b for b in tl for l in b["lines"]}
    mixl, sr = sf.read(os.path.join(long_dir, "mix.wav"), dtype="float32")
    cap = cv2.VideoCapture(os.path.join(long_dir, "clean_no_text.mp4"))
    bar = int(1080 * 0.09)

    pos = {"i": -10}

    def frame_at(t):
        i = int(round(t * FPS))
        if i != pos["i"] + 1:  # seek only when jumping to a new segment
            cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        pos["i"] = i
        ok, f = cap.read()
        f = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)[bar:1080 - bar]
        return f.astype(np.float32) / 255

    # plan: hook (A01 over the cold open picture), the moments, the ending (A02 over the beach)
    a01, a02 = voice(os.path.join(sh_dir, "voice", "A01.wav")), voice(os.path.join(sh_dir, "voice", "A02.wav"))
    plan, t = [], 0.0
    o1 = beat_of["V01"]
    plan.append(("own", a01, o1["t0"] + 1.0, "crop", 0.62, None, "A01", t))
    t += len(a01) / SR + 0.25
    for ids, mode, cx, ttl in SEG_A:
        s, e = lt[ids[0]][0] - 0.12, lt[ids[-1]][1] + 0.3
        plan.append(("long", (s, e), s, mode, cx, ttl, ids, t))
        t += e - s
    e1 = beat_of["V45"]
    plan.append(("own", a02, e1["t0"] + 2.0, "crop", 0.45, None, "A02", t))
    t += len(a02) / SR + 0.3
    end_t = t
    total = t + 2.2
    print(f"[shortA] {total:.1f}s", flush=True)

    tmp = os.path.join(out_dir, "_a")
    os.makedirs(tmp, exist_ok=True)
    silent = os.path.join(tmp, "a.mp4")
    reuse = os.environ.get("REUSE_VIDEO") and os.path.exists(silent)
    wr = Writer(os.path.join(tmp, "unused.mp4") if reuse else silent)
    subs = []
    for kind, src, s0, mode, cx, ttl, ids, t0 in plan:
        if kind == "own":
            subs += [(t0 + a, t0 + b, x, False) for a, b, x in caption_groups(LINES[ids][3] or LINES[ids][2], 0.0,
                                                                              len(src) / SR)]
        else:
            for lid in ids:
                vs, ve = lt[lid]
                for a, b, x in caption_groups(LINES[lid][3] or LINES[lid][2], vs - src[0], ve - src[0]):
                    subs.append((t0 + a, t0 + b, x, LINES[lid][1] != "narr"))
    last = None
    for fi in range(0 if os.environ.get("REUSE_VIDEO") and os.path.exists(silent) else int(total * FPS)):
        tt = fi / FPS
        seg = next((p for p in reversed(plan) if p[7] <= tt), plan[0])
        kind, src, s0, mode, cx, ttl, ids, t0 = seg
        if tt >= end_t:
            img = end_card(last, "Full story on our channel", "Money & Machines")
        else:
            fr = frame_at(s0 + (tt - t0))
            last = place(fr, mode, cx)
            img = Image.fromarray((np.clip(last, 0, 1) * 255).astype(np.uint8))
            if tt < 3.5:
                draw_hook(img, HOOK_A, min(1, (3.5 - tt) / 0.4))
            if ttl:
                draw_hook(img, ttl)
            for a, b, x, is_char in subs:
                if a <= tt < b:
                    draw_caption(img, x, (255, 214, 150) if is_char else (255, 255, 255),
                                 y=H * 0.875 if mode == "call" else None)
        wr.write(img)
    wr.close()
    N = int(total * SR)
    mix = np.zeros((N, 2), np.float32)
    bed = score([{"mood": "hype", "t0": 0, "t1": total}], total)[:N] * 0.22
    for kind, src, s0, mode, cx, ttl, ids, t0 in plan:
        st = int(t0 * SR)
        if kind == "own":
            seg = np.stack([src, src], 1) * 0.9
            seg_bed = 1.0
        else:
            seg = mixl[int(src[0] * sr): int(src[1] * sr)]
            if sr != SR:
                seg = cv2.resize(seg, (2, int(len(seg) * SR / sr)))
            seg_bed = 0.35
        n = min(len(seg), N - st)
        fade = np.minimum(1, np.minimum(np.arange(n), np.arange(n)[::-1]) / (0.06 * SR))[:, None]
        mix[st:st + n] += seg[:n] * fade
        bed[st:st + n] *= seg_bed
    mix += bed
    pop = sfx("pop", np.random.default_rng(1))
    s = int(end_t * SR)
    mix[s:s + len(pop)] += pop[: N - s, None]
    out = os.path.join(out_dir, "short_A_one_laptop_trailer.mp4")
    finish(silent, mix, out)
    print(f"[shortA] done {out}", flush=True)


# ------------------------------------------------------------------ Short B: AI tool, hosted by Sanne
HOOK_B = "AI now builds your business automations"
PLAN_B = [  # line, shot, talking?, overlay
    ("B01", "z1", True, None),
    ("B02", "z2", False, ("badge", "Zapier · Next Gen Zaps · open beta, Dec 1 2026")),
    ("B03", "z2", False, ("badge", "Works from Claude · ChatGPT · Cursor")),
    ("B04", "z3", False, ("card", "Example", ["Someone pays you", "Add them to your spreadsheet",
                                               "Send a thank-you email"], "Illustrative example")),
    ("B05", "z2", False, ("card", "How it works", ["You describe the job", "The AI builds it",
                                                    "You approve it"], None)),
    ("B06", "z4", False, ("badge", "Connects 10,000+ apps")),
    ("B07", "z4", False, ("card", "If a run breaks", ["Zapier finds the problem", "It suggests a fix",
                                                       "You choose what it may fix alone"], None)),
    ("B08", "z2", False, ("card", "The catch", ["Building: free", "Every run uses tasks",
                                                "Free plan: 100 tasks/month (limits)", "Paid: from about $20/month"],
                         None)),
    ("B09", "z5", True, None),
    ("B10", "z1", True, None),
]
LOOK_B = {"z1": (1.0, 1.06, 0, 0, 0, 0), "z2": (1.02, 1.08, 0.02, -0.02, 0, 0), "z3": (1.0, 1.08, 0, 0, 0.02, -0.02),
          "z4": (1.0, 1.07, 0, 0, 0, 0), "z5": (1.02, 1.07, 0, 0, 0, 0)}
FACE_B = {}  # filled from story_test/shorts_pick.json


def build_B(sh_dir, out_dir, rhubarb, face_model):
    pick = json.load(open(os.path.join(HERE, "shorts_pick.json")))
    tmp = os.path.join(out_dir, "_b")
    os.makedirs(tmp, exist_ok=True)
    voices = {lid: voice(os.path.join(sh_dir, "voice", f"{lid}.wav"), tempo=1.05) for lid, *_ in PLAN_B}
    t, beats = 0.3, []
    for lid, sid, talk, ov in PLAN_B:
        vs = t + 0.06
        ve = vs + len(voices[lid]) / SR
        beats.append((lid, sid, talk, ov, t, ve + 0.12, vs, ve))
        t = ve + 0.12
    end_t = t
    total = t + 2.4
    print(f"[shortB] {total:.1f}s", flush=True)
    shots = {}
    for sid in LOOK_B:
        k = pick[sid]["take"]
        shots[sid] = Shot({"cam": LOOK_B[sid], "fx": ["dust"] if sid in ("z1", "z2", "z5") else ["glow", "dust"]}, os.path.join(sh_dir, "shots", f"{sid}_{k}.png"),
                          os.path.join(sh_dir, "shots", f"{sid}_{k}_depth.png"), W, H)
    base = {sid: s.img for sid, s in shots.items()}
    talk = {}
    if os.environ.get("LP_DIR"):
        from lp_talk import Talker, controls
        talker = Talker(face_model)
        for lid, sid, is_talk, ov, b0, b1, vs, ve in beats:
            if not is_talk:
                continue
            k = pick[sid]["take"]
            img = np.asarray(Image.open(os.path.join(sh_dir, "shots", f"{sid}_{k}.png")).convert("RGB"))
            box = pick[sid].get("face")
            if not talker.prepare(img, tuple(box) if box else None):
                continue
            cues = lip_cues(voices[lid], LINES[lid][2], rhubarb, tmp, lid)
            cache, frs = {}, []
            for j in range(int((ve - vs + 0.4) * FPS)):
                cc = controls(vs - 0.1 + j / FPS, vs, ve, cues, "speak", {"smile": 0.3}, seed=3)
                key = (round(min(cc["mouth"], 1) * 5) / 5, round(cc["blink"] * 2) / 2)
                if key not in cache:
                    cache[key] = talker.frame(mouth=key[0], blink=key[1], brow=0.2 + 0.3 * key[0], smile=0.3,
                                              jaw=key[0] * 48)
                frs.append(cache[key])
            talk[lid] = (vs - 0.1, frs)
    fxe = Effects(W, H)
    silent = os.path.join(tmp, "b.mp4")
    wr = Writer(silent)
    subs = []
    for lid, sid, is_talk, ov, b0, b1, vs, ve in beats:
        subs += caption_groups(LINES[lid][3] or LINES[lid][2], vs, ve)
    last = None
    for fi in range(int(total * FPS)):
        tt = fi / FPS
        bt = next((b for b in reversed(beats) if b[4] <= tt), beats[0])
        lid, sid, is_talk, ov, b0, b1, vs, ve = bt
        if tt >= end_t:
            img = end_card(last, "The full One Laptop story is on our channel", "Money & Machines")
            wr.write(img)
            continue
        sh = shots[sid]
        sh.img = base[sid]
        if lid in talk:
            f0, frs = talk[lid]
            j = int((tt - f0) * FPS)
            if 0 <= j < len(frs):
                sh.img = cv2.resize(frs[j], (sh.cw, sh.ch), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255
        u = (tt - b0) / max(b1 - b0, 0.1)
        img, warm, depth = sh.frame(u, tt, W, H)
        img = fxe.apply(img, warm, depth, tt, sh.spec["fx"])
        last = np.clip(img, 0, 1)
        pil = Image.fromarray((last * 255).astype(np.uint8))
        if tt < 3.2:
            draw_hook(pil, HOOK_B, min(1, (3.2 - tt) / 0.4))
        if ov and tt >= vs - 0.1:
            al = min(1, (tt - vs + 0.1) / 0.3)
            if ov[0] == "badge":
                draw_hook(pil, ov[1], al) if tt >= 3.2 else None
            else:
                draw_card(pil, ov[1], ov[2], al, note=ov[3])
        for a, b, x in subs:
            if a <= tt < b:
                draw_caption(pil, x, (255, 255, 255), y=H * 0.74)
        wr.write(pil)
    wr.close()
    N = int(total * SR)
    mix = np.zeros((N, 2), np.float32)
    duck = np.full(N, 0.3, np.float32)
    for lid, sid, is_talk, ov, b0, b1, vs, ve in beats:
        a = voices[lid]
        s = int(vs * SR)
        e = min(N, s + len(a))
        mix[s:e] += a[: e - s, None] * 0.9
        duck[s:e] = 0.1
    duck = np.convolve(duck, np.ones(SR // 3) / (SR // 3), mode="same")
    mix += score([{"mood": "build", "t0": 0, "t1": 6}, {"mood": "climb", "t0": 6, "t1": total}], total)[:N] * duck[:,
                                                                                                                  None]
    mix += ambience("room", N, np.random.default_rng(3))[:, None] * 0.5
    rng = np.random.default_rng(5)
    for lid, sid, is_talk, ov, b0, b1, vs, ve in beats:
        if ov and ov[0] == "card":
            p = sfx("pop", rng)
            s = int(vs * SR)
            mix[s:s + len(p)] += p[:, None][: N - s]
    out = os.path.join(out_dir, "short_B_zapier_next_gen_zaps.mp4")
    finish(silent, mix, out)
    print(f"[shortB] done {out}", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "A":
        build_A(*sys.argv[2:5])
    else:
        build_B(*sys.argv[2:6])
