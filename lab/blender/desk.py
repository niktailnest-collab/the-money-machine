"""The channel's one place: an oak desk under a window (Blender Cycles). Every 3D shot is a photograph taken in this room.
python3 desk.py SHOT OUT --room DIR [--w --h --spp --f a:b --gpu --part i/n --len frames --time dawn|morning]   shots: faces fifteen ads box crowd
Room rules: window on the left, 50-85 mm lens, shallow focus, one slow camera move per shot, orange only on money and on what matters."""
import argparse, glob, math, os, random, sys, time, bpy, cv2, numpy as np
from mathutils import Vector
P = argparse.ArgumentParser(); P.add_argument("shot"); P.add_argument("out"); P.add_argument("--room", required=True); P.add_argument("--w", type=int, default=1920); P.add_argument("--h", type=int, default=1080); P.add_argument("--spp", type=int, default=110); P.add_argument("--f", default=""); P.add_argument("--gpu", action="store_true"); P.add_argument("--part", default="0/1"); P.add_argument("--len", type=int, default=0); P.add_argument("--time", default=""); A = P.parse_args()
LEN = A.len or dict(faces=72, fifteen=70, ads=158, box=160, crowd=152)[A.shot]; DAY = A.time or dict(faces="dawn", fifteen="dawn", ads="dawn", box="morning", crowd="morning")[A.shot]; random.seed(3); RM = A.room
bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; C = S.collection; S.render.fps = 24; S.frame_start = 1; S.frame_end = LEN
def mat(n, col=(.8, .8, .8), rough=.5, metal=0., trans=0., coat=0., emit=0., tex=None, img=None, scale=1.):
    m = bpy.data.materials.new(n); m.use_nodes = True; N = m.node_tree; b = N.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal; b.inputs["Transmission Weight"].default_value = trans; b.inputs["Coat Weight"].default_value = coat
    if emit: b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = emit
    if tex:
        co = N.nodes.new("ShaderNodeTexCoord"); mp = N.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale,) * 3; N.links.new(co.outputs["Object"], mp.inputs["Vector"])
        def im(f, data=True):
            t = N.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(f"{RM}/h/{tex}/{f}.jpg", check_existing=True); t.projection = "BOX"; t.projection_blend = .1
            if data: t.image.colorspace_settings.name = "Non-Color"
            N.links.new(mp.outputs["Vector"], t.inputs["Vector"]); return t
        d = im("Diffuse", False); hs = N.nodes.new("ShaderNodeHueSaturation"); hs.inputs["Saturation"].default_value = .95; hs.inputs["Value"].default_value = 1.75; N.links.new(d.outputs[0], hs.inputs["Color"]); N.links.new(hs.outputs[0], b.inputs["Base Color"]); N.links.new(im("Rough").outputs[0], b.inputs["Roughness"]); nm = N.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = .55; N.links.new(im("nor_gl").outputs[0], nm.inputs["Color"]); N.links.new(nm.outputs[0], b.inputs["Normal"])
    return m
def smooth(o):
    for p in o.data.polygons: p.use_smooth = True
def box(x, y, z, sx, sy, sz, m, bev=.03, seg=4):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z)); o = bpy.context.object; o.scale = (sx, sy, sz); bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); o.data.materials.append(m)
    if bev: b = o.modifiers.new("b", "BEVEL"); b.width = bev; b.segments = seg; smooth(o); o.modifiers.new("n", "WEIGHTED_NORMAL")
    return o
def key(o, path, fr):
    for f, v in fr: setattr(o, path, v); o.keyframe_insert(path, frame=f)
def cam(keys, focus, lens=65, fs=2.0):
    c = bpy.data.cameras.new("c"); o = bpy.data.objects.new("c", c); C.objects.link(o); S.camera = o; c.lens = lens; c.dof.use_dof = True; c.dof.aperture_fstop = fs; c.dof.aperture_blades = 9; T = bpy.data.objects.new("t", None); C.objects.link(T); F = bpy.data.objects.new("f", None); C.objects.link(F); c.dof.focus_object = F; q = o.constraints.new("TRACK_TO"); q.target = T; q.track_axis = "TRACK_NEGATIVE_Z"; q.up_axis = "UP_Y"; key(o, "location", [(f, p) for f, p, t in keys]); key(T, "location", [(f, t) for f, p, t in keys]); key(F, "location", focus)
