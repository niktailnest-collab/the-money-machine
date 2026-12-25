"""Product-film 3D (Blender Cycles): tokens pour into a glass vault, an AI server takes its share, what is left is weighed.
python3 till.py SHOT OUT_DIR [--w 1920 --h 1080 --spp 96 --f a:b --step 1 --gpu N/M]   shots: pour, serve, left, count, launch.
The money is always counted: in `left` one token is $1,000 and there are exactly 189; in `count` one token is $1 million."""
import argparse, math, os, random, sys, bpy
from mathutils import Vector
P = argparse.ArgumentParser(); P.add_argument("shot"); P.add_argument("out"); P.add_argument("--w", type=int, default=1920); P.add_argument("--h", type=int, default=1080)
P.add_argument("--spp", type=int, default=96); P.add_argument("--f", default=""); P.add_argument("--step", type=int, default=1); P.add_argument("--gpu", action="store_true"); P.add_argument("--part", default="0/1"); P.add_argument("--sim", action="store_true", help="run the token physics once and save it"); A = P.parse_args()
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../identity/mona-bold.ttf"); FPS = 24; LEN = dict(pour=86, serve=130, left=220, count=126, launch=80)[A.shot]
bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; C = S.collection; random.seed(7)
S.render.fps = FPS; S.frame_start = 1; S.frame_end = LEN

def mat(name, col=(.8, .8, .8), rough=.4, metal=0., trans=0., emit=None, es=0., coat=0., bump=0.):
    m = bpy.data.materials.new(name); m.use_nodes = True; n = m.node_tree; b = n.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal; b.inputs["Transmission Weight"].default_value = trans; b.inputs["Coat Weight"].default_value = coat
    if emit: b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = es
    if bump:
        t = n.nodes.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = 180; k = n.nodes.new("ShaderNodeBump"); k.inputs["Strength"].default_value = bump; n.links.new(t.outputs["Fac"], k.inputs["Height"]); n.links.new(k.outputs["Normal"], b.inputs["Normal"])
        r = n.nodes.new("ShaderNodeMapRange"); r.inputs["To Min"].default_value = rough * .7; r.inputs["To Max"].default_value = min(1, rough * 1.5); t2 = n.nodes.new("ShaderNodeTexNoise"); t2.inputs["Scale"].default_value = 3.5; n.links.new(t2.outputs["Fac"], r.inputs["Value"]); n.links.new(r.outputs["Result"], b.inputs["Roughness"])
    return m
ORANGE = mat("orange", (1., .19, .018), .27, .3, coat=.6); STEEL = mat("steel", (.55, .56, .58), .28, 1.); BLACK = mat("black", (.012, .013, .015), .38, .2, bump=.03)
GLASS = mat("glass", (.97, .99, 1.), .0, 0, 1.); GLASS.node_tree.nodes["Principled BSDF"].inputs["IOR"].default_value = 1.22; FLOOR = mat("floor", (.018, .02, .024), .22, 0, coat=.3, bump=.012); WHITE = mat("white", (.85, .85, .83), .5)
def led(n, c, s): return mat(n, (0, 0, 0), .4, emit=c, es=s)

def add(op, m=None, bev=0., seg=3, **k):
    op(**k); o = bpy.context.object
    if m: o.data.materials.append(m)
    if bev:
        b = o.modifiers.new("b", "BEVEL"); b.width = bev; b.segments = seg; b.limit_method = "ANGLE"
    for p in o.data.polygons: p.use_smooth = True
    if bev: o.modifiers.new("n", "WEIGHTED_NORMAL").keep_sharp = True
    return o
def box(x, y, z, sx, sy, sz, m, bev=.02):
    o = add(bpy.ops.mesh.primitive_cube_add, None, 0, size=1, location=(x, y, z)); o.scale = (sx, sy, sz); bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if m: o.data.materials.append(m)
    b = o.modifiers.new("b", "BEVEL"); b.width = bev; b.segments = 3; return o
def rigid(o, kind="ACTIVE", shape="CONVEX_HULL", mass=.02, fr=.45, re=.18):
    bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.rigidbody.object_add(type=kind); r = o.rigid_body; r.collision_shape = shape; r.mass = mass; r.friction = fr; r.restitution = re; r.use_margin = True; r.collision_margin = .001; r.linear_damping = .05; r.angular_damping = .12; o.select_set(False); return o
def token_mesh():
    o = add(bpy.ops.mesh.primitive_cylinder_add, ORANGE, 0, vertices=48, radius=.17, depth=.045); b = o.modifiers.new("b", "BEVEL"); b.width = .009; b.segments = 2; b.limit_method = "ANGLE"
    bpy.ops.object.modifier_apply(modifier="b"); me = o.data; bpy.data.objects.remove(o); return me
