"""Version B of the test: simple 3D cartoon characters (built in code) acting
inside the same Blender set, rendered by Blender with the same lights and
outlines. Same script, voice, acting timeline and camera plan as version A.

Usage:
  python version_b.py render <audio_dir> <frames_dir> --start 0 --end 355 [--fps 12]
  python version_b.py finish <audio_dir> <frames_dir> <out_mp4> [--fps 12]
"""
import argparse
import json
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


# ------------------------------------------------------------------ rig (Blender)
def build_character(E, look, x, y, facing, name):
    import bpy
    from mathutils import Vector

    def parent(o, p):
        o.parent = p
        o.matrix_parent_inverse = p.matrix_world.inverted()

    def empty(nm, loc, par=None):
        e = bpy.data.objects.new(nm, None)
        e.location = loc
        bpy.context.scene.collection.objects.link(e)
        bpy.context.view_layer.update()
        if par:
            parent(e, par)
        return e

    s = look.height
    root = empty(f"{name}_root", (x, y, 0))
    root.rotation_euler = (0, 0, math.radians(-22 * facing))
    rig = {"root": root}
    b = look.build
    # legs + shoes
    for side in (-1, 1):
        lx = x + side * 0.085 * b
        o = E.cyl((lx, y, 0.37 * s), 0.065 * b, 0.70 * s, look.pants, "BG")
        parent(o, root)
        sh = E.ball((lx, y - 0.04, 0.04), 0.075, look.shoes, "BG", scale=(1.0, 1.5, 0.6))
        parent(sh, root)
    # torso (jacket) + shirt panel
    torso = E.cyl((x, y, 0.98 * s), 0.17 * b, 0.56 * s, look.jacket or look.shirt, "BG", r2=0.2 * b)
    parent(torso, root)
    sp = E.box((x, y - 0.17 * b, 1.0 * s), (0.11, 0.04, 0.48 * s), look.shirt, 0.01, "BG")
    parent(sp, root)
    if look.tie:
        t = E.box((x, y - 0.195 * b, 1.0 * s), (0.045, 0.02, 0.36 * s), look.tie, 0.005, "BG")
        parent(t, root)
    # head
    hc = (x, y, 1.47 * s)
    head = empty(f"{name}_head", (x, y, 1.27 * s), root)
    rig["head"] = head
    neck = E.cyl((x, y, 1.3 * s), 0.055, 0.1, look.skin, "BG")
    parent(neck, root)
    hb = E.ball(hc, 0.22, look.skin, "BG", scale=(1.0, 0.95, 1.05), sub=3)
    parent(hb, head)
    for side in (-1, 1):
        ear = E.ball((x + side * 0.215, y, hc[2]), 0.05, look.skin, "BG", scale=(0.6, 1, 1.2))
        parent(ear, head)
    # hair
    if look.hair_style != "bald":
        hair = E.ball((x, y + 0.06, hc[2] + 0.1), 0.225, look.hair, "BG", scale=(1.04, 1.0, 0.8), sub=3)
        parent(hair, head)
    if look.hair_style == "bun":
        bun = E.ball((x, y + 0.08, hc[2] + 0.27), 0.09, look.hair, "BG")
        parent(bun, head)
    if look.beard:
        bd = E.ball((x, y - 0.03, hc[2] - 0.1), 0.19, look.hair, "BG", scale=(1.0, 0.9, 0.7))
        parent(bd, head)
    # eyes, pupils, lids, brows, mouth (front of the face is -Y)
    fz = hc[2] + 0.02
    rig["eyes"], rig["lids"], rig["brows"] = [], [], []
    for side in (-1, 1):
        ex = x + side * 0.08
        eye = E.ball((ex, y - 0.19, fz), 0.05, E.P["white"], "BG", scale=(0.85, 0.5, 1.0))
        parent(eye, head)
        pu = E.ball((ex, y - 0.215, fz), 0.026, E.P["black"], "BG", scale=(1, 0.5, 1))
        parent(pu, head)
        rig["eyes"].append(pu)
        lid = E.ball((ex, y - 0.195, fz + 0.05), 0.052, look.skin, "BG", scale=(0.9, 0.5, 0.15))
        parent(lid, head)
        rig["lids"].append(lid)
        br = E.box((ex, y - 0.2, fz + 0.085), (0.075, 0.02, 0.018), E.P["navy"], 0.006, "BG")
        parent(br, head)
        rig["brows"].append(br)
        if look.glasses:
            bpy.ops.mesh.primitive_torus_add(major_radius=0.058, minor_radius=0.008,
                                             location=(ex, y - 0.225, fz), rotation=(math.pi / 2, 0, 0))
            g = bpy.context.active_object
            g.data.materials.append(E.mat(E.P["navy"]))
            E._link(g, "BG")
            parent(g, head)
    mouth = E.ball((x, y - 0.2, hc[2] - 0.085), 0.045, "#5B2633", "BG", scale=(1.0, 0.4, 0.3))
    parent(mouth, head)
    rig["mouth"] = mouth
    # arms: shoulder pivot -> upper arm, elbow pivot -> forearm + hand
    rig["arms"] = {}
    sleeve = look.jacket or look.shirt
    for side in (-1, 1):
        sx = x + side * 0.2 * b
        sz = 1.2 * s
        shp = empty(f"{name}_sh{side}", (sx, y, sz), root)
        up = E.cyl((sx, y, sz - 0.14), 0.05 * b, 0.28, sleeve, "BG")
        parent(up, shp)
        elp = empty(f"{name}_el{side}", (sx, y, sz - 0.28), shp)
        lo = E.cyl((sx, y, sz - 0.41), 0.045 * b, 0.26, sleeve, "BG")
        parent(lo, elp)
        hand = E.ball((sx, y, sz - 0.56), 0.055, look.skin, "BG")
        parent(hand, elp)
        rig["arms"][side] = (shp, elp)
    rig["base_head_z"] = head.location.z
    return rig


