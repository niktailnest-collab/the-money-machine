"""One bright world, one orange figure to follow (Blender Cycles). Counts are exact: 15 people, 10,000 people, 189 tokens of $1,000.
python3 day.py SHOT OUT [--w --h --spp --f a:b --gpu --part i/n --len frames]   shots: fifteen ads crowd pays left end"""
import argparse, math, os, random, sys, time, bpy
import numpy as np
from mathutils import Vector
P = argparse.ArgumentParser(); P.add_argument("shot"); P.add_argument("out"); P.add_argument("--w", type=int, default=1920); P.add_argument("--h", type=int, default=1080); P.add_argument("--spp", type=int, default=90); P.add_argument("--f", default=""); P.add_argument("--gpu", action="store_true"); P.add_argument("--part", default="0/1"); P.add_argument("--len", type=int, default=0); A = P.parse_args()
HERE = os.path.dirname(os.path.abspath(__file__)); FONT = HERE + "/../../identity/mona-bold.ttf"; LEN = A.len or dict(fifteen=200, ads=150, crowd=130, pays=170, left=260, end=170)[A.shot]; random.seed(11)
bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; C = S.collection; S.render.fps = 24; S.frame_start = 1; S.frame_end = LEN
def mat(n, col, rough=.5, metal=0., trans=0., coat=0., emit=0., ior=None):
    m = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal; b.inputs["Transmission Weight"].default_value = trans; b.inputs["Coat Weight"].default_value = coat
    if emit: b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = emit
    if ior: b.inputs["IOR"].default_value = ior
    return m
FLOOR = mat("floor", (.80, .775, .735), .62); WHITE = mat("white", (.86, .85, .83), .42, coat=.2); ORANGE = mat("orange", (1., .17, .012), .34, coat=.4); BLACK = mat("black", (.015, .016, .02), .35, coat=.4); GLASS = mat("glass", (.98, 1, 1), .0, trans=1., ior=1.2); INK = mat("ink", (.02, .021, .025), .4)
def smooth(o):
    for p in o.data.polygons: p.use_smooth = True
def person():
    """A small turned figure: soft shoulders, round head."""
    prof = [(0, 0), (.135, 0), (.15, .02), (.142, .12), (.125, .28), (.128, .40), (.118, .46), (.08, .505), (.045, .52), (0, .522)]; n = 28; v = []; f = []
    for r, z in prof: v += [(r * math.cos(2 * math.pi * k / n), .82 * r * math.sin(2 * math.pi * k / n), z) for k in range(n)]
    for i in range(len(prof) - 1): f += [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for k in range(n)]
    bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=18, radius=.098, location=(0, 0, .625)); h = bpy.context.object; hv = [tuple(h.matrix_world @ x.co) for x in h.data.vertices]; b0 = len(v); f += [tuple(b0 + i for i in p.vertices) for p in h.data.polygons]; v += hv; bpy.data.objects.remove(h)
    me = bpy.data.meshes.new("person"); me.from_pydata(v, [], f); me.update()
    for p in me.polygons: p.use_smooth = True
    return me
MW = person(); MW.materials.append(WHITE); MO = MW.copy(); MO.materials.clear(); MO.materials.append(ORANGE)
def put(me, x, y, z=0, rz=0., parent=None, sc=1.):
    o = bpy.data.objects.new("o", me); C.objects.link(o); o.location = (x, y, z); o.rotation_euler = (0, 0, rz); o.scale = (sc,) * 3
    if parent: o.parent = parent
    return o
def box(x, y, z, sx, sy, sz, m, bev=.03):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z)); o = bpy.context.object; o.scale = (sx, sy, sz); bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); o.data.materials.append(m); b = o.modifiers.new("b", "BEVEL"); b.width = bev; b.segments = 4; smooth(o); o.modifiers.new("n", "WEIGHTED_NORMAL"); return o
def token():
    bpy.ops.mesh.primitive_cylinder_add(vertices=56, radius=.17, depth=.045); o = bpy.context.object; b = o.modifiers.new("b", "BEVEL"); b.width = .01; b.segments = 3; b.limit_method = "ANGLE"; bpy.ops.object.modifier_apply(modifier="b"); smooth(o); me = o.data; me.materials.append(ORANGE); bpy.data.objects.remove(o); return me