def area(x, y, z, tx, ty, tz, w, h, power, col=(1, 1, 1)):
    l = bpy.data.lights.new("a", "AREA"); l.shape = "RECTANGLE"; l.size = w; l.size_y = h; l.energy = power; l.color = col; o = bpy.data.objects.new("a", l); C.objects.link(o); o.location = (x, y, z); o.rotation_euler = (Vector((tx, ty, tz)) - o.location).to_track_quat("-Z", "Y").to_euler(); return o
def cam(keys, focus, lens=70, fs=2.2):
    c = bpy.data.cameras.new("c"); o = bpy.data.objects.new("c", c); C.objects.link(o); S.camera = o; c.lens = lens; c.dof.use_dof = True; c.dof.aperture_fstop = fs; c.dof.aperture_blades = 9; T = bpy.data.objects.new("t", None); C.objects.link(T); q = o.constraints.new("TRACK_TO"); q.target = T; q.track_axis = "TRACK_NEGATIVE_Z"; q.up_axis = "UP_Y"
    F = bpy.data.objects.new("f", None); C.objects.link(F); c.dof.focus_object = F
    for f, p, t in keys: o.location = p; o.keyframe_insert("location", frame=f); T.location = t; T.keyframe_insert("location", frame=f)
    for f, p in focus: F.location = p; F.keyframe_insert("location", frame=f)
    return o
def vault(x, y, z, w, d, h, t=.035):
    out = [box(x, y - d / 2, z + h / 2, w + t, t, h, GLASS, .006), box(x, y + d / 2, z + h / 2, w + t, t, h, GLASS, .006), box(x - w / 2, y, z + h / 2, t, d - t, h, GLASS, .006), box(x + w / 2, y, z + h / 2, t, d - t, h, GLASS, .006)]
    base = box(x, y, z - .05, w + .16, d + .16, .1, BLACK, .015)
    if A.sim:
        for o in out: rigid(o, "PASSIVE", "BOX")
        rigid(base, "PASSIVE", "BOX")
        for gx, gy, sx, sy in ((-w / 2 - .5, 0, 1, d + 2), (w / 2 + .5, 0, 1, d + 2), (0, -d / 2 - .5, w + 2, 1), (0, d / 2 + .5, w + 2, 1)):  # unseen chute above the rim, so every token goes in
            g = box(x + gx * 1.0, y + gy, z + h + 20, sx, sy, 40, None, .001); g.modifiers.clear(); g.hide_render = True; rigid(g, "PASSIVE", "BOX", fr=.05)
    return out

w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.012, .015, .022, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 1
fl = add(bpy.ops.mesh.primitive_plane_add, FLOOR, 0, size=60, location=(0, 0, -.1))
if A.sim: rigid(fl, "PASSIVE", "BOX", re=.05)
_p = add(bpy.ops.mesh.primitive_plane_add, None, 0, size=.13); PL = _p.data; bpy.data.objects.remove(_p); WIN = {}
# out-of-focus city: small lights far behind, warm and cool
for b in range(26):
    bx = -19 + b * 1.5 + random.uniform(-.4, .4); by = random.uniform(15, 22); bh = random.uniform(1.6, 7.5) * (1 if abs(bx) > 4 else .7); bw = random.uniform(.8, 1.5); c = random.choice([(1, .6, .28), (1, .74, .45), (.6, .76, 1), (1, .82, .6)])
    for zz in range(int(bh / .3)):
        for xx in range(int(bw / .24)):
            if random.random() > (.13 if A.shot == "count" else .24): continue
            k = random.choice([5, 9, 16]); m = bpy.data.materials.get(f"{c}{k}") or led(f"{c}{k}", c, k); q = bpy.data.objects.new("w", WIN[m.name]) if m.name in WIN else None
            if not q: me = PL.copy(); me.materials.clear(); me.materials.append(m); WIN[m.name] = me; q = bpy.data.objects.new("w", me)
            C.objects.link(q); q.location = (bx + xx * .24, by, .1 + zz * .3); q.rotation_euler = (math.pi / 2, 0, 0)
area(-4.5, -1.5, 5.5, 0, 0, .8, 3.2, 1.2, 420, (1, .93, .86)); area(5, 3.5, 3.2, 0, 0, .8, .7, 4.0, 520, (.72, .84, 1)); area(0, -6, 2.4, 0, 0, .6, 5, .5, 60).visible_glossy = False
TK = token_mesh(); TOKS = []
def tok(x, y, z, rot=None):
    o = bpy.data.objects.new("k", TK); C.objects.link(o); o.location = (x, y, z); o.rotation_euler = rot or (random.random() * 6, random.random() * 6, 0); return o