def pose_rig(rig, po, facing):
    """Map the 2D pose parameters onto the 3D rig."""
    root = rig["root"]
    root.rotation_euler = (0, math.radians(-po.lean * 0.6), math.radians(-22 * facing))
    h = rig["head"]
    h.rotation_euler = (math.radians(-po.head_nod * 0.6), math.radians(po.head_tilt),
                        math.radians(-po.head_turn * 30))
    for side in (-1, 1):
        shp, elp = rig["arms"][side]
        sh = po.r_sh if side == 1 else po.l_sh
        el = po.r_el if side == 1 else po.l_el
        shp.rotation_euler = (math.radians(-min(sh, 90) * 0.35), math.radians(-side * sh), 0)
        elp.rotation_euler = (math.radians(-el * 0.35), math.radians(side * el * 0.8), 0)
    open_ = {"X": 0.25, "A": 0.3, "B": 0.6, "C": 1.0, "D": 1.5, "E": 1.2, "F": 0.9, "G": 0.6, "H": 1.0}
    wide = {"F": 0.6, "E": 0.8}
    m = rig["mouth"]
    o = open_.get(po.mouth, 0.3) + po.mouth_open_extra
    m.scale = (wide.get(po.mouth, 1.0) * (1 + 0.25 * po.smile), 0.4, 0.25 + 0.35 * o)
    for lid in rig["lids"]:
        closed = 1 - po.eye_open
        lid.scale = (0.9, 0.5, 0.15 + 0.9 * max(closed, po.eyes_happy * 0.6))
    for i, br in enumerate(rig["brows"]):
        side = -1 if i == 0 else 1
        br.rotation_euler = (0, math.radians(side * po.brow_in * 18), 0)
    for pu in rig["eyes"]:
        pu.scale = (1, 0.5, 1)