def area(x, y, z, tx, ty, tz, w, h, power, col):
    l = bpy.data.lights.new("a", "AREA"); l.shape = "RECTANGLE"; l.size = w; l.size_y = h; l.energy = power; l.color = col; o = bpy.data.objects.new("a", l); C.objects.link(o); o.location = (x, y, z); o.rotation_euler = (Vector((tx, ty, tz)) - o.location).to_track_quat("-Z", "Y").to_euler(); return o

dawn = DAY == "dawn"
# ---- light: the same window, two times of day
W = bpy.data.worlds.new("w"); S.world = W; W.use_nodes = True; N = W.node_tree; bg = N.nodes["Background"]; e = N.nodes.new("ShaderNodeTexEnvironment"); e.image = bpy.data.images.load(f"{RM}/h/lebombo/lebombo.hdr"); co = N.nodes.new("ShaderNodeTexCoord"); mp = N.nodes.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value[2] = math.radians(200); N.links.new(co.outputs["Generated"], mp.inputs["Vector"]); N.links.new(mp.outputs[0], e.inputs["Vector"])
hs = N.nodes.new("ShaderNodeHueSaturation"); hs.inputs["Saturation"].default_value = .35; N.links.new(e.outputs[0], hs.inputs["Color"]); mx = N.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1.; mx.inputs[7].default_value = (.42, .58, 1., 1) if dawn else (1., .96, .9, 1); N.links.new(hs.outputs[0], mx.inputs[6]); N.links.new(mx.outputs[2], bg.inputs[0]); bg.inputs[1].default_value = .34 if dawn else .95
WIN = (.46, .62, 1.) if dawn else (1., .955, .89)
area(-15, 7.5, 9.5, 1, 1, 0, 9, 8, 2100 if dawn else 5200, WIN)
area(-7, -8, 5.5, 0, 0, .5, 5, 3, 260 if dawn else 900, WIN)  # the room gives a little back, so faces read
if not dawn:  # morning sun through the window bars
    su = bpy.data.lights.new("s", "SUN"); su.energy = 7.5; su.angle = .012; su.color = (1, .83, .62); so = bpy.data.objects.new("s", su); C.objects.link(so); d = Vector((1., -.10, -.52)); so.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); fr = mat("frame", (.9, .9, .88), .5)
    for k in range(-3, 5): b = box(-11, k * 2.9 + .6, 6.2, .16, .34, 16, fr, 0); b.visible_camera = False
    for z in (2.2, 5.6, 9.0): b = box(-11, 1, z, .16, 26, .3, fr, 0); b.visible_camera = False
OAK = mat("oak", tex="oak_veneer_01", scale=.11); box(0, 1.2, -.3, 17, 7.6, .6, OAK, .06)
wall = mat("wall", (.70, .69, .67), .9); bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 13, 0)); o = bpy.context.object; o.scale = (80, 1, 60); o.rotation_euler = (math.pi / 2, 0, 0); o.scale = (80, 60, 1); o.data.materials.append(wall)
# the view behind the desk is the same window and plants as in the photographic scenes, far out of focus
pm = bpy.data.materials.new("plate"); pm.use_nodes = True; n = pm.node_tree; n.nodes.clear(); t = n.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(f"{RM}/plate.jpg"); em = n.nodes.new("ShaderNodeEmission"); ou = n.nodes.new("ShaderNodeOutputMaterial"); mm = n.nodes.new("ShaderNodeMix"); mm.data_type = "RGBA"; mm.blend_type = "MULTIPLY"; mm.inputs[0].default_value = 1.; mm.inputs[7].default_value = (.10, .165, .33, 1) if dawn else (.95, .92, .86, 1); n.links.new(t.outputs[0], mm.inputs[6]); n.links.new(mm.outputs[2], em.inputs[0]); em.inputs[1].default_value = 1.; n.links.new(em.outputs[0], ou.inputs[0])
bpy.ops.mesh.primitive_plane_add(size=1, location=(7.0 if A.shot == "ads" else -2.0, 11.5, 6.6 if A.shot != "ads" else 4.6)); o = bpy.context.object; o.scale = (30, 13.6, 1); o.rotation_euler = (math.pi / 2, 0, 0); o.data.materials.append(pm); o.visible_shadow = False; o.visible_diffuse = False
def gltf(name, loc, rz=0., sc=10.):
    b4 = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f"{RM}/h/{name}/{name}.gltf"); new = [o for o in bpy.data.objects if o not in b4]; r = bpy.data.objects.new(name, None); C.objects.link(r)
    for o in new:
        if o.parent is None: o.parent = r
    r.location = loc; r.scale = (sc,) * 3; r.rotation_euler = (0, 0, rz); return r