if A.shot == "pour":
    vault(0, 0, 0, 1.75, 1.25, 1.55); (setattr(S.rigidbody_world, "substeps_per_frame", 12), setattr(S.rigidbody_world, "solver_iterations", 20)) if A.sim else None
    for i in range(330):
        o = tok(random.uniform(-.45, .45), random.uniform(-.25, .25), 2.2 + i * .082); (rigid(o, shape="CYLINDER", mass=.02) if A.sim else None); TOKS.append(o)
    cam([(1, (-2.4, -6.6, 1.0), (-.1, 0, .78)), (LEN, (.9, -5.9, 1.35), (0, 0, .78))], [(1, (0, -.5, .5))], 62, .95)
elif A.shot == "serve":
    # server: black slab, rows of drives, each row lights when a request arrives, and a token slides in
    X = 1.25; box(X, .35, 1.25, 1.55, 1.5, 2.5, BLACK, .04); rows = 9
    for r in range(rows):
        z = .28 + r * .245; box(X, -.42, z, 1.36, .06, .19, mat("d", (.03, .032, .036), .32, .9), .012)
        for k in range(5): box(X - .5 + k * .2, -.456, z, .14, .012, .11, mat("v", (.006, .006, .007), .6), .004)
        L = led(f"L{r}", (.35, .62, 1), 0); box(X + .56, -.46, z, .09, .02, .035, L, .004); [box(X - .5 + k * .2, -.468, z - .075, .05, .01, .014, L, .002) for k in range(5)]; e = L.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
        for f in range(1, LEN, 3): e.default_value = (26 if (random.random() < (.12 if f < 44 else .72)) else 1.0); e.keyframe_insert("default_value", frame=f)
    box(-.65, -.62, .35, 2.5, .5, .07, STEEL, .012); [box(sx, -.62, .12, .06, .4, .42, STEEL, .01) for sx in (-1.7, .2)]
    slot = box(X - .56, -.455, .47, .1, .05, .26, led("slot", (.95, .3, .05), 3), .004)
    n = 26
    for i in range(n):
        o = tok(0, 0, 0, (0, 0, 0)); t0 = 1 + i * 7 - 60
        for f in range(1, LEN + 1, 2):
            u = (f - t0) / 74; x = -2.2 + 2.95 * max(0, u); o.location = (x, -.62, .41); o.rotation_euler = (0, 0, u * 5); o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
        for f in (1, LEN): pass
        if t0 + 74 < LEN: 
            o.hide_render = False; o.keyframe_insert("hide_render", frame=max(1, t0)); o.hide_render = True; o.keyframe_insert("hide_render", frame=t0 + 74)
    area(1.4, -3.4, 4.2, X, -.4, 1.1, 1.6, .25, 130, (.8, .88, 1)); cam([(1, (-2.7, -4.0, 1.0), (-.5, -.45, .5)), (46, (-1.2, -4.9, 1.2), (.45, -.2, .8)), (LEN, (.3, -6.3, 1.5), (.85, 0, 1.05))], [(1, (-1.0, -.8, .42)), (40, (.5, -.7, .45)), (60, (X, -.47, .9)), (LEN, (X, -.47, 1.1))], 50, 1.0)