TK = token()
def key(o, path, frames):
    for f, v in frames: setattr(o, path, v); o.keyframe_insert(path, frame=f)
def cam(keys, focus, lens=50, fs=2.8):
    c = bpy.data.cameras.new("c"); o = bpy.data.objects.new("c", c); C.objects.link(o); S.camera = o; c.lens = lens; c.clip_end = 400; c.dof.use_dof = True; c.dof.aperture_fstop = fs; T = bpy.data.objects.new("t", None); C.objects.link(T); F = bpy.data.objects.new("f", None); C.objects.link(F); c.dof.focus_object = F; q = o.constraints.new("TRACK_TO"); q.target = T; q.track_axis = "TRACK_NEGATIVE_Z"; q.up_axis = "UP_Y"
    key(o, "location", [(f, p) for f, p, t in keys]); key(T, "location", [(f, t) for f, p, t in keys]); key(F, "location", focus)
def text(s, size, x, y, z, m, ext=.06, align="CENTER"):
    t = bpy.data.curves.new("t", "FONT"); t.body = s; t.size = size; t.extrude = ext; t.bevel_depth = .008; t.bevel_resolution = 2; t.align_x = align; t.font = bpy.data.fonts.load(FONT, check_existing=True); t.materials.append(m); o = bpy.data.objects.new("t", t); C.objects.link(o); o.location = (x, y, z); o.rotation_euler = (math.pi / 2, 0, 0); return o
# daylight: low warm sun with long soft shadows, pale sky fill
W = bpy.data.worlds.new("w"); S.world = W; W.use_nodes = True; W.node_tree.nodes["Background"].inputs[0].default_value = (.86, .90, 1., 1); W.node_tree.nodes["Background"].inputs[1].default_value = .62
su = bpy.data.lights.new("sun", "SUN"); su.energy = 4.3; su.angle = .045; su.color = (1, .88, .73); so = bpy.data.objects.new("sun", su); C.objects.link(so); so.rotation_euler = (math.radians(63), 0, math.radians(-52))
bpy.ops.mesh.primitive_plane_add(size=600); fl = bpy.context.object; fl.data.materials.append(FLOOR)

GRID = [(i, j) for j in range(100) for i in range(100)]  # exactly 10,000 places
def place(i, j): r = random.Random(i * 1009 + j); return ((i - 49.5) * .62 + r.uniform(-.13, .13) + (.31 if j % 2 else 0), 2.6 + j * .62 + r.uniform(-.13, .13))
R15 = random.Random(4); FIRST = []
while len(FIRST) < 15:
    q = (R15.randint(40, 60), R15.randint(1, 17))
    if all(abs(q[0] - a) + abs(q[1] - b) > 2 for a, b in FIRST): FIRST.append(q)
HERO = (0, 0)
if A.shot in ("fifteen", "crowd", "end"):
    box(0, 0, .09, 1.15, .95, .18, WHITE, .05); put(MO, 0, 0, .18, sc=1.12)
if A.shot == "fifteen":
    for k, (i, j) in enumerate(FIRST): x, y = place(i, j); put(MW, x, y, rz=random.uniform(-.5, .5))
    cam([(1, (.75, -1.55, 1.02), (.02, 1.5, .62)), (70, (.95, -2.3, 1.25), (0, 2.2, .55)), (LEN, (1.8, -12.5, 6.2), (0, 7.5, 0))], [(1, (0, 0, .85)), (58, (0, 0, .85)), (92, (0, 4, .4)), (LEN, (0, 3, .3))], 40, 2.0)