if A.shot not in ("ads",): gltf("potted_plant_04", (-5.2, 4.1, 0), .5, 9.)
# mug
CER = mat("mug", (.018, .018, .02), .42, coat=.25); bpy.ops.mesh.primitive_cylinder_add(vertices=72, radius=.42, depth=.95, location=(4.0, 1.9, .475)); m_ = bpy.context.object; m_.data.materials.append(CER); bv = m_.modifiers.new("b", "BEVEL"); bv.width = .05; bv.segments = 5; bv.limit_method = "ANGLE"; smooth(m_); m_.modifiers.new("n", "WEIGHTED_NORMAL"); bpy.ops.mesh.primitive_torus_add(major_radius=.24, minor_radius=.055, major_segments=48, location=(4.45, 1.9, .5), rotation=(math.pi / 2, 0, 0)); h_ = bpy.context.object; h_.data.materials.append(CER); smooth(h_); bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=.36, depth=.01, location=(4.0, 1.9, .955)); bpy.context.object.data.materials.append(mat("coffee", (.02, .008, .003), .08))
# lamp glow at dawn: small, warm, from the right
if dawn: area(6.2, -2.2, 3.6, .3, .2, .3, .7, .7, 330, (1., .60, .30))
# laptop: plain, no maker's mark, showing the real page
AL = mat("alu", (.60, .61, .62), .34, 1.); LX, LY = -.1, 2.6
def laptop():
    box(LX, LY, .075, 3.5, 2.4, .13, AL, .04); box(LX, LY + .25, .145, 3.1, 1.15, .012, mat("keys", (.03, .03, .033), .6), .006)
    kc = mat("keycap", (.045, .045, .05), .5)
    for r in range(5):
        for c in range(13): box(LX - 1.44 + c * .24, LY - .19 + r * .215, .158, .205, .18, .016, kc, .008, 2)
    box(LX, LY - .78, .143, 1.15, .72, .006, mat("pad", (.52, .53, .54), .3, .9), .01)
    lid = bpy.data.objects.new("lid", None); C.objects.link(lid); lid.location = (LX, LY + 1.17, .15); L_ = box(0, 0, 0, 3.5, .07, 2.3, AL, .03); L_.location = (0, .035, 1.15); L_.parent = lid; bz = box(0, 0, 0, 3.44, .012, 2.24, mat("bezel", (.008, .008, .01), .15, coat=.6), .02); bz.location = (0, -.004, 1.15); bz.parent = lid
    sm = bpy.data.materials.new("screen"); sm.use_nodes = True; n = sm.node_tree; b = n.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.01, .01, .01, 1); b.inputs["Roughness"].default_value = .3; b.inputs["Specular IOR Level"].default_value = .12; t = n.nodes.new("ShaderNodeTexImage"); v = f"{RM}/screen.mp4"
    if A.shot == "box" and os.path.exists(v): t.image = bpy.data.images.load(v); t.image.source = "MOVIE"; t.image_user.frame_duration = 400; t.image_user.use_auto_refresh = True; t.image_user.frame_start = 1
    else: t.image = bpy.data.images.load(f"{RM}/screen.png")
    n.links.new(t.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = .5 if dawn else 1.0
    bpy.ops.mesh.primitive_plane_add(size=1); s = bpy.context.object; s.scale = (3.30, 3.30 * 9 / 16, 1); s.rotation_euler = (math.pi / 2, 0, 0); s.location = (0, -.012, 1.16); s.parent = lid; s.data.materials.append(sm); lid.rotation_euler = (math.radians(-17), 0, 0); return s
if A.shot != "ads": laptop()
# paper people: photo on card, white cut edge, small foot
CARD = mat("card", (.88, .87, .84), .7)
def standee(f, H=1.12):
    a = cv2.imread(f, -1); k = 560 / a.shape[0]; al = cv2.resize(a[..., 3], None, fx=k, fy=k, interpolation=cv2.INTER_AREA); c = max(cv2.findContours((al > 127).astype("u1"), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea); c = cv2.approxPolyDP(c, 1.3, True)[:, 0].astype("f8"); h, w = al.shape; ys = c[:, 1].max(); q = H / h; pts = [((x - w / 2) * q, (ys - y) * q) for x, y in c]
    cu = bpy.data.curves.new("s", "CURVE"); cu.dimensions = "2D"; cu.fill_mode = "BOTH"; cu.extrude = .016; sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1); sp.use_cyclic_u = True
    for p, (x, y) in zip(sp.points, pts): p.co = (x, y, 0, 1)
    o = bpy.data.objects.new("s", cu); C.objects.link(o); bpy.context.view_layer.objects.active = o; [x.select_set(False) for x in bpy.data.objects]; o.select_set(True); bpy.ops.object.convert(target="MESH"); o = bpy.context.object; me = o.data; me.materials.clear(); me.materials.append(CARD); m = bpy.data.materials.new("ph"); m.use_nodes = True; n = m.node_tree; b = n.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .55; t = n.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(f, check_existing=True); n.links.new(t.outputs[0], b.inputs["Base Color"]); me.materials.append(m); uv = me.uv_layers.new(name="u") if not me.uv_layers else me.uv_layers[0]
    for p in me.polygons:
        if abs(p.normal.z) > .9: p.material_index = 1
        for li in p.loop_indices: v = me.vertices[me.loops[li].vertex_index].co; uv.data[li].uv = ((v.x / q + w / 2) / w, 1 - (ys - v.y / q) / h)
    bpy.data.objects.remove(o); return me, w * q
PF = sorted(glob.glob(f"{RM}/p/*.png")); BASE = mat("foot", (.86, .85, .82), .6)
def stand(me, x, y, rz, sc=1.):
    o = bpy.data.objects.new("p", me); C.objects.link(o); o.rotation_euler = (math.pi / 2, 0, rz); o.location = (x, y, .03); o.scale = (sc,) * 3; return o
bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=.17, depth=.03); fo = bpy.context.object; bm = fo.modifiers.new("b", "BEVEL"); bm.width = .008; bpy.ops.object.modifier_apply(modifier="b"); smooth(fo); FOOT = fo.data; FOOT.materials.append(BASE); bpy.data.objects.remove(fo)
def foot(x, y, sc=1.): o = bpy.data.objects.new("ft", FOOT); C.objects.link(o); o.location = (x, y, .015); o.scale = (sc, sc, 1); return o
if A.shot in ("faces", "fifteen", "crowd"): ST = [standee(f)[0] for f in PF]; print(len(ST), "different people")
if A.shot in ("faces", "fifteen"):
    spots = [(-1.9, -.55), (-1.25, -.05), (-.75, -.85), (-.2, -.2), (.35, -.75), (.95, -.1), (1.5, -.7), (2.15, -.25), (-2.5, .15), (-1.75, .6), (-.55, .55), (.35, .5), (1.25, .65), (2.0, .55), (2.75, .15)]
    for k, (x, y) in enumerate(spots): rz = random.uniform(-.28, .28); stand(ST[k % len(ST)], x, y, rz); foot(x, y)
    if A.shot == "faces": cam([(1, (-2.9, -5.2, .95), (-1.1, -.4, .72)), (LEN, (-1.7, -5.3, .98), (-.1, -.4, .72))], [(1, (-1.2, -.6, .7)), (LEN, (.1, -.6, .7))], 85, 1.3)
    else: cam([(1, (.6, -7.4, 1.7), (.1, 0, .62)), (LEN, (1.3, -12.2, 3.7), (.1, .7, .5))], [(1, (.1, -.5, .6)), (LEN, (.1, 0, .6))], 62, 1.6)
