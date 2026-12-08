"""Style test: anime-style rainy lantern street, built in Blender from code.

python anime_street.py <out_png> [--w 1280 --h 720 --samples 96]
Renders one 3D plate; motion (rain, glow, drifting lights, camera push) is
added afterwards by anime_post.py.
"""
import argparse
import math
import os
import random
import sys

import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "stage0"))
import env_build as E  # noqa: E402

rnd = random.Random(21)


def wet_ground():
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 20, 0))
    o = bpy.context.active_object
    o.scale = (7, 60, 1)
    m = bpy.data.materials.new("wet")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.02, 0.022, 0.03, 1)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.6
    noise.inputs["Detail"].default_value = 6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.45
    ramp.color_ramp.elements[0].color = (0.02, 0.02, 0.02, 1)   # puddles: mirror-like
    ramp.color_ramp.elements[1].position = 0.62
    ramp.color_ramp.elements[1].color = (0.35, 0.35, 0.35, 1)   # damp asphalt
    nt.links.new(noise.outputs["Fac"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], b.inputs["Roughness"])
    o.data.materials.append(m)


def lantern(x, y, z, r=0.2, h=0.42, strength=9.0):
    E.cyl((x, y, z + h / 2 + 0.25), 0.006, 0.5, "#111111")
    E.cyl((x, y, z), r, h, "#FF8A2A", emit="#FF6A12", strength=strength, verts=24)
    E.cyl((x, y, z + h / 2 + 0.02), r * 0.7, 0.05, "#1A1110")
    E.cyl((x, y, z - h / 2 - 0.02), r * 0.7, 0.05, "#1A1110")
    E.light_point((x, y, z), 55, "#FF8A35", r)


def building(side, y0, depth):
    """A narrow old wooden house on one side of the alley (side -1 left, +1 right)."""
    x = side * 3.2
    h = rnd.uniform(4.5, 8.5)
    wood = rnd.choice(["#2A1D18", "#33231B", "#24191A", "#3A2A20"])
    E.box((x + side * 1.5, y0 + depth / 2, h / 2), (3, depth - 0.1, h), wood, 0.01)
    # roof overhang
    E.box((x - side * 0.25, y0 + depth / 2, h + 0.1), (1.2, depth + 0.3, 0.12), "#141418", 0.02,
          rot=(0, side * 0.35, 0))
    # vertical slats on the street-facing wall
    for k in range(int(depth / 0.18)):
        E.box((x + side * 0.0, y0 + 0.1 + k * 0.18, 1.3), (0.04, 0.04, 2.4), "#1A1210", 0)
    # lit windows / shop fronts
    for fl in range(1, int(h / 2.2) + 1):
        if rnd.random() < 0.75:
            wy = y0 + rnd.uniform(0.4, depth - 1.2)
            ww = rnd.uniform(0.6, 1.1)
            E.box((x - side * 0.02, wy + ww / 2, fl * 2.2 + 0.2), (0.05, ww * 0.7, 0.6), "#FF9A50", 0,
                  emit="#FF7A30", strength=rnd.uniform(0.4, 1.0))
    if rnd.random() < 0.6:  # glowing shop sign
        E.box((x - side * 0.3, y0 + depth * 0.3, 2.6), (0.08, 0.3, 0.9), "#FFD9A0", 0.01,
              emit="#FFA860", strength=1.1)
    # balcony rail
    if h > 6 and rnd.random() < 0.6:
        E.box((x - side * 0.35, y0 + depth / 2, 4.4), (0.06, depth * 0.8, 0.05), "#101012", 0)
        for k in range(int(depth * 0.8 / 0.25)):
            E.box((x - side * 0.35, y0 + depth * 0.1 + k * 0.25, 4.15), (0.03, 0.03, 0.5), "#101012", 0)
    # plants at the door
    if rnd.random() < 0.5:
        for k in range(4):
            E.ball((x - side * 0.4, y0 + 0.5 + k * 0.25, 0.3 + rnd.uniform(0, 0.4)),
                   rnd.uniform(0.18, 0.28), "#1E3A22")
    return h


