"""Build stylised 3D environments in Blender (pure code, no downloaded assets)
and render them as layered plates for the 2D compositor.

Usage:  python env_build.py <env> <out_dir> [--w 2560 --h 1440 --samples 48]
env: office | garage | street | all

Outputs per environment:
  <env>_bg.png      everything behind the characters
  <env>_fg.png      foreground objects in front of the characters (transparent)
  <env>_marks.json  where characters stand (screen position + scale in pixels)
"""
import argparse
import json
import math
import os
import random
import sys
import time

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from palette import PALETTE as P, hex_to_linear  # noqa: E402

_MATS = {}


# ---------------------------------------------------------------- helpers
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MATS.clear()
    for name in ("BG", "FG", "DETAIL"):
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)


def mat(colour, rough=0.75, emit=None, strength=0.0, metal=0.0):
    key = (colour, rough, emit, strength, metal)
    if key in _MATS:
        return _MATS[key]
    m = bpy.data.materials.new(f"m_{len(_MATS)}")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*hex_to_linear(colour), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = 0.25
    if emit:
        b.inputs["Emission Color"].default_value = (*hex_to_linear(emit), 1)
        b.inputs["Emission Strength"].default_value = strength
    _MATS[key] = m
    return m


def _link(obj, layer):
    for c in obj.users_collection:
        c.objects.unlink(obj)
    bpy.data.collections[layer].objects.link(obj)


def box(loc, size, colour, bevel=0.015, layer="BG", rough=0.75, emit=None,
        strength=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    o.data.materials.append(mat(colour, rough, emit, strength))
    _link(o, layer)
    return o


def cyl(loc, r, depth, colour, layer="BG", verts=32, rot=(0, 0, 0), r2=None,
        emit=None, strength=0.0, rough=0.75):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth,
                                            location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r2,
                                        depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat(colour, rough, emit, strength))
    _link(o, layer)
    return o


def ball(loc, r, colour, layer="BG", scale=(1, 1, 1), sub=2, emit=None, strength=0.0):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=r, location=loc)
    o = bpy.context.active_object
    o.scale = scale
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat(colour, 0.8, emit, strength))
    _link(o, layer)
    return o


def plant(x, y, size=1.0, layer="BG", pot=P["coral"]):
    cyl((x, y, 0.22 * size), 0.22 * size, 0.44 * size, pot, layer, r2=0.17 * size)
    rnd = random.Random(int(x * 100 + y * 10))
    for i in range(9):
        a = i / 9 * math.tau
        rr = rnd.uniform(0.05, 0.22) * size
        ball((x + math.cos(a) * rr, y + math.sin(a) * rr,
              (0.55 + rnd.uniform(0, 0.55)) * size),
             rnd.uniform(0.16, 0.24) * size,
             P["leaf"] if i % 3 else P["leaf_dark"], layer,
             scale=(1, 1, rnd.uniform(1.0, 1.5)))


def books(x0, x1, y, z, depth=0.22, layer="BG", seed=1):
    rnd = random.Random(seed)
    cols = [P["coral"], P["teal"], P["gold"], P["navy"], P["plum"], P["cream"], P["teal_light"]]
    x = x0
    while x < x1 - 0.05:
        w = rnd.uniform(0.04, 0.09)
        h = rnd.uniform(0.2, 0.32)
        tilt = 0 if rnd.random() > 0.12 else 0.18
        box((x + w / 2, y, z + h / 2), (w, depth, h), rnd.choice(cols), 0.004, layer,
            rot=(0, tilt, 0))
        x += w + 0.008


def light_area(loc, rot, size, power, colour, shape="RECTANGLE", size_y=None):
    d = bpy.data.lights.new("area", "AREA")
    d.energy = power
    d.color = hex_to_linear(colour)
    d.shape = shape
    d.size = size
    if size_y:
        d.size_y = size_y
    o = bpy.data.objects.new("area", d)
    o.location = loc
    o.rotation_euler = rot
    bpy.context.scene.collection.objects.link(o)
    return o