elif A.shot == "ads":
    TO = mat("orange", (1., .19, .018), .3, .25, coat=.5); bpy.ops.mesh.primitive_cylinder_add(vertices=72, radius=.36, depth=.075); o = bpy.context.object; b = o.modifiers.new("b", "BEVEL"); b.width = .016; b.segments = 3; b.limit_method = "ANGLE"; bpy.ops.object.modifier_apply(modifier="b"); smooth(o); TK = o.data; TK.materials.append(TO); bpy.data.objects.remove(o); R = .36; EDGE = 8.47
    for k in range(7):  # coins roll the length of the desk and drop off the end; the last goes on the word "nothing", then the desk is empty
        o = bpy.data.objects.new("c", TK); C.objects.link(o); o.rotation_mode = "XYZ"; y = random.uniform(-.55, .35); f0 = 94 - 46 - k * 15; v = 6.2 / 46; x0 = EDGE - 6.2; tilt = random.uniform(-.05, .05)
        for f in range(max(-12, f0), min(LEN, f0 + 74) + 1):
            u = f - f0; x = x0 + v * u
            if x <= EDGE: p = (x, y + tilt * u * .02, R); a = (x - x0) / R; r = (math.pi / 2 + tilt, a, 0)
            else: t = (x - EDGE) / v / 24; p = (EDGE + (x - EDGE) * .8, y, R - 49 * t * t * 1.0); r = (math.pi / 2 + tilt, (EDGE - x0) / R + t * 9, 0)
            o.location = p; o.rotation_euler = r; o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
    cam([(1, (4.6, -5.3, 1.75), (6.6, .1, .3)), (LEN, (7.0, -5.6, 2.05), (8.2, 0, .05))], [(1, (6.4, -.35, .35)), (LEN, (8.3, -.3, .3))], 62, 1.4)
