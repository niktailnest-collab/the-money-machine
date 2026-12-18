"""Renders a cartoon film (or a part of one) from a stage plan: painted empty sets + code-drawn characters.

    python3 -m engine.cartoon PLAN.json OUT.mp4 --voice DIR --sets DIR --visemes DIR [--music FILE]

PLAN: {"cast": {id: Design fields + "colour"}, "gap": 0.3, "scenes": [stage scenes, see engine/stage.py]}
Lines play one after another in scene order; each line's audio is DIR/<line id>.wav.
"""
import argparse
import json
import math
import os
import subprocess
import wave

import cairocffi as cairo
import numpy as np

from engine import puppet as P
from engine import stage as S

W, H, FPS = S.W, S.H, 30
UNITS_TALL = 580.0  # a standing character from hair to shoes, in puppet units
FACE_TO_FEET = 470.0
FACE_TO_DESK = 235.0


def read_wav(path):
    with wave.open(path) as w:
        sr, n, ch, sw = w.getframerate(), w.getnframes(), w.getnchannels(), w.getsampwidth()
        a = np.frombuffer(w.readframes(n), dtype=np.int16 if sw == 2 else np.int32)
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1).astype(np.int16)
    return a, sr


def load_set(path):
    """A set picture as a cairo surface 1.1x the frame (room for the camera to move)."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    tw, th = int(W * 1.1), int(H * 1.1)
    k = max(tw / im.width, th / im.height)
    im = im.resize((int(im.width * k + 0.5), int(im.height * k + 0.5)), Image.LANCZOS)
    l, t = (im.width - tw) // 2, (im.height - th) // 2
    im = im.crop((l, t, l + tw, t + th))
    a = np.asarray(im)
    bgra = np.dstack([a[..., 2], a[..., 1], a[..., 0], np.full(a.shape[:2], 255, np.uint8)]).copy()
    buf = bytearray(bgra.tobytes())
    surf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, tw, th)
    surf._keep = buf
    return surf


class Timeline:
    def __init__(self, plan, voice_dir, vis_dir):
        self.items = []  # (start, end, scene index, line id)
        self.audio = {}
        self.cues = {}
        t = 0.4
        gap = plan.get("gap", 0.3)
        self.scene_span = []
        for si, sc in enumerate(plan["scenes"]):
            s0 = t
            for lid in sc["lines"]:
                a, sr = read_wav(os.path.join(voice_dir, f"{lid}.wav"))
                self.audio[lid] = (a, sr)
                d = len(a) / sr
                self.items.append((t, t + d, si, lid))
                try:
                    self.cues[lid] = json.load(open(os.path.join(vis_dir, f"{lid}.json")))["mouthCues"]
                except (OSError, ValueError, KeyError):
                    self.cues[lid] = []
                t += d + gap
            self.scene_span.append((s0 - (0.4 if si == 0 else gap), t))
        self.total = t + 0.6

    def at(self, t):
        """Scene index, current/last line and time into it."""
        cur = None
        for it in self.items:
            if it[0] <= t:
                cur = it
        if cur is None:
            cur = self.items[0]
        si = next((i for i, (a, b) in enumerate(self.scene_span) if a <= t < b), len(self.scene_span) - 1)
        return si, cur


def actor_x(a, ts):
    """x over scene time; returns (x, walking phase or None)."""
    path = a.get("path")
    if not path:
        return a["x"], None
    if ts <= path[0][0]:
        return path[0][1], None
    for (t0, x0), (t1, x1) in zip(path, path[1:]):
        if t0 <= ts <= t1:
            u = (ts - t0) / max(1e-6, t1 - t0)
            return x0 + (x1 - x0) * u, ts * 2 * math.pi * 1.6
    return path[-1][1], None


def render(plan, out, voice_dir, sets_dir, vis_dir, music=None, t_from=0.0, t_to=None):
    tl = Timeline(plan, voice_dir, vis_dir)
    cast = {k: (P.Design(**{f: (tuple(v) if isinstance(v, list) else v) for f, v in d.items() if f != "colour"}),
                tuple(d.get("colour", (0.3, 0.3, 0.3)))) for k, d in plan["cast"].items()}
    sets = {}
    t_to = tl.total if t_to is None else min(t_to, tl.total)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                            "-pix_fmt", "yuv420p", out + ".video.mp4"], stdin=subprocess.PIPE)
    last_pose = {}
    n0, n1 = int(t_from * FPS), int(t_to * FPS)
    for fi in range(n0, n1):
        t = fi / FPS
        si, (l0, l1, _, lid) = tl.at(t)
        sc = plan["scenes"][si]
        s0, s1 = tl.scene_span[si]
        ts = t - s0
        k = ts / max(1e-6, s1 - s0)
        speaking = l0 <= t < l1
        tl_line = t - l0
        line_dur = l1 - l0
        spk = plan["line_speaker"].get(lid, "narr")
        if sc["set"] not in sets:
            sets[sc["set"]] = load_set(os.path.join(sets_dir, f"{sc['set']}.png"))
        z, cx, cy = S.cam_at(sc.get("cam", [[0, 1.0, 0.5, 0.5]]), k)
        # background with a little parallax
        ctx.save()
        bz = 1 + (z - 1) * 0.75
        ctx.translate(W / 2, H / 2)
        ctx.scale(bz / 1.1, bz / 1.1)
        bg = sets[sc["set"]]
        ctx.translate(-bg.get_width() * (0.5 + (cx - 0.5) * 0.8), -bg.get_height() * (0.5 + (cy - 0.5) * 0.8))
        ctx.set_source_surface(bg, 0, 0)
        ctx.get_source().set_filter(cairo.FILTER_GOOD)
        ctx.get_source().set_extend(cairo.EXTEND_PAD)  # never show the last frame's pixels at an edge
        ctx.paint()
        ctx.restore()
        # a soft vignette and colour wash so the flat characters sit in the painting
        g = cairo.RadialGradient(W / 2, H * 0.55, H * 0.35, W / 2, H * 0.55, W * 0.75)
        g.add_color_stop_rgba(0, 0, 0, 0, 0)
        g.add_color_stop_rgba(1, 0.05, 0.03, 0.08, 0.35)
        ctx.set_source(g)
        ctx.paint()
        ctx.save()
        ctx.translate(W / 2, H / 2)
        ctx.scale(z, z)
        ctx.translate(-cx * W, -cy * H)
        actors = sc.get("actors", {})
        # ground shadows first
        for aid, a in actors.items():
            if a.get("desk"):
                continue
            x, _ = actor_x(a, ts)
            sc_ = a["h"] * H / UNITS_TALL
            P._ellipse(ctx, x * W, a["y"] * H, 120 * sc_ * (cast[aid][0].width), 16 * sc_)
            ctx.set_source_rgba(0, 0, 0, 0.25)
            ctx.fill()
        order = sorted(actors.items(), key=lambda kv: kv[1].get("z", kv[1]["y"]))
        light = sc.get("light") or plan.get("lights", {}).get(sc["set"])
        if light:  # actors and props take on the set's light (night = cooler, darker)
            ctx.push_group()
        for aid, a in order:
            d, col = cast[aid]
            x, walk = actor_x(a, ts)
            scale = a["h"] * H / UNITS_TALL
            poses = a.get("poses", {})
            seq = poses.get(lid, a.get("pose", "idle"))
            # this line's pose, eased in from wherever the actor was
            target = S.pose_at(seq, max(0.0, tl_line), max(0.5, line_dur))
            key = (si, lid)
            if a.get("_k") != key:  # a new line: ease from the last pose, but a new scene is a cut
                same_scene = last_pose.get(aid, (None, None))[0] == si
                a["_from"] = last_pose[aid][1] if same_scene else target
                a["_k"] = key
            u = max(0.0, tl_line) / 0.45
            pose = P.blend(a["_from"], target, u) if u < 1 else target
            if walk is not None:
                pose = dict(P.POSES["idle"])
                pose["ly"] += math.sin(walk) * 18
                pose["ry"] -= math.sin(walk) * 18
            last_pose[aid] = (si, pose)
            st = P.State(pose=pose, emotion=a.get("moods", {}).get(lid, a.get("mood", "neutral")),
                         facing=a.get("facing", 1), prop=a.get("prop", ""), walk=walk,
                         legs=not a.get("desk"))
            st.blink = S.blink_at(hash(aid) % 1000, t)
            st.breath = t * 2 * math.pi / 3.6 + hash(aid) % 7
            st.type_phase = t * 2 * math.pi * 3.2
            if speaking and spk == aid:
                st.mouth = S.mouth_at(tl.cues.get(lid, []), tl_line)
                au, sr = tl.audio[lid]
                env = S.envelope(au, sr, tl_line)
                st.nod = min(1.0, env / 2500.0) * 5 * math.sin(t * 9.0)
            # eyes toward whoever is talking
            other = [o for o in actors if o != aid]
            if spk in actors and spk != aid:
                ox, _ = actor_x(actors[spk], ts)
                st.look = (1 if ox > x else -1) * a.get("facing", 1) * 0.8
            elif other:
                st.look = a.get("look", 0.0)
            if a.get("desk"):
                fy = a["y"] * H - FACE_TO_DESK * scale
            else:
                fy = a["y"] * H - FACE_TO_FEET * scale
            P.draw(ctx, d, x * W, fy, scale, t, st)
            if a.get("desk"):
                dk = a["desk"] if isinstance(a["desk"], dict) else {}
                S.desk(ctx, x * W + dk.get("dx", 0) * W, a["y"] * H, dk.get("w", 0.42) * W)
                if dk.get("laptop", True):
                    S.laptop(ctx, x * W + dk.get("lx", 0.11) * W, a["y"] * H, dk.get("lw", 230) * scale,
                             t, screen=dk.get("screen", "chart"))
                if dk.get("mug"):
                    S.mug(ctx, x * W + dk["mug"] * W, a["y"] * H, 60 * scale)
        if light:
            ctx.set_operator(cairo.OPERATOR_ATOP)
            ctx.set_source_rgba(*light)
            ctx.paint()
            ctx.set_operator(cairo.OPERATOR_OVER)
            ctx.pop_group_to_source()
            ctx.paint()
        ctx.restore()
        # caption
        if speaking or (t - l1) < 0.15:
            who = "" if spk == "narr" else plan["cast"].get(spk, {}).get("name", spk)
            colour = cast[spk][1] if spk in cast else (0.3, 0.3, 0.3)
            text = plan["line_text"].get(lid, "")
            S.caption(ctx, who, colour, text, min(1.0, (t - l0) / 0.12 + 0.01))
        surf.flush()
        enc.stdin.write(bytes(surf.get_data()))
    enc.stdin.close()
    enc.wait()
    # audio: voices on the timeline + quiet music bed
    sr = 48000
    mix = np.zeros(int(tl.total * sr) + sr, np.float32)
    for l0, l1, _, lid in tl.items:
        a, asr = tl.audio[lid]
        if asr != sr:
            idx = np.linspace(0, len(a) - 1, int(len(a) * sr / asr)).astype(int)
            a = a[idx]
        i = int(l0 * sr)
        mix[i:i + len(a)] += a.astype(np.float32) / 32768
    mix = mix[int(t_from * sr):int(t_to * sr)]
    vw = out + ".voice.wav"
    with wave.open(vw, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", out + ".video.mp4", "-i", vw]
    if music:
        cmd += ["-stream_loop", "-1", "-i", music, "-filter_complex",
                "[2:a]volume=0.13,afade=t=in:d=1.5[m];[1:a][m]amix=inputs=2:duration=first:normalize=0,"
                "loudnorm=I=-16:TP=-1.5[a]", "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a"]
    cmd += ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out]
    subprocess.run(cmd, check=True)
    os.remove(out + ".video.mp4")
    os.remove(vw)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("out")
    ap.add_argument("--voice", required=True)
    ap.add_argument("--sets", required=True)
    ap.add_argument("--visemes", required=True)
    ap.add_argument("--music")
    ap.add_argument("--from", dest="t_from", type=float, default=0.0)
    ap.add_argument("--to", dest="t_to", type=float)
    a = ap.parse_args()
    render(json.load(open(a.plan)), a.out, a.voice, a.sets, a.visemes, a.music, a.t_from, a.t_to)