def light_point(loc, power, colour, radius=0.1):
    d = bpy.data.lights.new("pt", "POINT")
    d.energy = power
    d.color = hex_to_linear(colour)
    d.shadow_soft_size = radius
    o = bpy.data.objects.new("pt", d)
    o.location = loc
    bpy.context.scene.collection.objects.link(o)


def sun(rot, strength, colour, angle=0.08):
    d = bpy.data.lights.new("sun", "SUN")
    d.energy = strength
    d.color = hex_to_linear(colour)
    d.angle = angle
    o = bpy.data.objects.new("sun", d)
    o.rotation_euler = rot
    bpy.context.scene.collection.objects.link(o)


def world(top, bottom, strength=1.0):
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*hex_to_linear(bottom), 1)
    ramp.color_ramp.elements[1].color = (*hex_to_linear(top), 1)
    ramp.color_ramp.elements[0].position = 0.45
    nt.links.new(tc.outputs["Window"], sep.inputs[0])
    nt.links.new(sep.outputs[1], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = strength
    nt.links.new(bg.outputs[0], out.inputs[0])


def camera(loc, look_at, lens=28):
    d = bpy.data.cameras.new("cam")
    d.lens = lens
    o = bpy.data.objects.new("cam", d)
    o.location = loc
    direction = Vector(look_at) - Vector(loc)
    o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    bpy.context.scene.camera = o
    return o


# ---------------------------------------------------------------- sets
MARKS = {}  # name -> world position of feet


def build_office():
    random.seed(3)
    # floor with planks
    box((0, 0.5, -0.05), (12, 11, 0.1), P["wood"], 0)
    for i in range(-14, 15):
        box((i * 0.42, 0.5, 0.001), (0.03, 11, 0.004), P["wood_dark"], 0, layer="DETAIL")
    # back wall with teal wainscot
    box((0, 4.1, 2), (12, 0.2, 4), P["cream"], 0)
    box((0, 3.98, 0.55), (12, 0.06, 1.1), P["teal"], 0.01)
    box((0, 3.94, 1.12), (12, 0.1, 0.06), P["teal_dark"], 0.01)
    # right wall
    box((5.6, 0.5, 2), (0.2, 11, 4), P["sand"], 0)
    # left wall with a big window (x=-5.6)
    wx = -5.6
    box((wx, -2.5, 2), (0.2, 5, 4), P["sand"], 0)
    box((wx, 3.4, 2), (0.2, 1.2, 4), P["sand"], 0)
    box((wx, 0.4, 0.45), (0.2, 4.8, 0.9), P["sand"], 0)
    box((wx, 0.4, 3.55), (0.2, 4.8, 0.9), P["sand"], 0)
    for yy in (-1.98, 0.4, 2.78):
        box((wx + 0.05, yy, 2), (0.16, 0.08, 2.3), P["white"], 0.01)
    box((wx + 0.05, 0.4, 2), (0.16, 4.8, 0.06), P["white"], 0.01)
    box((wx + 0.12, 0.4, 0.88), (0.3, 4.9, 0.06), P["white"], 0.01)
    # city outside the window
    rnd = random.Random(7)
    for i in range(14):
        h = rnd.uniform(2.5, 9)
        yy = -2 + i * 0.4 + rnd.uniform(-0.1, 0.1)
        b = box((-12 - rnd.uniform(0, 5), yy, h / 2 - 1), (2, 0.35, h), P["teal_dark"], 0,
                emit=P["teal_dark"], strength=0.4)
    # ceiling
    box((0, 0.5, 4.05), (12, 11, 0.1), P["cream"], 0)
    # bookshelf on back wall
    sx = -3.2
    for sxx in (-0.82, 0.82):  # hollow shelf frame: two sides + top
        box((sx + sxx, 3.8, 1.1), (0.06, 0.45, 2.2), P["wood_dark"], 0.01)
    box((sx, 3.8, 2.18), (1.7, 0.45, 0.06), P["wood_dark"], 0.01)
    box((sx, 3.98, 1.1), (1.55, 0.05, 2.05), P["wood"], 0.0)
    for k in range(4):
        z = 0.15 + k * 0.52
        box((sx, 3.75, z), (1.55, 0.4, 0.04), P["wood_dark"], 0.005)
        books(sx - 0.75, sx + 0.75, 3.72, z + 0.02, seed=k + 3)
    # framed growth chart on back wall
    box((0.9, 3.98, 2.35), (1.6, 0.05, 1.05), P["navy"], 0.01)
    box((0.9, 3.95, 2.35), (1.45, 0.03, 0.9), P["cream"], 0)
    for k, hh in enumerate([0.18, 0.28, 0.24, 0.42, 0.62]):
        box((0.4 + k * 0.25, 3.92, 1.98 + hh / 2), (0.16, 0.03, hh),
            [P["teal"], P["teal"], P["coral"], P["gold"], P["gold"]][k], 0)
    # wall clock
    cyl((3.1, 3.98, 2.6), 0.32, 0.06, P["white"], rot=(math.pi / 2, 0, 0))
    cyl((3.1, 4.0, 2.6), 0.36, 0.05, P["navy"], rot=(math.pi / 2, 0, 0))
    box((3.1, 3.94, 2.68), (0.03, 0.02, 0.18), P["navy"], 0)
    box((3.16, 3.94, 2.6), (0.13, 0.02, 0.03), P["navy"], 0)
    # desk at the back
    dx, dy = 0.9, 2.6
    box((dx, dy, 0.76), (2.2, 0.95, 0.07), P["wood"], 0.02)
    for sxx in (-1, 1):
        box((dx + sxx * 1.0, dy, 0.38), (0.08, 0.85, 0.76), P["navy"], 0.01)
    box((dx, dy + 0.4, 0.55), (1.9, 0.04, 0.4), P["navy"], 0.005)
    # laptop, mug, papers, desk lamp
    box((dx - 0.2, dy - 0.05, 0.81), (0.5, 0.34, 0.02), P["steel"], 0.005)
    box((dx - 0.2, dy + 0.12, 0.98), (0.5, 0.02, 0.32), P["steel"], 0.005,
        rot=(-0.25, 0, 0))
    box((dx - 0.2, dy + 0.105, 0.98), (0.44, 0.01, 0.26), P["teal_light"], 0,
        emit=P["teal_light"], strength=1.5, rot=(-0.25, 0, 0))
    cyl((dx + 0.45, dy - 0.15, 0.85), 0.05, 0.12, P["coral"])
    box((dx + 0.7, dy + 0.05, 0.81), (0.32, 0.42, 0.03), P["white"], 0.003, rot=(0, 0, 0.2))
    cyl((dx - 0.85, dy + 0.1, 0.81), 0.1, 0.03, P["navy"])
    cyl((dx - 0.85, dy + 0.1, 1.05), 0.015, 0.48, P["navy"])
    cyl((dx - 0.78, dy + 0.1, 1.3), 0.12, 0.16, P["gold"], r2=0.05, rot=(0, 0.6, 0),
        emit=P["gold_light"], strength=0.6)
    # office chair behind desk
    cyl((dx, dy + 0.85, 0.5), 0.26, 0.1, P["navy"])
    box((dx, dy + 1.12, 0.95), (0.5, 0.08, 0.7), P["navy"], 0.05)
    cyl((dx, dy + 0.85, 0.25), 0.03, 0.45, P["steel"])
    # plants
    plant(4.6, 3.4, 1.3)
    plant(-4.7, 3.3, 1.0, pot=P["teal"])
    # water cooler on right
    box((4.9, 1.5, 0.55), (0.4, 0.4, 1.1), P["white"], 0.03)
    cyl((4.9, 1.5, 1.35), 0.16, 0.5, P["teal_light"], rough=0.2)
    # pendant lamps
    for lx in (-1.6, 1.6):
        cyl((lx, 1.4, 3.6), 0.008, 0.9, P["navy"])
        cyl((lx, 1.4, 3.05), 0.32, 0.3, P["gold"], r2=0.08)
        cyl((lx, 1.4, 2.92), 0.26, 0.02, P["gold_light"], emit=P["gold_light"], strength=6)
        light_point((lx, 1.4, 2.8), 120, P["gold_light"], 0.25)
    # rug in the acting area
    cyl((0, 0.6, 0.012), 2.1, 0.012, P["coral_dark"], verts=64)
    cyl((0, 0.6, 0.02), 1.9, 0.01, P["coral"], verts=64)
    # foreground (in front of the characters)
    plant(-2.7, -2.6, 1.6, layer="FG", pot=P["navy"])
    box((2.9, -2.6, 0.38), (1.4, 0.8, 0.06), P["wood"], 0.02, layer="FG")
    for sxx in (-0.6, 0.6):
        box((2.9 + sxx, -2.6, 0.18), (0.06, 0.7, 0.36), P["navy"], 0.01, layer="FG")
    cyl((2.6, -2.6, 0.45), 0.05, 0.08, P["teal"], layer="FG")
    # lighting
    world(P["sky_warm"], P["cream"], 0.35)
    sun((math.radians(60), 0, math.radians(-105)), 3.2, P["sky_warm"], 0.06)
    light_area((-5.3, 0.4, 2.0), (0, math.radians(-90), 0), 2.4, 600, P["sky_warm"],
               size_y=4.6)
    light_area((0, -5, 3.6), (math.radians(60), 0, 0), 5, 900, "#DDE6F0")
    MARKS["left"] = (-1.0, 0.0, 0)
    MARKS["right"] = (1.0, 0.0, 0)
    MARKS["center"] = (0.0, 0.0, 0)
    return camera((0, -6.2, 1.55), (0, 2, 1.15), lens=26)


def build_garage():
    random.seed(4)
    box((0, 0.5, -0.05), (12, 11, 0.1), P["concrete"], 0)
    for i in range(-3, 4):  # floor seams
        box((i * 1.8, 0.5, 0.001), (0.03, 11, 0.004), P["concrete_dk"], 0, layer="DETAIL")
    # brick back wall
    box((0, 4.15, 2), (12, 0.2, 4), P["brick"], 0)
    rnd = random.Random(9)
    for row in range(16):
        z = 0.12 + row * 0.25
        off = 0.25 if row % 2 else 0
        for col in range(-12, 13):
            if rnd.random() < 0.35:
                shade = rnd.choice([P["coral_dark"], "#B8695A", "#94503F"])
                box((col * 0.5 + off, 4.03, z), (0.46, 0.04, 0.2), shade, 0.006)
    # garage door (left of centre)
    gx = -2.4
    box((gx, 4.0, 1.25), (3.0, 0.1, 2.5), P["steel"], 0.01)
    for k in range(6):
        box((gx, 3.94, 0.2 + k * 0.42), (2.9, 0.04, 0.05), P["concrete_dk"], 0.005)
    box((gx, 3.9, 2.55), (3.2, 0.2, 0.12), P["navy"], 0.01)
    # side walls
    box((5.6, 0.5, 2), (0.2, 11, 4), P["concrete_dk"], 0)
    box((-5.6, 0.5, 2), (0.2, 11, 4), P["concrete_dk"], 0)
    box((0, 0.5, 4.05), (12, 11, 0.1), P["concrete_dk"], 0)
    # workbench
    bx, by = 1.8, 3.4
    box((bx, by, 0.9), (2.6, 0.8, 0.08), P["wood"], 0.01)
    for sxx in (-1.2, 1.2):
        for syy in (-0.33, 0.33):
            box((bx + sxx, by + syy, 0.45), (0.08, 0.08, 0.9), P["wood_dark"], 0.005)
    box((bx, by, 0.25), (2.5, 0.75, 0.04), P["wood_dark"], 0.005)
    # pegboard with tools
    box((bx, 4.02, 1.75), (2.6, 0.04, 1.2), P["sand"], 0.01)
    for k in range(6):
        c = [P["coral"], P["teal"], P["gold"], P["navy"]][k % 4]
        box((bx - 1.0 + k * 0.4, 3.98, 1.8 + (k % 2) * 0.1), (0.06, 0.03, 0.5), c, 0.01)
        box((bx - 1.0 + k * 0.4, 3.97, 2.05 + (k % 2) * 0.1), (0.18, 0.03, 0.08), P["steel"], 0.01)
    # old computer + monitor on bench
    box((bx - 0.6, by, 1.15), (0.5, 0.45, 0.4), P["cream"], 0.03)
    box((bx - 0.6, by - 0.23, 1.17), (0.38, 0.02, 0.28), P["teal_light"], 0,
        emit=P["teal_light"], strength=1.6)
    box((bx - 0.6, by - 0.25, 0.95), (0.5, 0.2, 0.03), P["cream"], 0.005)
    box((bx + 0.6, by, 1.0), (0.4, 0.3, 0.1), P["coral"], 0.01)
    cyl((bx + 0.15, by - 0.1, 1.0), 0.05, 0.12, P["gold"])
    # shelves with cardboard boxes (right)
    sx = 4.7
    for k in range(4):
        box((sx, 2.2, 0.1 + k * 0.7), (0.9, 2.4, 0.04), P["steel"], 0.005)
    for syy in (1.05, 3.35):
        box((sx, syy, 1.2), (0.9, 0.05, 2.4), P["steel"], 0.005)
    for k in range(3):
        for j in range(3):
            if rnd.random() < 0.8:
                hh = rnd.uniform(0.3, 0.5)
                box((sx, 1.5 + j * 0.7, 0.14 + k * 0.7 + hh / 2), (0.7, 0.55, hh),
                    rnd.choice([P["sand"], "#C89B6A", "#B5875A"]), 0.01)
    # whiteboard on left
    box((-4.6, 2.6, 1.6), (0.08, 1.6, 1.0), P["white"], 0.01, rot=(0, 0, 0.5))
    # hanging bulbs
    for lx in (-1.2, 1.4):
        cyl((lx, 1.2, 3.55), 0.006, 0.95, P["navy"])
        ball((lx, 1.2, 3.03), 0.07, P["gold_light"], emit=P["gold_light"], strength=12)
        light_point((lx, 1.2, 2.95), 160, "#FFD9A0", 0.08)
    # boxes and a bicycle-ish wheel in foreground
    box((-2.8, -2.3, 0.3), (0.8, 0.7, 0.6), "#C89B6A", 0.02, layer="FG")
    box((-2.7, -2.25, 0.85), (0.6, 0.5, 0.5), P["sand"], 0.02, layer="FG", rot=(0, 0, 0.2))
    cyl((2.9, -2.5, 0.3), 0.3, 0.6, P["teal"], layer="FG")  # paint bucket stack
    cyl((2.9, -2.5, 0.65), 0.31, 0.04, P["navy"], layer="FG")
    # lighting: cool daylight from door gap + warm bulbs
    world("#9DB4C8", "#5E6B78", 0.3)
    light_area((gx, 3.5, 0.2), (math.radians(-80), 0, 0), 3.0, 300, "#CFE3F5")
    light_area((0, -5, 3.4), (math.radians(60), 0, 0), 5, 700, "#E6E2DA")
    sun((math.radians(55), 0, math.radians(-120)), 1.2, "#FFE2B8")
    MARKS["left"] = (-1.0, 0.0, 0)
    MARKS["right"] = (1.0, 0.0, 0)
    MARKS["center"] = (0.0, 0.0, 0)
    return camera((0, -6.2, 1.55), (0, 2, 1.15), lens=26)


def build_street():
    random.seed(5)
    # road and sidewalk
    box((0, -2.0, -0.1), (40, 5, 0.1), "#3A3F4E", 0)
    for i in range(-10, 11):
        box((i * 2.0, -3.0, -0.045), (1.0, 0.12, 0.01), P["gold_light"], 0, layer="DETAIL")
    box((0, 3.0, -0.0), (40, 5, 0.12), P["concrete"], 0.01)
    box((0, 0.5, 0.0), (40, 0.25, 0.14), P["concrete_dk"], 0.01)  # kerb
    for i in range(-20, 21):
        box((i * 1.2, 3.0, 0.062), (0.03, 5, 0.004), P["concrete_dk"], 0, layer="DETAIL")
    # building facades
    rnd = random.Random(11)
    x = -14
    cols = [P["brick"], P["sand"], P["teal_dark"], P["plum"], "#C98E5E", P["coral_dark"]]
    while x < 14:
        w = rnd.uniform(2.4, 4.2)
        h = rnd.uniform(5, 11)
        c = rnd.choice(cols)
        box((x + w / 2, 6.0, h / 2), (w - 0.05, 1.5, h), c, 0.02)
        box((x + w / 2, 5.2, h + 0.1), (w, 0.2, 0.2), P["navy"], 0.01)
        nx = max(2, int(w / 0.9))
        for fl in range(1, int(h / 1.3)):
            for k in range(nx):
                lit = rnd.random() < 0.55
                wxp = x + (k + 0.5) * w / nx
                box((wxp, 5.24, 1.0 + fl * 1.25), (0.5, 0.04, 0.75),
                    P["gold_light"] if lit else P["sky_night"], 0.005,
                    emit=P["gold_light"] if lit else None, strength=2.5 if lit else 0)
        # shop front at street level
        box((x + w / 2, 5.22, 1.1), (w * 0.8, 0.05, 1.6), P["gold_light"], 0.005,
            emit=P["gold_light"], strength=1.2)
        aw = rnd.choice([P["teal"], P["coral"], P["navy"]])
        box((x + w / 2, 4.8, 2.1), (w * 0.85, 0.9, 0.08), aw, 0.02, rot=(0.35, 0, 0))
        x += w
    # street lamps and trees on sidewalk
    for lx in (-5.5, 0.0, 5.5):
        cyl((lx + 2.75, 1.0, 1.7), 0.05, 3.4, P["navy"])
        ball((lx + 2.75, 1.0, 3.45), 0.18, P["gold_light"], emit=P["gold_light"], strength=10)
        light_point((lx + 2.75, 1.0, 3.3), 250, "#FFD49A", 0.2)
    for tx in (-5.0, 4.5):
        cyl((tx, 2.2, 1.0), 0.09, 2.0, P["wood_dark"])
        for k in range(6):
            ball((tx + rnd.uniform(-0.5, 0.5), 2.2 + rnd.uniform(-0.4, 0.4),
                  2.3 + rnd.uniform(0, 0.8)), rnd.uniform(0.45, 0.65),
                 P["leaf"] if k % 2 else P["leaf_dark"])
    # bench
    box((-2.6, 3.6, 0.45), (1.6, 0.45, 0.06), P["wood"], 0.01)
    box((-2.6, 3.82, 0.75), (1.6, 0.06, 0.4), P["wood"], 0.01)
    for sxx in (-0.7, 0.7):
        box((-2.6 + sxx, 3.6, 0.22), (0.06, 0.4, 0.44), P["navy"], 0.005)
    # foreground: post box and a hydrant
    box((-3.1, -1.6, 0.6), (0.6, 0.5, 1.2), P["coral"], 0.05, layer="FG")
    box((-3.1, -1.6, 1.25), (0.65, 0.55, 0.1), P["navy"], 0.02, layer="FG")
    cyl((3.0, -1.6, 0.35), 0.14, 0.7, P["gold"], layer="FG")
    ball((3.0, -1.6, 0.72), 0.14, P["gold"], layer="FG")
    # dusk sky + lights
    world(P["sky_dusk"], P["sky_warm"], 0.9)
    sun((math.radians(78), 0, math.radians(-70)), 0.9, "#FF9F6A")
    light_area((0, -5, 3.6), (math.radians(60), 0, 0), 6, 900, "#C9C2E0")
    MARKS["left"] = (-1.0, 1.5, 0.06)
    MARKS["right"] = (1.0, 1.5, 0.06)
    MARKS["center"] = (0.0, 1.5, 0.06)
    return camera((0, -5.0, 1.55), (0, 3, 1.4), lens=26)


BUILDERS = {"office": build_office, "garage": build_garage, "street": build_street}


# ---------------------------------------------------------------- render
def setup_render(w, h, samples):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = samples
    s.cycles.use_adaptive_sampling = True
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 4
    s.render.resolution_x = w
    s.render.resolution_y = h
    s.render.resolution_percentage = 100
    s.view_settings.view_transform = "AgX" if "AgX" in [
        i.identifier for i in s.view_settings.bl_rna.properties["view_transform"].enum_items
    ] else "Filmic"
    s.view_settings.look = "None"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    # Freestyle cartoon outlines that match the characters' outline colour
    s.render.use_freestyle = True
    s.render.line_thickness_mode = "ABSOLUTE"
    s.render.line_thickness = max(1.0, 2.2 * w / 2560)
    vl = s.view_layers[0]
    vl.use_freestyle = True
    fs = vl.freestyle_settings
    ls = fs.linesets[0] if len(fs.linesets) else fs.linesets.new("lines")
    if ls.linestyle is None:
        ls.linestyle = bpy.data.linestyles.new("cartoon")
    ls.select_by_visibility = True
    ls.select_by_collection = True
    ls.collection_negation = "INCLUSIVE"
    ls.select_crease = True
    ls.select_silhouette = True
    ls.select_border = True
    ls.linestyle.color = hex_to_linear(P["navy"])
    ls.linestyle.alpha = 0.85
    vl.freestyle_settings.crease_angle = math.radians(120)


def set_layer_visibility(show_layer):
    """Show one layer to the camera; keep the other for light and shadow only."""
    for name in ("BG", "FG", "DETAIL"):
        for o in bpy.data.collections[name].objects:
            o.visible_camera = (name == show_layer) or (name == "DETAIL" and show_layer == "BG")


def render_env(env, out_dir, w, h, samples):
    reset()
    cam = BUILDERS[env]()
    setup_render(w, h, samples)
    s = bpy.context.scene
    times = {}
    for layer in ("BG", "FG"):
        set_layer_visibility(layer)
        s.render.film_transparent = (layer == "FG")
        # outlines only for the objects of this layer (never for floor details)
        fs = s.view_layers[0].freestyle_settings
        fs.linesets[0].collection = bpy.data.collections[layer]
        s.render.filepath = os.path.join(out_dir, f"{env}_{layer.lower()}.png")
        t = time.time()
        bpy.ops.render.render(write_still=True)
        times[layer] = round(time.time() - t, 1)
    # character marks in plate pixels
    marks = {}
    for name, p in MARKS.items():
        foot = world_to_camera_view(s, cam, Vector(p))
        head = world_to_camera_view(s, cam, Vector((p[0], p[1], p[2] + 1.7)))
        marks[name] = {
            "x": foot.x * w, "y": (1 - foot.y) * h,
            "px_per_1_7m": (head.y - foot.y) * h,
        }
    info = {"env": env, "width": w, "height": h, "samples": samples,
            "render_seconds": times, "marks": marks}
    with open(os.path.join(out_dir, f"{env}_marks.json"), "w") as f:
        json.dump(info, f, indent=2)
    print(f"[env] {env} rendered: {times}")
    return info


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("env")
    ap.add_argument("out_dir")
    ap.add_argument("--w", type=int, default=2560)
    ap.add_argument("--h", type=int, default=1440)
    ap.add_argument("--samples", type=int, default=48)
    a = ap.parse_args(argv)
    os.makedirs(a.out_dir, exist_ok=True)
    envs = list(BUILDERS) if a.env == "all" else [a.env]
    for e in envs:
        render_env(e, a.out_dir, a.w, a.h, a.samples)


if __name__ == "__main__":
    main()