elif A.shot in ("crowd", "end"):
    for j in range(100):
        e = bpy.data.objects.new("row", None); C.objects.link(e)
        if A.shot == "crowd": f0 = 8 + j ** .72 * 2.75; key(e, "location", [(1, (0, 0, -.95)), (f0, (0, 0, -.95)), (f0 + 7, (0, 0, .05)), (f0 + 11, (0, 0, 0))])
        for i in range(100):
            x, y = place(i, j); first = (i, j) in FIRST
            if first: put(MO if A.shot == "end" else MW, x, y)
            else: put(MW, x, y, rz=random.uniform(-.4, .4), parent=e)
    if A.shot == "crowd": cam([(1, (1.0, -3.0, 1.35), (0, 2.6, .5)), (26, (1.0, -3.3, 1.5), (0, 3.2, .5)), (LEN, (2.6, -10.5, 9.5), (0, 17, 0))], [(1, (0, 1.5, .5)), (50, (0, 7, .3)), (LEN, (0, 9, .3))], 34, 3.2)
    else: cam([(1, (2.4, -8.5, 7.4), (0, 9, 0)), (LEN, (.9, -3.0, 2.0), (0, 4.4, .35))], [(1, (0, 6, .3)), (LEN, (0, 3.4, .4))], 36, 2.6)
elif A.shot == "ads":
    put(MO, -1.55, .15, rz=.2, sc=1.12); bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=.62, depth=.012, location=(1.35, 0, .003)); h = bpy.context.object; h.data.materials.append(mat("hole", (.002, .002, .003), 1.)); bpy.ops.mesh.primitive_torus_add(major_radius=.64, minor_radius=.022, major_segments=96, location=(1.35, 0, .012)); r = bpy.context.object; r.data.materials.append(WHITE); smooth(r)
    n = 11
    for k in range(n):  # tokens roll in one after another and nothing returns
        o = put(TK, 0, 0); f0 = 4 + k * 9.5; o.rotation_mode = "XYZ"; y = random.uniform(-.12, .12); fs = []
        for u in range(0, 33, 2):
            t = u / 32; x = -1.2 + 2.45 * t; o.location = (x, y, .17 if t < .86 else .17 - ((t - .86) / .14) ** 1.6 * .55); o.rotation_euler = (math.pi / 2, (x + 1.2) / .17, 0); o.keyframe_insert("location", frame=f0 + u); o.keyframe_insert("rotation_euler", frame=f0 + u)
        for f, hd in ((0, True), (f0, False), (f0 + 33, True)): o.hide_render = hd; o.keyframe_insert("hide_render", frame=f)
    cam([(1, (-1.9, -4.2, 1.25), (-.5, 0, .35)), (LEN, (1.0, -3.7, 2.2), (.55, 0, .12))], [(1, (-1.4, 0, .5)), (60, (.9, -.2, .1)), (LEN, (1.2, -.3, .05))], 48, 1.8)