def render(audio_dir, frames_dir, start, end, fps, samples):
    import bpy
    import env_build as E
    from render_scene import Actor, build_shots, ease_in_out
    from scene_spec import BLOCKING, CAST

    os.makedirs(frames_dir, exist_ok=True)
    tl = json.load(open(os.path.join(audio_dir, "timeline.json")))
    total = tl["duration"]
    E.reset()
    E.MARKS.clear()
    cam = E.build_office()
    E.setup_render(1280, 720, samples)
    s = bpy.context.scene
    s.cycles.max_bounces = 3
    fs = s.view_layers[0].freestyle_settings
    fs.linesets[0].collection = bpy.data.collections["BG"]
    s.render.line_thickness = 1.6
    s.render.film_transparent = False
    actors, rigs = {}, {}
    for key in CAST:
        mark, facing = BLOCKING[key]
        mx, my, _ = E.MARKS[mark]
        actors[key] = Actor(key, tl, mark, facing, total)
        rigs[key] = build_character(E, CAST[key], mx, my, facing, key)
    shots = build_shots(tl)
    base_loc = cam.location.copy()
    times = []
    for fi in range(start, end + 1):
        t = fi / fps
        if t > total:
            break
        t0 = time.time()
        for key, a in actors.items():
            po = a.pose(t)
            r = rigs[key]
            mark, facing = BLOCKING[key]
            off, moving = a.offset_m(t)
            r["root"].location.x = E.MARKS[mark][0] + off
            r["root"].location.z = 0.03 * abs(moving)
            pose_rig(r, po, facing)
        # camera: same shot plan, zoom = longer lens, aim at the target
        k = 0
        for j, (st, *_rest) in enumerate(shots):
            if st <= t:
                k = j
        st = shots[k][0]
        en = shots[k + 1][0] if k + 1 < len(shots) else total
        shot = shots[k][1]
        u = (t - st) / max(en - st, 1e-3)
        z = shot["z0"] + (shot["z1"] - shot["z0"]) * ease_in_out(u)
        cam.data.lens = 26 * z
        tg = shot["target"]
        xs = {kk: rigs[kk]["root"].location.x for kk in rigs}
        if tg == "wide":
            aim = (0, 2, 1.15)
        elif tg == "both":
            aim = (sum(xs.values()) / 2, 0, 1.1)
        else:
            other = [v for kk, v in xs.items() if kk != tg][0]
            aim = (xs[tg] + (other - xs[tg]) * 0.18, 0, 1.25)
        pan = shot.get("pan", 0.0) + (shot.get("pan1", shot.get("pan", 0.0)) - shot.get("pan", 0.0)) * ease_in_out(u)
        from mathutils import Vector
        a3 = Vector((aim[0] + pan * 6 / z, aim[1], aim[2]))
        cam.location = base_loc
        cam.rotation_euler = (a3 - base_loc).to_track_quat("-Z", "Y").to_euler()
        s.render.filepath = os.path.join(frames_dir, f"f_{fi:05d}.png")
        bpy.ops.render.render(write_still=True)
        times.append(time.time() - t0)
        print(f"[B] frame {fi} {times[-1]:.1f}s", flush=True)
    stats = {"start": start, "end": end, "frames": len(times),
             "render_seconds": round(sum(times), 1),
             "sec_per_frame": round(sum(times) / max(len(times), 1), 2)}
    json.dump(stats, open(os.path.join(frames_dir, f"stats_{start:05d}.json"), "w"))
    print("[B] chunk done", stats)


def finish(audio_dir, frames_dir, out_mp4, fps):
    """Same style pass + captions as version A, then encode."""
    from PIL import Image
    import numpy as np
    from render_scene import Captions, Grader, W, H
    from palette import PALETTE as P, hex_to_rgb
    tl = json.load(open(os.path.join(audio_dir, "timeline.json")))
    total = tl["duration"]
    grader, caps = Grader(), Captions(tl)
    files = sorted(f for f in os.listdir(frames_dir) if f.startswith("f_"))
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", "24", "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                           "-crf", "18", "-pix_fmt", "yuv420p", out_mp4], stdin=subprocess.PIPE)
    navy = np.array([int(c * 255) for c in hex_to_rgb(P["navy"])], np.float32)
    n24 = int(math.ceil(total * 24))
    cache = {}
    for i in range(n24):
        t = i / 24
        src = min(int(t * fps), len(files) - 1)
        if src not in cache:
            cache.clear()
            cache[src] = Image.open(os.path.join(frames_dir, files[src])).convert("RGB")
        out = Image.fromarray(grader(cache[src], i))
        caps.draw(out, t)
        fade = min(1.0, t / 0.4, (total - t) / 0.6)
        if fade < 1:
            a = np.asarray(out).astype(np.float32)
            out = Image.fromarray((a * max(fade, 0) + navy * (1 - max(fade, 0))).astype(np.uint8))
        ff.stdin.write(out.tobytes())
    ff.stdin.close()
    ff.wait()
    print("[B] encoded", out_mp4)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("mode")
    ap.add_argument("args", nargs="+")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=10 ** 6)
    ap.add_argument("--fps", type=int, default=12)
    ap.add_argument("--samples", type=int, default=16)
    a = ap.parse_args(argv)
    if a.mode == "render":
        render(*a.args, start=a.start, end=a.end, fps=a.fps, samples=a.samples)
    else:
        finish(*a.args, fps=a.fps)