def girl_with_umbrella(x, y):
    # seen from behind; umbrella catches the lantern light
    E.cyl((x - 0.07, y, 0.4), 0.05, 0.8, "#E9D7C7")          # legs
    E.cyl((x + 0.07, y, 0.4), 0.05, 0.8, "#E9D7C7")
    E.ball((x - 0.07, y + 0.02, 0.03), 0.06, "#2A1A16", scale=(1, 1.6, 0.6))
    E.ball((x + 0.07, y + 0.02, 0.03), 0.06, "#2A1A16", scale=(1, 1.6, 0.6))
    E.cyl((x, y, 0.95), 0.25, 0.35, "#23252E", r2=0.16)       # skirt
    E.cyl((x, y, 1.3), 0.17, 0.5, "#5A3A2C", r2=0.15)         # coat
    E.ball((x, y, 1.66), 0.13, "#141010", scale=(1, 1, 1.1))  # hair (back of head)
    E.cyl((x + 0.12, y, 1.55), 0.025, 0.12, "#5A3A2C", rot=(0, 0.6, 0))  # arm up
    E.cyl((x + 0.05, y, 1.9), 0.008, 0.9, "#1A1A1A")          # umbrella stick
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.95, radius2=0.03, depth=0.38,
                                    location=(x + 0.05, y, 2.25))
    u = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    u.data.materials.append(E.mat("#E2321E", 0.45, emit="#FF3A1A", strength=0.35))
    E._link(u, "BG")


def boy(x, y):
    E.cyl((x - 0.06, y, 0.3), 0.045, 0.6, "#1A1A22")
    E.cyl((x + 0.06, y, 0.3), 0.045, 0.6, "#1A1A22")
    E.cyl((x, y, 0.62), 0.17, 0.22, "#15151C")                # shorts
    E.cyl((x, y, 0.95), 0.15, 0.48, "#1B1D26", r2=0.14)       # jacket
    E.ball((x, y, 1.3), 0.12, "#0F0E10", scale=(1, 1, 1.05))  # head/hair


def wires():
    for k in range(5):
        y = 6 + k * 7
        for side in (-1, 1):
            E.cyl((side * 2.7, y, 4.5), 0.07, 9, "#141416")       # pole
        for j in range(3):
            bpy.ops.curve.primitive_bezier_curve_add(location=(0, 0, 0))
            c = bpy.context.active_object
            sp = c.data.splines[0]
            sp.bezier_points[0].co = (-2.7, y, 8.2 - j * 0.3)
            sp.bezier_points[1].co = (2.7, y + rnd.uniform(-4, 4), 8.0 - j * 0.35)
            for p in sp.bezier_points:
                p.handle_left_type = p.handle_right_type = "AUTO"
            c.data.bevel_depth = 0.012
            c.data.materials.append(E.mat("#0D0D10"))
            E._link(c, "BG")


def build():
    E.reset()
    wet_ground()
    for side in (-1, 1):
        y = -2
        while y < 48:
            d = rnd.uniform(3.0, 5.5)
            building(side, y, d)
            y += d
    # lanterns along both sides, receding into the distance
    for side in (-1, 1):
        y = 1.0 + (0.6 if side > 0 else 0)
        while y < 46:
            lantern(side * rnd.uniform(2.3, 2.6), y, rnd.uniform(2.6, 3.4),
                    strength=rnd.uniform(2.6, 4.0))
            y += rnd.uniform(1.4, 2.4)
    wires()
    girl_with_umbrella(0.6, 3.4)
    boy(-0.95, 4.0)
    # far end glow
    E.box((0, 52, 4), (8, 0.2, 8), "#FFB466", 0, emit="#FF8A30", strength=0.9)
    E.world("#1C2A4A", "#3A3550", 0.6)
    E.light_area((0, 10, 14), (0, 0, 0), 20, 1500, "#6F86C8", size_y=40)  # cool sky fill
    cam = E.camera((0.1, -1.6, 1.25), (0.0, 30, 2.6), lens=24)
    return cam


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--w", type=int, default=1280)
    ap.add_argument("--h", type=int, default=720)
    ap.add_argument("--samples", type=int, default=96)
    a = ap.parse_args(argv)
    build()
    s = bpy.context.scene
    E.setup_render(a.w, a.h, a.samples)
    s.render.use_freestyle = False
    s.cycles.max_bounces = 6
    looks = [i.identifier for i in s.view_settings.bl_rna.properties["look"].enum_items]
    s.view_settings.look = next((l for l in looks if "Punchy" in l), "None")
    s.render.film_transparent = False
    s.render.filepath = a.out
    bpy.ops.render.render(write_still=True)
    print("[anime] rendered", a.out)


if __name__ == "__main__":
    main()
