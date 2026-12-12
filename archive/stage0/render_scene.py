"""Animate the 2D characters and composite them over the 3D environment plates.

Usage:
  python render_scene.py scene  <plates_dir> <audio_dir> <out_dir> [--env office]
  python render_scene.py consistency <plates_dir> <out_dir>

'scene' writes frames straight into FFmpeg -> silent.mp4 (+ sfx.json, render_stats.json)
"""
import argparse
import json
import math
import os
import random
import subprocess
import sys
import time
from dataclasses import fields, replace

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import character as C  # noqa: E402
from palette import PALETTE as P, hex_to_rgb  # noqa: E402
from scene_spec import ACTING, BLOCKING, CAST, FPS, LINES, REACTIONS, SHOTS  # noqa: E402

W, H = 1280, 720
FONT = os.path.join(HERE, "assets", "fonts", "Poppins-Bold.ttf")
CHAR_HEIGHT_M = 1.62
ENV_LIGHT = {"office": (1.0, 0.97, 0.92), "garage": (0.95, 0.97, 1.02), "street": (1.0, 0.86, 0.84)}


# ------------------------------------------------------------------ easing
def smooth(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def ease_in_out(u):
    u = min(max(u, 0.0), 1.0)
    return 0.5 - 0.5 * math.cos(math.pi * u)


def ease_act(u):
    """Anticipation (small move back) then overshoot and settle."""
    u = min(max(u, 0.0), 1.0)
    if u < 0.15:
        return -0.07 * math.sin(math.pi * u / 0.15)
    v = (u - 0.15) / 0.85
    c1, c3 = 1.4, 2.4
    return 1 + c3 * (v - 1) ** 3 + c1 * (v - 1) ** 2


# ------------------------------------------------------------------ gestures
# t_* = arm toward the other character, a_* = arm away from them
GESTURES = {
    "idle":         dict(t=(8, 12, "open"), a=(8, 12, "open")),
    "present":      dict(t=(78, 32, "open"), a=(10, 14, "open")),
    "point_up":     dict(t=(28, 150, "point"), a=(9, 12, "open")),
    "proud_hands":  dict(t=(38, 112, "fist"), a=(38, 112, "fist")),
    "chin":         dict(t=(20, 158, "fist"), a=(40, 120, "fist")),
    "arms_crossed": dict(t=(42, 122, "fist"), a=(42, 122, "fist")),
    "open_palm":    dict(t=(58, 58, "open"), a=(26, 36, "open")),
    "both_open":    dict(t=(62, 42, "open"), a=(62, 42, "open")),
    "thumb":        dict(t=(48, 118, "fist"), a=(10, 14, "open")),
    "give_folder":  dict(t=(84, 6, "hold"), a=(10, 14, "open"), prop="folder"),
    "take":         dict(t=(80, 8, "open"), a=(10, 14, "open")),
    "laugh_hold":   dict(t=(32, 132, "fist"), a=(36, 112, "fist")),
    "step_in":      None,  # movement, handled separately
}


def arm_params(name, facing):
    g = GESTURES[name]
    t, a = g["t"], g["a"]
    # facing +1 (looking right): toward arm is the screen-right arm (r_*)
    if facing > 0:
        return dict(r_sh=t[0], r_el=t[1], r_hand=t[2], l_sh=a[0], l_el=a[1], l_hand=a[2],
                    prop=g.get("prop"))
    return dict(l_sh=t[0], l_el=t[1], l_hand=t[2], r_sh=a[0], r_el=a[1], r_hand=a[2], prop=None)


# ------------------------------------------------------------------ acting timeline
class Actor:
    def __init__(self, key, tl, mark, facing, total):
        self.key = key
        self.look = CAST[key]
        self.facing = facing
        self.mark = mark
        rnd = random.Random(sum(map(ord, key)))
        # blinks
        self.blinks, t = [], rnd.uniform(0.5, 1.5)
        while t < total:
            self.blinks.append(t)
            t += rnd.uniform(2.2, 4.8)
        self.phase = rnd.uniform(0, 6)
        # speaking intervals and mouth cues
        self.lines = [ln for ln in tl["lines"] if ln["speaker"] == key]
        self.cues = [c for ln in self.lines for c in ln["mouth"]]
        # expressions
        self.expr = [(0.0, "neutral")]
        for ln in tl["lines"]:
            if ln["speaker"] == key:
                self.expr.append((ln["start"] - 0.1, ln["emotion"]))
            r = REACTIONS.get(ln["i"], {}).get(key)
            if r:
                self.expr.append((ln["start"] + 0.35, r))
        self.expr.sort()
        # gestures
        self.gest = [(0.0, "idle")]
        self.step = []  # (start time, metres)
        for li, beats in ACTING.items():
            if li >= len(tl["lines"]):
                continue
            st = tl["lines"][li]["start"]
            for who, dt, g in beats:
                if who != key:
                    continue
                if g == "step_in":
                    self.step.append((st + dt, 0.32))
                else:
                    self.gest.append((st + dt, g))
        self.gest.sort()
        give = tl["lines"][7]["start"] if len(tl["lines"]) > 7 else 1e9
        hand_t = give + 1.45
        self.props = {"maya": [(give + 0.05, "folder"), (hand_t, None)],
                      "raj": [(hand_t, "folder")]}.get(key, [])

    # -- helpers
    def _segment(self, seq, t):
        prev, cur, t0 = seq[0][1], seq[0][1], seq[0][0]
        for tt, v in seq:
            if tt <= t:
                prev, cur, t0 = cur, v, tt
        return prev, cur, t - t0

    def speaking(self, t):
        for ln in self.lines:
            if ln["start"] - 0.05 <= t <= ln["end"] + 0.05:
                return ln
        return None

    def offset_m(self, t):
        off, moving = 0.0, 0.0
        for st, d in self.step:
            u = (t - st) / 0.7
            if u > 0:
                off += d * smooth(u)
                if u < 1:
                    moving = math.sin(u * math.pi * 3)
        return off * self.facing, moving

    def pose(self, t):
        po = C.Pose()
        # expression blend
        prev, cur, dt = self._segment(self.expr, t)
        a, b = C.expression(prev), C.expression(cur)
        k = smooth(dt / 0.3)
        for f, v in b.items():
            setattr(po, f, a.get(f, 0.0) * (1 - k) + v * k)
        # gestures with anticipation and settle
        gp, gc, gdt = self._segment(self.gest, t)
        pa, pb = arm_params(gp, self.facing), arm_params(gc, self.facing)
        u = ease_act(gdt / 0.55)
        for f in ("l_sh", "l_el", "r_sh", "r_el"):
            setattr(po, f, pa[f] + (pb[f] - pa[f]) * u)
        for f in ("l_hand", "r_hand"):
            setattr(po, f, pb[f] if gdt > 0.2 else pa[f])
        # props: who holds the folder (handed over during line 7)
        po.prop = po.l_prop = None
        held = None
        for tt, v in self.props:
            if tt <= t:
                held = v
        if held:
            if self.facing > 0:
                po.prop = held
            else:
                po.l_prop = held
        # idle life: breathing + sway
        tt = t + self.phase
        po.breath = 0.5 + 0.5 * math.sin(2 * math.pi * tt / 3.4)
        po.lean = 0.8 * math.sin(2 * math.pi * tt / 5.3)
        po.l_sh += 1.5 * math.sin(2 * math.pi * tt / 3.4)
        po.r_sh += 1.5 * math.sin(2 * math.pi * tt / 3.4 + 0.5)
        # look at the other character
        po.head_turn = 0.32 * self.facing
        po.look_x = 0.55 * self.facing
        # blinks
        for bt in self.blinks:
            if 0 <= t - bt < 0.16:
                u = (t - bt) / 0.16
                po.eye_open = abs(1 - 2 * u) ** 0.7
        # talking
        ln = self.speaking(t)
        po.mouth = "X"
        if ln:
            for c in self.cues:
                if c["start"] <= t < c["end"]:
                    po.mouth = c["value"]
                    break
            if po.mouth == "X":
                po.mouth = "A" if t < ln["end"] - 0.05 else "X"
            if ln["emotion"] != "surprised":
                po.mouth_open_extra = 0.0
            w = 2 * math.pi * 1.7 * (t - ln["start"])
            po.head_tilt = 2.2 * math.sin(w) * self.facing
            po.head_nod = 5 * abs(math.sin(w * 0.9))
            po.lean += 1.6 * self.facing
            po.brow_up += 0.15 * max(0.0, math.sin(w * 0.6))
        else:
            # listening: gentle nods
            po.head_tilt = -1.5 * self.facing + 1.2 * math.sin(2 * math.pi * tt / 2.7)
            po.head_nod = 3 * max(0.0, math.sin(2 * math.pi * tt / 2.1)) ** 4
        # walking step
        _, moving = self.offset_m(t)
        if moving:
            po.walk = moving
            po.head_nod += 6 * abs(moving)
        return po


# ------------------------------------------------------------------ compositor
class Plates:
    def __init__(self, plates_dir, env):
        self.bg = Image.open(os.path.join(plates_dir, f"{env}_bg.png")).convert("RGB")
        self.fg = Image.open(os.path.join(plates_dir, f"{env}_fg.png")).convert("RGBA")
        self.info = json.load(open(os.path.join(plates_dir, f"{env}_marks.json")))
        self.pw, self.ph = self.bg.size
        self.env = env

    def mark(self, name):
        return self.info["marks"][name]


def crop_resize(img, cx, cy, zoom, out_size, resample=Image.BICUBIC):
    pw, ph = img.size
    cw, ch = pw / zoom, ph / zoom
    x0 = min(max(cx - cw / 2, 0), pw - cw)
    y0 = min(max(cy - ch / 2, 0), ph - ch)
    return img.transform(out_size, Image.EXTENT, (x0, y0, x0 + cw, y0 + ch), resample), (x0, y0)


class Grader:
    """One style pass on the whole frame: palette-friendly grade, vignette, light grain."""

    def __init__(self):
        x = np.linspace(0, 1, 256)
        s = x + 0.10 * np.sin(2 * np.pi * x) * (x * (1 - x)) * 2.2  # gentle S-curve
        navy = np.array(hex_to_rgb(P["navy"]))
        self.lut = np.zeros((3, 256), np.uint8)
        for c in range(3):
            lifted = s * (1 - 0.06) + navy[c] * 0.06 * (1 - s)  # shadows toward navy
            warm = [1.015, 1.0, 0.975][c]
            self.lut[c] = np.clip(lifted * warm * 255, 0, 255).astype(np.uint8)
        yy, xx = np.mgrid[0:H, 0:W]
        d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
        self.vig = (1 - 0.22 * np.clip(d - 0.55, 0, 1) ** 1.6)[..., None].astype(np.float32)
        rng = np.random.default_rng(1)
        self.grain = [rng.normal(0, 2.4, (H, W, 1)).astype(np.float32) for _ in range(6)]

    def __call__(self, img, i):
        a = np.asarray(img)
        out = np.stack([self.lut[c][a[..., c]] for c in range(3)], -1).astype(np.float32)
        out = out * self.vig + self.grain[i % 6]
        return np.clip(out, 0, 255).astype(np.uint8)


class Captions:
    def __init__(self, tl):
        self.font = ImageFont.truetype(FONT, 44)
        self.chunks = []
        for ln in tl["lines"]:
            ws = ln["words"]
            cur = []
            for w in ws:
                cur.append(w)
                text = " ".join(x["word"] for x in cur)
                if len(cur) >= 4 or len(text) > 22 or w["word"][-1] in ".?!,":
                    self.chunks.append(cur)
                    cur = []
            if cur:
                self.chunks.append(cur)
        for i, ch in enumerate(self.chunks):
            nxt = self.chunks[i + 1][0]["start"] if i + 1 < len(self.chunks) else ch[-1]["end"] + 0.6
            self.chunks[i] = (ch, ch[0]["start"] - 0.05, min(ch[-1]["end"] + 0.35, nxt - 0.02))

    def draw(self, img, t):
        for words, a, b in self.chunks:
            if a <= t < b:
                break
        else:
            return
        d = ImageDraw.Draw(img)
        parts = [w["word"] for w in words]
        widths = [d.textlength(p + " ", font=self.font) for p in parts]
        total = sum(widths) - d.textlength(" ", font=self.font)
        x = (W - total) / 2
        y = H - 112
        pop = smooth((t - a) / 0.12)
        for w, p, wd in zip(words, parts, widths):
            active = w["start"] <= t < w["end"] + 0.05
            col = hex_to_rgb(P["gold"]) if active else (1, 1, 1)
            col = tuple(int(c * 255) for c in col)
            d.text((x, y + (1 - pop) * 10), p, font=self.font, fill=col,
                   stroke_width=6, stroke_fill=tuple(int(c * 255) for c in hex_to_rgb(P["navy"])))
            x += wd


def shot_camera(shot, u, plates, actors, t):
    """Return plate-space camera centre and zoom for this frame."""
    z = shot["z0"] + (shot["z1"] - shot["z0"]) * ease_in_out(u)
    pts = []
    for a in actors.values():
        m = plates.mark(a.mark)
        off, _ = a.offset_m(t)
        ppm = m["px_per_1_7m"] / 1.7
        pts.append((a.key, m["x"] + off * ppm, m["y"] - ppm * 1.05))
    tgt = shot["target"]
    if tgt == "wide":
        cx = plates.pw / 2
        cy = plates.ph * 0.5
    elif tgt == "both":
        cx = sum(p[1] for p in pts) / len(pts)
        cy = sum(p[2] for p in pts) / len(pts)
    else:
        p = [q for q in pts if q[0] == tgt][0]
        other = [q for q in pts if q[0] != tgt][0]
        cx = p[1] + (other[1] - p[1]) * 0.18  # leave looking room toward the other
        cy = p[2] - plates.ph / z * 0.06
    pan0 = shot.get("pan", 0.0)
    pan1 = shot.get("pan1", pan0)
    cx += (pan0 + (pan1 - pan0) * ease_in_out(u)) * plates.pw / z
    return cx, cy, z


def draw_character(frame, actor, plates, t, cam, light):
    cx, cy, z = cam
    m = plates.mark(actor.mark)
    off, _ = actor.offset_m(t)
    ppm = m["px_per_1_7m"] / 1.7
    s_out = W / (plates.pw / z)
    x0 = cx - (plates.pw / z) / 2
    y0 = cy - (plates.ph / z) / 2
    x0 = min(max(x0, 0), plates.pw - plates.pw / z)
    y0 = min(max(y0, 0), plates.ph - plates.ph / z)
    foot_x = (m["x"] + off * ppm - x0) * s_out
    foot_y = (m["y"] - y0) * s_out
    person_px = ppm * CHAR_HEIGHT_M * actor.look.height * s_out
    canvas_h = person_px * 1080 / C.PERSON_UNITS
    canvas_w = canvas_h * 800 / 1080
    left = foot_x - C.FOOT_X_FRAC * canvas_w
    top = foot_y - C.FOOT_Y_FRAC * canvas_h
    if left > W or left + canvas_w < 0 or top > H:
        return
    # soft contact shadow + a faint cast shadow away from the window light
    sh = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(sh)
    rw = canvas_w * 0.30
    sd.ellipse((foot_x - rw, foot_y - rw * 0.16, foot_x + rw, foot_y + rw * 0.16), fill=120)
    sd.ellipse((foot_x - rw * 0.2, foot_y - rw * 0.12, foot_x + rw * 1.6, foot_y + rw * 0.2), fill=45)
    sh = sh.filter(ImageFilter.GaussianBlur(max(2, rw * 0.12)))
    dark = Image.new("RGB", (W, H), tuple(int(c * 255) for c in hex_to_rgb(P["navy"])))
    frame.paste(dark, (0, 0), sh)
    im = C.render(actor.look, actor.pose(t), canvas_h)
    if light != (1.0, 1.0, 1.0):
        a = np.asarray(im).astype(np.float32)
        a[..., :3] *= np.array(light, np.float32)
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    frame.paste(im, (int(round(left)), int(round(top))), im)


def render_frame(t, i, plates, actors, shots, grader, caps):
    # which shot
    k = 0
    for j, (st, *_) in enumerate(shots):
        if st <= t:
            k = j
    st = shots[k][0]
    en = shots[k + 1][0] if k + 1 < len(shots) else shots[k][2]
    shot = shots[k][1]
    u = (t - st) / max(en - st, 1e-3)
    cam = shot_camera(shot, u, plates, actors, t)
    cx, cy, z = cam
    frame, _ = crop_resize(plates.bg, cx, cy, z, (W, H))
    if z > 1.9:  # shallow depth of field on close shots
        frame = frame.filter(ImageFilter.GaussianBlur((z - 1.9) * 1.6))
    light = ENV_LIGHT.get(plates.env, (1, 1, 1))
    for key in sorted(actors, key=lambda k_: actors[k_].mark == "left"):
        draw_character(frame, actors[key], plates, t, cam, light)
    # foreground with parallax (moves more than the background)
    fcx = cx + (cx - plates.pw / 2) * 0.35
    fg, _ = crop_resize(plates.fg, fcx, cy, z * 1.05, (W, H))
    fg = fg.filter(ImageFilter.GaussianBlur(1.6))
    frame.paste(fg, (0, 0), fg)
    out = Image.fromarray(grader(frame, i))
    caps.draw(out, t)
    # fade in / out from navy
    total = shots[-1][2]
    fade = min(1.0, t / 0.4, (total - t) / 0.6)
    if fade < 1.0:
        navy = np.array([int(c * 255) for c in hex_to_rgb(P["navy"])], np.float32)
        a = np.asarray(out).astype(np.float32)
        out = Image.fromarray((a * max(fade, 0) + navy * (1 - max(fade, 0))).astype(np.uint8))
    return out


def build_shots(tl):
    shots = []
    for li, shot in SHOTS:
        st = 0.0 if li == 0 else tl["lines"][li]["start"] - 0.18
        shots.append((st, shot))
    shots[-1] = (shots[-1][0], shots[-1][1], tl["duration"])
    shots = [(s[0], s[1], tl["duration"]) if len(s) == 2 else s for s in shots]
    return shots


def render_scene(plates_dir, audio_dir, out_dir, env, limit=None):
    os.makedirs(out_dir, exist_ok=True)
    tl = json.load(open(os.path.join(audio_dir, "timeline.json")))
    plates = Plates(plates_dir, env)
    total = tl["duration"]
    actors = {k: Actor(k, tl, BLOCKING[k][0], BLOCKING[k][1], total) for k in CAST}
    shots = build_shots(tl)
    grader, caps = Grader(), Captions(tl)
    n = int(math.ceil(total * FPS))
    if limit:
        n = min(n, limit)
    out_mp4 = os.path.join(out_dir, "silent.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                           "-crf", "18", "-pix_fmt", "yuv420p", out_mp4], stdin=subprocess.PIPE)
    t0 = time.time()
    for i in range(n):
        t = i / FPS
        fr = render_frame(t, i, plates, actors, shots, grader, caps)
        ff.stdin.write(fr.tobytes())
        if i % 48 == 0:
            print(f"[comp] frame {i}/{n}  {time.time() - t0:.1f}s", flush=True)
            fr.save(os.path.join(out_dir, f"preview_{i:04d}.jpg"), quality=88)
    ff.stdin.close()
    ff.wait()
    secs = time.time() - t0
    # sound effects cue sheet for the audio mixer
    sfx = [{"kind": "whoosh", "t": max(0, shots[6][0] - 0.35), "gain": 0.22},
           {"kind": "whoosh", "t": max(0, shots[9][0] - 0.35), "gain": 0.18},
           {"kind": "paper", "t": tl["lines"][7]["start"] + 0.75, "gain": 0.3}]
    json.dump(sfx, open(os.path.join(out_dir, "sfx.json"), "w"))
    stats = {"frames": n, "fps": FPS, "seconds_of_video": round(n / FPS, 2),
             "composite_seconds": round(secs, 1), "sec_per_frame": round(secs / n, 3)}
    json.dump(stats, open(os.path.join(out_dir, "render_stats.json"), "w"), indent=1)
    print(f"[comp] done {stats}")


def consistency(plates_dir, out_dir):
    """Same character (Maya) in three different sets, same framing rules."""
    os.makedirs(out_dir, exist_ok=True)
    tiles = []
    grader = Grader()
    for env in ("office", "garage", "street"):
        plates = Plates(plates_dir, env)
        fake_tl = {"lines": [], "duration": 5}
        actors = {"maya": Actor("maya", fake_tl, "center", 1, 5)}
        actors["maya"].expr = [(0, "happy")]
        actors["maya"].gest = [(0, "present")]
        actors["maya"].facing = 1
        m = plates.mark("center")
        ppm = m["px_per_1_7m"] / 1.7
        cam = (m["x"], m["y"] - ppm * 1.0, 1.55)
        frame, _ = crop_resize(plates.bg, cam[0], cam[1], cam[2], (W, H))
        draw_character(frame, actors["maya"], plates, 2.0, cam, ENV_LIGHT[env])
        fcx = cam[0] + (cam[0] - plates.pw / 2) * 0.35
        fg, _ = crop_resize(plates.fg, fcx, cam[1], cam[2] * 1.05, (W, H))
        fg = fg.filter(ImageFilter.GaussianBlur(1.6))
        frame.paste(fg, (0, 0), fg)
        out = Image.fromarray(grader(frame, 0))
        out.save(os.path.join(out_dir, f"consistency_{env}.jpg"), quality=92)
        tiles.append(out)
    sheet = Image.new("RGB", (W, H * 3))
    for i, tl_ in enumerate(tiles):
        sheet.paste(tl_, (0, H * i))
    sheet.save(os.path.join(out_dir, "consistency_sheet.jpg"), quality=90)
    print("[consistency] done")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode")
    ap.add_argument("args", nargs="+")
    ap.add_argument("--env", default="office")
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    if a.mode == "scene":
        render_scene(*a.args, env=a.env, limit=a.limit)
    else:
        consistency(*a.args)