elif A.shot == "box": cam([(1, (2.3, -4.9, 2.65), (.15, 3.0, 1.0)), (100, (.02, 1.95, 1.42), (LX - .06, LY + 1.5, 1.27)), (LEN, (-.10, 2.15, 1.38), (LX - .10, LY + 1.5, 1.27))], [(1, (-.1, 3.7, 1.2)), (100, (-.1, 3.95, 1.3)), (LEN, (-.1, 3.95, 1.3))], 50, 2.4)
elif A.shot == "crowd":  # 500 card people, each for 20 users: 10,000
    pl = []; r = random.Random(5); row = 0; y = -1.2  # clear wood in front: the number stands there
    while len(pl) < 500 and y < 4.9:
        x = -7.9 + (row % 2) * .17
        while x < 7.9:
            q = (x + r.uniform(-.06, .06), y + r.uniform(-.05, .05))
            if not (abs(q[0] - LX) < 1.95 and 1.25 < q[1] < 4.3) and not (math.hypot(q[0] - 4.1, q[1] - 1.9) < .75) and not (math.hypot(q[0] + 5.6, q[1] - 4.) < 1.0): pl.append(q)
            x += .305
        y += .38; row += 1
    print("places", len(pl)); r.shuffle(pl); pl = pl[:500]; pl.sort(key=lambda q: math.hypot(q[0] - LX, (q[1] - 1.2) * 1.4) + r.uniform(0, .7))
    for k, (x, y) in enumerate(pl):
        o = stand(ST[r.randrange(len(ST))], x, y, r.uniform(-.25, .25), .74); f0 = 6 + k * 3.2 if k < 11 else 42 + ((k - 11) / 489) ** .7 * 52; z = o.location.z
        for f, dz, s in ((1, 0, 0.), (f0, 0, 0.), (f0 + 4, .10, .80), (f0 + 7, 0, .74)): o.location.z = z + dz; o.scale = (s,) * 3; o.keyframe_insert("location", frame=f); o.keyframe_insert("scale", frame=f)
    cam([(1, (-1.2, -7.9, 1.5), (-.1, 1.6, .62)), (LEN, (1.4, -12.8, 5.2), (0, .8, .3))], [(1, (-.1, .2, .5)), (LEN, (0, -.6, .4))], 48, 1.8)
R_ = S.render; R_.engine = "CYCLES"; R_.resolution_x = A.w; R_.resolution_y = A.h; Y = S.cycles; Y.samples = A.spp; Y.use_adaptive_sampling = True; Y.adaptive_threshold = .025; Y.use_denoising = True; Y.denoiser = "OPENIMAGEDENOISE"; Y.max_bounces = 7; Y.sample_clamp_indirect = 6; Y.caustics_refractive = False; Y.caustics_reflective = False
R_.use_motion_blur = True; R_.motion_blur_shutter = .5; R_.use_persistent_data = True; R_.image_settings.file_format = "JPEG"; R_.image_settings.quality = 96; S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - Medium High Contrast"; S.view_settings.exposure = .1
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
os.makedirs(A.out, exist_ok=True); a, b = (map(int, A.f.split(":")) if A.f else (1, LEN)); i, n_ = map(int, A.part.split("/"))
for f in list(range(a, b + 1))[i::n_]:
    out = f"{A.out}/{f:04d}.jpg"
    if os.path.exists(out): continue
    t = time.time(); S.frame_set(f); R_.filepath = out; bpy.ops.render.render(write_still=True); print("frame", f, round(time.time() - t, 1), flush=True)