elif A.shot == "pays":
    for k in range(46): put(MW, -4.3 + (k % 8) * .36 + random.uniform(-.07, .07), .55 + (k // 8) * .42 + random.uniform(-.07, .07), rz=random.uniform(.6, 1.4))
    box(0, .75, .45, 1.15, 1.05, .9, WHITE, .09); box(0, .235, .56, .72, .03, .36, ORANGE, .012); put(MO, -.02, -.62, sc=1.12, rz=.3); X = 3.0; box(X, .8, 1.05, 1.15, 1.1, 2.1, BLACK, .05); led = []
    for r in range(9):
        L = mat(f"l{r}", (.55, .75, 1), .4, emit=1.); box(X, .238, .3 + r * .2, .86, .02, .035, L, .004); e = L.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
        for f in range(1, LEN, 3): e.default_value = 9 if random.random() < .5 else .4; e.keyframe_insert("default_value", frame=f)
    def stream(x0, x1, y, z, n, gap, me, off=0):
        for k in range(n):
            o = put(me, x0, y, z); f0 = off + k * gap - 40
            for f, x in ((f0, x0), (f0 + 44, x1)): o.location = (x, y, z); o.keyframe_insert("location", frame=f)
            a = o.animation_data.action; fc = a.layers[0].strips[0].channelbags[0].fcurves if hasattr(a, "layers") else a.fcurves
            for c in fc:
                for kp in c.keyframe_points: kp.interpolation = "LINEAR"
            for f, hd in ((f0 - 1, True), (f0, False), (f0 + 44, True)): o.hide_render = hd; o.keyframe_insert("hide_render", frame=f)
    BLUE = mat("blue", (.05, .09, .9), .35, coat=.4); bpy.ops.mesh.primitive_cube_add(size=1); b = bpy.context.object; b.scale = (.2, .13, .05); bpy.ops.object.transform_apply(scale=True); m = b.modifiers.new("b", "BEVEL"); m.width = .02; m.segments = 3; bpy.ops.object.modifier_apply(modifier="b"); smooth(b); BQ = b.data; BQ.materials.append(BLUE); bpy.data.objects.remove(b)
    stream(-1.75, -.6, .5, .03, 34, 6, BQ); stream(.6, 2.42, .95, .03, 34, 6, BQ, 20); stream(.6, 2.42, .45, .03, 30, 7, TK, 48)
    cam([(1, (-3.0, -4.6, 1.75), (-1.6, .5, .4)), (62, (.2, -5.6, 1.9), (.5, .4, .6)), (LEN, (1.7, -5.3, 1.8), (1.55, .4, .7))], [(1, (-1.6, .5, .3)), (62, (0, -.6, .6)), (LEN, (1.7, .4, .3))], 42, 2.4)
elif A.shot == "left":
    D = np.load(HERE + "/sim_left.npz")["D"]; vx, vy = 1.15, .55; N = len(D); G = max(1, int((LEN * .40) / 60 * 1)); off = Vector((vx, vy - .4, 0))
    for i in range(189):
        o = put(TK, 0, 0); o.rotation_mode = "QUATERNION"; q = None
        for f in range(N):
            v = D[f, i]; w = v[3:] if q is None or float((v[3:] * q).sum()) > 0 else -v[3:]; q = w
            if f and f < N - 1 and abs(D[f, i] - D[f - 1, i]).max() < 1e-4 and abs(D[f + 1, i] - D[f, i]).max() < 1e-4: continue
            o.location = Vector(v[:3]) + off; o.rotation_quaternion = w; o.keyframe_insert("location", frame=f + 12); o.keyframe_insert("rotation_quaternion", frame=f + 12)
    h, w_, d, t = 1.35, 1.3, 1.0, .03; box(vx, vy, -.03, w_ + .14, d + .14, .1, WHITE, .02)
    for x, y, sx, sy in ((0, -d / 2, w_ + t, t), (0, d / 2, w_ + t, t), (-w_ / 2, 0, t, d - t), (w_ / 2, 0, t, d - t)): box(vx + x, vy + y, h / 2 + .02, sx, sy, h, GLASS, .005)
    put(MO, -.55, .25, rz=-.5, sc=1.35)
    cam([(1, (-1.5, -3.4, 1.0), (.35, .4, .62)), (LEN, (.9, -4.6, 1.25), (-.35, .4, .82))], [(1, (vx, .05, .5)), (LEN, (.2, .1, .6))], 46, 2.2)
R = S.render; R.engine = "CYCLES"; R.resolution_x = A.w; R.resolution_y = A.h; Y = S.cycles; Y.samples = A.spp; Y.use_adaptive_sampling = True; Y.adaptive_threshold = .03; Y.use_denoising = True; Y.denoiser = "OPENIMAGEDENOISE"; Y.max_bounces = 8; Y.transmission_bounces = 8; Y.sample_clamp_indirect = 6; Y.caustics_refractive = False; Y.caustics_reflective = False
R.use_motion_blur = True; R.motion_blur_shutter = .4; R.use_persistent_data = True; R.image_settings.file_format = "JPEG"; R.image_settings.quality = 96; S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - Medium High Contrast"; S.view_settings.exposure = .25
if A.gpu:
    p = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try: p.compute_device_type = kind; p.get_devices(); ds = [d for d in p.devices if d.type == kind]
        except Exception as e: print(kind, e); continue
        if ds:
            for d in p.devices: d.use = d.type == kind
            Y.device = "GPU"; print("rendering on", kind); break
    try: Y.denoising_use_gpu = True
    except Exception as e: print(e)
os.makedirs(A.out, exist_ok=True); a, b = (map(int, A.f.split(":")) if A.f else (1, LEN)); i, n = map(int, A.part.split("/"))
for f in range(a, b + 1)[i::n]:
    out = f"{A.out}/{f:04d}.jpg"
    if os.path.exists(out): continue
    t = time.time(); S.frame_set(f); R.filepath = out; bpy.ops.render.render(write_still=True); print("frame", f, round(time.time() - t, 1), flush=True)