elif A.shot == "left":
    vault(0, .4, 0, 1.3, 1.0, 1.35); (setattr(S.rigidbody_world, "substeps_per_frame", 12), setattr(S.rigidbody_world, "solver_iterations", 20)) if A.sim else None
    for i in range(189):
        o = tok(random.uniform(-.35, .35), .4 + random.uniform(-.2, .2), 1.5 + i * .075); (rigid(o, shape="CYLINDER", mass=.02) if A.sim else None); TOKS.append(o)
    fnt = bpy.data.fonts.load(FONT); BR = mat("num", (.93, .93, .9), .3, .0, coat=.7)
    def wide(q):
        t = bpy.data.curves.new("q", "FONT"); t.body = q; t.size = 1.2; t.font = fnt; o = bpy.data.objects.new("q", t); C.objects.link(o); bpy.context.view_layer.update(); d = o.dimensions.x; bpy.data.objects.remove(o); return d
    full = "$189,000"; W0 = wide(full)
    for i, (ch, f0) in enumerate(zip(full, (122, 124, 127, 130, 143, 146, 149, 152))):
        t = bpy.data.curves.new("t", "FONT"); t.body = ch; t.size = 1.2; t.extrude = .11; t.bevel_depth = .01; t.bevel_resolution = 3; t.align_x = "RIGHT"; t.font = fnt; t.materials.append(BR)
        o = bpy.data.objects.new("t", t); C.objects.link(o); o.rotation_euler = (math.pi / 2, 0, 0); cx = -W0 / 2 + wide(full[:i + 1]) + (.03 * i - .1)
        for f, z in ((1, 4.2), (f0 - 7, 4.2), (f0, 0), (f0 + 3, .06), (f0 + 6, 0)): o.location = (cx, -1.15, z + .145); o.keyframe_insert("location", frame=f)
        for lc in o.animation_data.action.layers[0].strips[0].channelbags[0].fcurves if hasattr(o.animation_data.action, "layers") else o.animation_data.action.fcurves:
            lc.keyframe_points[1].interpolation = "QUAD"; lc.keyframe_points[1].easing = "EASE_IN"
    e1, e2, e3 = -W0 / 2 - .16, -W0 / 2 + wide("$189") + .0, -W0 / 2 + wide("$189,") + .06; e4 = W0 / 2 + .16  # a gap in the plinth keeps the comma a comma
    for a_, b_ in ((e1, e2), (e3, e4)): box((a_ + b_) / 2, -1.15, .02, b_ - a_, .5, .24, BLACK, .012)
    area(-2.5, -5.5, 3.4, 0, -1.1, .4, 3.5, .6, 150, (1, .95, .9))
    cam([(1, (-1.5, -3.7, .75), (0, .3, .5)), (100, (-.5, -4.2, .95), (0, .2, .5)), (134, (.2, -8.3, 1.15), (0, -.5, .72)), (LEN, (.9, -8.8, 1.35), (0, -.4, .72))], [(1, (0, -.05, .4)), (104, (0, -.05, .4)), (126, (0, -1.2, .4))], 50, 1.1)
elif A.shot == "launch":
    # a field of dark phones; exactly fifteen light up
    ON = sorted(random.sample([(i, j) for i in range(13, 28) for j in range(3, 15)], 15), key=lambda q: random.random()); DARK = mat("phone", (.01, .011, .013), .12, .0, coat=1.)
    for i in range(40):
        for j in range(26):
            x, y = (i - 19.5) * .52, -2.6 + j * .86; o = box(x, y, -.06, .38, .72, .05, None, .03); 
            if (i, j) in ON:
                m = led(f"on{i}_{j}", (1., .3, .05), 0); e = m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]; f0 = 31 + ON.index((i, j)) * 1.3
                for f, v in ((1, 0), (f0, 0), (f0 + 3, 5), (f0 + 7, 2.4)): e.default_value = v; e.keyframe_insert("default_value", frame=f)
                m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.01, .011, .013, 1); o.data.materials.append(m)
            else: o.data.materials.append(DARK)
    cam([(1, (-1.6, -6.0, 2.1), (0, 1.0, 0)), (LEN, (.9, -6.9, 3.4), (.2, 2.4, 0))], [(1, (0, 2.0, 0))], 42, 1.1)
else:
    # one token = $1 million. Five to a layer, so 80, 100, 150, 200 and 250 tokens stand exactly to scale
    fnt = bpy.data.fonts.load(FONT); INK = mat("ink", (.9, .9, .88), .45, emit=(1, 1, .97), es=.55); PALE = mat("pale", (.9, .9, .88), .5, emit=(1, 1, .96), es=.16); TP = TK.copy(); TP.materials.clear(); TP.materials.append(PALE)
    D = [(80, "$80M", "Price, Jun 2025", 1), (100, "$100M", "Mar 2026", 26), (150, "$150M", "May 2026", 32), (200, "$200M", "Aug 2026", 38), (250, "$250M", "Nov 2026", 44)]
    def word(s_, size, x, y, z, m):
        t = bpy.data.curves.new("t", "FONT"); t.body = s_; t.size = size; t.extrude = .012; t.align_x = "CENTER"; t.font = fnt; t.materials.append(m); o = bpy.data.objects.new("t", t); C.objects.link(o); o.location = (x, y, z); o.rotation_euler = (math.pi / 2, 0, 0); return o
    for c, (v, big, small, f0) in enumerate(D):
        cx = -2.9 + c * 1.38 + (0 if c == 0 else .22); box(cx, 0, .17, 1.16, 1.0, .54, BLACK, .018); top = .44
        for sx, sy, lx, ly in ((0, -.42, .84, .015), (0, .42, .84, .015), (-.42, 0, .015, .84), (.42, 0, .015, .84)): box(cx + sx, sy, top + 1.22, lx, ly, 2.44, GLASS, .003)
        for i in range(v):
            L_, k = divmod(i, 5); a = k * 2 * math.pi / 5 + L_ * .63; o = bpy.data.objects.new("k", TP if c == 0 else TK); C.objects.link(o); q = (cx + .215 * math.cos(a), .215 * math.sin(a), top + .023 + L_ * .046); t0 = f0 + i / v * (18 if c == 0 else 30)
            for f, z in ((t0 - 8, 3.6), (t0, q[2])): o.location = (q[0], q[1], z); o.keyframe_insert("location", frame=f)
            if t0 - 8 > 1: o.hide_render = True; o.keyframe_insert("hide_render", frame=0); o.hide_render = False; o.keyframe_insert("hide_render", frame=t0 - 8)
        word(big, .30, cx, -.515, .15, INK); word(small, .118, cx, -.515, -.01, INK)
    area(-1, -7, 3.2, 0, 0, .8, 6, .5, 130).visible_glossy = False
    cam([(1, (-4.2, -6.2, 1.25), (-1.9, 0, .75)), (52, (-.4, -9.9, 1.8), (.05, 0, 1.28)), (LEN, (.8, -10.1, 2.0), (.08, 0, 1.3))], [(1, (-2.6, -.4, .5)), (52, (.3, -.5, .8))], 46, 1.6)

R = S.render; R.engine = "CYCLES"; R.resolution_x = A.w; R.resolution_y = A.h; Y = S.cycles; Y.samples = A.spp; Y.use_adaptive_sampling = True; Y.adaptive_threshold = .03; Y.use_denoising = True; Y.max_bounces = 10; Y.transmission_bounces = 10; Y.glossy_bounces = 5; Y.sample_clamp_indirect = 6; Y.caustics_refractive = False; Y.caustics_reflective = False
R.use_motion_blur = True; R.motion_blur_shutter = .45; R.use_persistent_data = True; R.image_settings.file_format = "JPEG"; R.image_settings.quality = 96
S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - Medium High Contrast"; S.view_settings.exposure = .35
if A.gpu:
    p = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try: p.compute_device_type = kind; p.get_devices(); ds = [d for d in p.devices if d.type == kind]
        except Exception as e: print(kind, e); continue
        if ds:
            for d in p.devices: d.use = d.type == kind
            Y.device = "GPU"; print("rendering on", kind, [d.name for d in ds]); break
Y.denoiser = "OPENIMAGEDENOISE"  # Kaggle's machines lack the OptiX denoiser
try: Y.denoising_use_gpu = A.gpu
except Exception as e: print(e)
os.makedirs(A.out, exist_ok=True)
if A.shot in ("pour", "left"):
    import numpy as np; SIM = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"sim_{A.shot}.npz"); N = LEN if A.shot == "pour" else 100
    if A.sim:
        S.rigidbody_world.point_cache.frame_end = N; D = np.zeros((N, len(TOKS), 7), "f4")
        for f in range(1, N + 1):
            S.frame_set(f); dg = bpy.context.evaluated_depsgraph_get()
            for i, o in enumerate(TOKS): m = o.evaluated_get(dg).matrix_world; D[f - 1, i] = (*m.translation, *m.to_quaternion())
        np.savez_compressed(SIM, D=D.astype("f2") if False else D); z = D[-1, :, 2]; print("saved", D.shape, "inside the vault:", int(((abs(D[-1, :, 0]) < .9) & (z < 1.7)).sum()), "highest", round(float(z.max()), 2)); sys.exit()
    D = np.load(SIM)["D"]
    for i, o in enumerate(TOKS):
        o.rotation_mode = "QUATERNION"; q = None
        for f in range(N):
            v = D[f, i]; w_ = v[3:] if q is None or float((v[3:] * q).sum()) > 0 else -v[3:]; q = w_
            if f and f < N - 1 and abs(D[f, i] - D[f - 1, i]).max() < 1e-4 and abs(D[f + 1, i] - D[f, i]).max() < 1e-4: continue
            o.location = v[:3]; o.rotation_quaternion = w_; o.keyframe_insert("location", frame=f + 1); o.keyframe_insert("rotation_quaternion", frame=f + 1)
a, b = (map(int, A.f.split(":")) if A.f else (1, LEN)); i, n = map(int, A.part.split("/"))
import time
for f in list(range(a, b + 1, A.step))[i::n]:
    out = f"{A.out}/{f:04d}.jpg"
    if os.path.exists(out): continue
    t = time.time(); S.frame_set(f); R.filepath = out; bpy.ops.render.render(write_still=True); print("frame", f, round(time.time() - t, 1), flush=True)
