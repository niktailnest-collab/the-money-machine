"""Original 2D character rig, drawn entirely in code as SVG.

A character = a Look (what they wear / how they look, fixed for the whole video)
plus a Pose (what they do in this frame: body, arms, head, face, mouth).

Local drawing space: 600 x 1000 units, feet on the ground line at y = 1000,
character centred on x = 300. Light comes from the LEFT (matches the sets),
so cel shadows sit on the right side of each shape.
"""
import io
import math
from dataclasses import dataclass, field, replace

import cairosvg
from PIL import Image

from palette import PALETTE as P, OUTLINE

OL = 7  # outline width in local units


# ------------------------------------------------------------------ data
@dataclass
class Look:
    name: str = "char"
    skin: str = "#E0AC84"
    hair: str = "#2B1E1A"
    hair_style: str = "short"        # short | bob | bun | curly | side_part | bald
    shirt: str = P["teal"]
    jacket: str = None               # None or colour
    tie: str = None
    pants: str = P["navy"]
    shoes: str = "#2A2A35"
    glasses: bool = False
    beard: bool = False
    build: float = 1.0               # body width factor
    height: float = 1.0              # overall height factor
    eye_colour: str = P["navy"]
    lips: str = "#B85A55"


@dataclass
class Pose:
    lean: float = 0.0          # degrees, whole body around the feet
    breath: float = 0.0        # 0..1
    head_tilt: float = 0.0     # degrees
    head_turn: float = 0.0     # -1 (looks left) .. 1 (looks right)
    head_nod: float = 0.0      # pixels down
    # arms: shoulder angle (0 = straight down, + = forward/out), elbow bend
    l_sh: float = 8.0
    l_el: float = 10.0
    r_sh: float = 8.0
    r_el: float = 10.0
    l_hand: str = "open"       # open | fist | point | hold
    r_hand: str = "open"
    # face
    eye_open: float = 1.0      # 0 closed .. 1 open (blinks)
    eye_wide: float = 0.0      # 0 .. 1 (surprise)
    look_x: float = 0.0        # -1 .. 1
    look_y: float = 0.0        # -1 .. 1
    brow_up: float = 0.0       # -1 .. 1 (both)
    brow_in: float = 0.0       # -1 (worried: inner up) .. 1 (angry: inner down)
    brow_asym: float = 0.0     # one brow raised (thinking)
    smile: float = 0.2         # -1 .. 1
    mouth: str = "X"           # Rhubarb shapes A..H, X
    mouth_open_extra: float = 0.0
    blush: float = 0.0
    eyes_happy: float = 0.0    # 0..1 closed upward-curved eyes (laughing)
    prop: str = None           # "folder" held in the r_ (screen-right) hand
    l_prop: str = None         # "folder" held in the l_ (screen-left) hand
    walk: float = 0.0          # -1..1 leg swing


EXPRESSIONS = {
    "neutral":   dict(brow_up=0.0, brow_in=0.0, smile=0.15, eye_wide=0.0, blush=0.0, eyes_happy=0.0, brow_asym=0.0),
    "happy":     dict(brow_up=0.35, brow_in=-0.1, smile=0.85, eye_wide=0.0, blush=0.3, eyes_happy=0.0, brow_asym=0.0),
    "surprised": dict(brow_up=1.0, brow_in=-0.2, smile=0.0, eye_wide=1.0, blush=0.0, eyes_happy=0.0, brow_asym=0.0, mouth_open_extra=0.6),
    "worried":   dict(brow_up=0.4, brow_in=-1.0, smile=-0.55, eye_wide=0.2, blush=0.0, eyes_happy=0.0, brow_asym=0.0),
    "angry":     dict(brow_up=-0.5, brow_in=1.0, smile=-0.6, eye_wide=0.0, blush=0.2, eyes_happy=0.0, brow_asym=0.0),
    "proud":     dict(brow_up=0.15, brow_in=0.25, smile=0.7, eye_wide=0.0, blush=0.15, eyes_happy=0.35, brow_asym=0.0),
    "thinking":  dict(brow_up=0.2, brow_in=0.3, smile=-0.1, eye_wide=0.0, blush=0.0, eyes_happy=0.0, brow_asym=0.8),
    "laughing":  dict(brow_up=0.55, brow_in=-0.25, smile=1.0, eye_wide=0.0, blush=0.5, eyes_happy=1.0, brow_asym=0.0, mouth_open_extra=0.5),
}


def expression(name):
    base = dict(mouth_open_extra=0.0)
    base.update(EXPRESSIONS[name])
    return base


# ------------------------------------------------------------------ helpers
def darker(hexc, f=0.78):
    h = hexc.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    # shift shadows slightly toward navy for a unified look
    nr, ng, nb = 0x1E, 0x24, 0x38
    k = 1 - f
    r = int(r * f + nr * k * 0.9)
    g = int(g * f + ng * k * 0.9)
    b = int(b * f + nb * k * 1.4)
    return "#%02x%02x%02x" % (min(r, 255), min(g, 255), min(b, 255))


def pt(x, y):
    return f"{x:.1f},{y:.1f}"


def rot(px, py, cx, cy, deg):
    a = math.radians(deg)
    dx, dy = px - cx, py - cy
    return cx + dx * math.cos(a) - dy * math.sin(a), cy + dx * math.sin(a) + dy * math.cos(a)


# ------------------------------------------------------------------ parts
def legs_svg(L, hip_y, ground, walk=0.0):
    w = 64 * L.build
    out = []
    for side in (-1, 1):
        x = 300 + side * 40 * L.build
        ang = walk * 14 * side
        out.append(f'<g transform="rotate({ang:.2f} {x:.1f} {hip_y})">')
        out.append(f'<path d="M{pt(x - w / 2, hip_y)} L{pt(x - w / 2 + 2, ground - 40)} '
                   f'L{pt(x + w / 2 - 2, ground - 40)} L{pt(x + w / 2, hip_y)} Z" '
                   f'fill="{L.pants}" stroke="{OUTLINE}" stroke-width="{OL}" stroke-linejoin="round"/>')
        if side == 1:  # cel shadow on right leg
            out.append(f'<path d="M{pt(x, hip_y + 4)} L{pt(x + 2, ground - 44)} L{pt(x + w / 2 - 6, ground - 44)} '
                       f'L{pt(x + w / 2 - 4, hip_y + 4)} Z" fill="{darker(L.pants)}" opacity="0.8"/>')
        sx = x + side * 10
        out.append(f'<path d="M{pt(sx - 40, ground)} Q{pt(sx - 42, ground - 46)} {pt(sx, ground - 46)} '
                   f'Q{pt(sx + 46, ground - 44)} {pt(sx + 46, ground)} Z" fill="{L.shoes}" '
                   f'stroke="{OUTLINE}" stroke-width="{OL}" stroke-linejoin="round"/>')
        out.append('</g>')
    return "".join(out)


def torso_path(L, sh_y, hip_y, breath):
    sw = 98 * L.build + breath * 3
    hw = 84 * L.build
    return (f"M{pt(300 - sw, sh_y + 30)} Q{pt(300 - sw, sh_y)} {pt(300 - sw + 40, sh_y - 4)} "
            f"L{pt(300 + sw - 40, sh_y - 4)} Q{pt(300 + sw, sh_y)} {pt(300 + sw, sh_y + 30)} "
            f"L{pt(300 + hw, hip_y)} Q{pt(300, hip_y + 18)} {pt(300 - hw, hip_y)} Z")


def torso_svg(L, sh_y, hip_y, breath, uid):
    path = torso_path(L, sh_y, hip_y, breath)
    out = [f'<defs><clipPath id="tc{uid}"><path d="{path}"/></clipPath></defs>',
           f'<path d="{path}" fill="{L.shirt}"/>']
    g = [f'<g clip-path="url(#tc{uid})">']
    if L.jacket:
        # open jacket: two side panels over the shirt
        g.append(f'<path d="M{pt(180, sh_y - 10)} L{pt(285, sh_y - 10)} L{pt(268, hip_y + 20)} '
                 f'L{pt(180, hip_y + 20)} Z" fill="{L.jacket}"/>')
        g.append(f'<path d="M{pt(420, sh_y - 10)} L{pt(315, sh_y - 10)} L{pt(332, hip_y + 20)} '
                 f'L{pt(420, hip_y + 20)} Z" fill="{L.jacket}"/>')
        g.append(f'<path d="M{pt(285, sh_y - 10)} L{pt(268, hip_y + 20)}" stroke="{OUTLINE}" stroke-width="5"/>')
        g.append(f'<path d="M{pt(315, sh_y - 10)} L{pt(332, hip_y + 20)}" stroke="{OUTLINE}" stroke-width="5"/>')
        # lapels
        g.append(f'<path d="M{pt(270, sh_y - 6)} L{pt(250, sh_y + 70)} L{pt(285, sh_y + 110)} Z" '
                 f'fill="{darker(L.jacket, 0.85)}" stroke="{OUTLINE}" stroke-width="4" stroke-linejoin="round"/>')
        g.append(f'<path d="M{pt(330, sh_y - 6)} L{pt(350, sh_y + 70)} L{pt(315, sh_y + 110)} Z" '
                 f'fill="{darker(L.jacket, 0.85)}" stroke="{OUTLINE}" stroke-width="4" stroke-linejoin="round"/>')
    if L.tie:
        g.append(f'<path d="M{pt(290, sh_y + 4)} L{pt(310, sh_y + 4)} L{pt(306, sh_y + 20)} '
                 f'L{pt(316, sh_y + 120)} L{pt(300, sh_y + 138)} L{pt(284, sh_y + 120)} L{pt(294, sh_y + 20)} Z" '
                 f'fill="{L.tie}" stroke="{OUTLINE}" stroke-width="4" stroke-linejoin="round"/>')
    # collar
    g.append(f'<path d="M{pt(268, sh_y - 6)} L{pt(300, sh_y + 30)} L{pt(332, sh_y - 6)}" fill="none" '
             f'stroke="{OUTLINE}" stroke-width="5" stroke-linejoin="round"/>')
    # cel shadow (right side) + soft top light (left)
    g.append(f'<path d="M{pt(352, sh_y - 20)} Q{pt(330, (sh_y + hip_y) / 2)} {pt(360, hip_y + 30)} '
             f'L{pt(420, hip_y + 30)} L{pt(420, sh_y - 20)} Z" fill="{P["navy"]}" opacity="0.2"/>')
    g.append(f'<ellipse cx="240" cy="{sh_y + 30}" rx="40" ry="22" fill="#FFFFFF" opacity="0.12"/>')
    g.append("</g>")
    out.extend(g)
    out.append(f'<path d="{path}" fill="none" stroke="{OUTLINE}" stroke-width="{OL}" stroke-linejoin="round"/>')
    return "".join(out)


def hand_svg(x, y, ang, kind, skin):
    out = []
    r = 23
    if kind == "point":
        tx, ty = x + math.sin(math.radians(ang)) * -0 + math.cos(math.radians(ang - 90)) * 0, y
        fx, fy = rot(x, y + 40, x, y, ang)
        out.append(f'<path d="M{pt(x, y)} L{pt(fx, fy)}" stroke="{OUTLINE}" stroke-width="22" stroke-linecap="round"/>')
        out.append(f'<path d="M{pt(x, y)} L{pt(fx, fy)}" stroke="{skin}" stroke-width="10" stroke-linecap="round"/>')
    out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{skin}" stroke="{OUTLINE}" stroke-width="{OL}"/>')
    if kind == "open":
        tx, ty = rot(x - 22, y - 8, x, y, ang)
        out.append(f'<ellipse cx="{tx:.1f}" cy="{ty:.1f}" rx="9" ry="14" fill="{skin}" stroke="{OUTLINE}" '
                   f'stroke-width="5" transform="rotate({ang - 30:.1f} {tx:.1f} {ty:.1f})"/>')
    return "".join(out)


def arm_svg(L, side, sx, sy, sh, el, hand, prop=None):
    """side -1 = character's right (screen left), 1 = screen right."""
    up, lo = 112, 104
    # angle measured from straight down, positive swings outward from body
    a1 = math.radians(sh) * side
    ex = sx + math.sin(a1) * up
    ey = sy + math.cos(a1) * up
    a2 = a1 + math.radians(el) * side * -1 + math.radians(el) * 0
    # elbow bends the forearm forward/up (toward centre for gestures)
    a2 = a1 - side * math.radians(el)
    hx = ex + math.sin(a2) * lo
    hy = ey + math.cos(a2) * lo
    sleeve = L.jacket or L.shirt
    d = f"M{pt(sx, sy)} L{pt(ex, ey)} L{pt(hx, hy)}"
    out = [f'<path d="{d}" fill="none" stroke="{OUTLINE}" stroke-width="{42 * L.build + 2 * OL:.1f}" '
           f'stroke-linecap="round" stroke-linejoin="round"/>',
           f'<path d="{d}" fill="none" stroke="{sleeve}" stroke-width="{42 * L.build:.1f}" '
           f'stroke-linecap="round" stroke-linejoin="round"/>']
    if side == 1:
        out.append(f'<path d="{d}" fill="none" stroke="{P["navy"]}" stroke-opacity="0.18" '
                   f'stroke-width="{18 * L.build:.1f}" stroke-linecap="round" stroke-linejoin="round" '
                   f'transform="translate(9,0)"/>')
    # cuff
    cx, cy = ex + math.sin(a2) * (lo - 14), ey + math.cos(a2) * (lo - 14)
    out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{21 * L.build:.1f}" fill="{L.shirt}" '
               f'stroke="{OUTLINE}" stroke-width="5"/>')
    hand_ang = -math.degrees(a2)
    if prop == "folder":
        fx0 = hx - 20 if side == 1 else hx - 100
        out.append(f'<g transform="rotate({hand_ang + 90 * side:.1f} {hx:.1f} {hy:.1f})">'
                   f'<rect x="{fx0:.1f}" y="{hy - 85:.1f}" width="120" height="150" rx="6" '
                   f'fill="{P["gold"]}" stroke="{OUTLINE}" stroke-width="{OL}"/>'
                   f'<rect x="{fx0 + 14:.1f}" y="{hy - 70:.1f}" width="92" height="12" rx="4" fill="{P["cream"]}"/>'
                   f'</g>')
    out.append(hand_svg(hx, hy, hand_ang, hand, L.skin))
    return "".join(out)


def mouth_svg(Po, cx, cy, lips):
    """Rhubarb mouth shapes, bent by the smile value."""
    s = Po.smile
    shape = Po.mouth
    extra = Po.mouth_open_extra
    inside, tongue, teeth = "#5B2633", P["coral"], P["white"]
    # (width, open height, roundness)
    table = {
        "X": (46, 0, 0), "A": (50, 0, 0), "B": (52, 12, 0), "C": (58, 24, 0),
        "D": (62, 40, 0), "E": (44, 30, 1), "F": (28, 20, 1), "G": (52, 14, 0),
        "H": (54, 28, 0),
    }
    w, h, rnd = table.get(shape, table["X"])
    if shape in ("X", "A") and extra > 0:
        w, h = 46, 26 * extra
    elif extra > 0 and h > 0:
        h = h + 10 * extra
    corner = -s * 14  # negative y = corners up
    if h <= 1:
        # closed mouth: a curved line
        lw = 6 if shape == "X" else 7
        return (f'<path d="M{pt(cx - w / 2, cy + corner)} Q{pt(cx, cy - corner * 0.9 + 4)} '
                f'{pt(cx + w / 2, cy + corner)}" fill="none" stroke="{OUTLINE}" stroke-width="{lw}" '
                f'stroke-linecap="round"/>')
    if rnd:
        return (f'<ellipse cx="{cx:.1f}" cy="{cy + 4:.1f}" rx="{w / 2:.1f}" ry="{h / 2 + 2:.1f}" fill="{inside}" '
                f'stroke="{OUTLINE}" stroke-width="6"/>'
                f'<ellipse cx="{cx:.1f}" cy="{cy + h / 2 - 2:.1f}" rx="{w / 4:.1f}" ry="{h / 6:.1f}" fill="{tongue}"/>')
    top = cy - 2 + corner * 0.2
    path = (f"M{pt(cx - w / 2, cy + corner)} Q{pt(cx, top - 4 - abs(s) * 2)} {pt(cx + w / 2, cy + corner)} "
            f"Q{pt(cx + w / 2 - 4, cy + h)} {pt(cx, cy + h + 6 + max(s, 0) * 8)} "
            f"Q{pt(cx - w / 2 + 4, cy + h)} {pt(cx - w / 2, cy + corner)} Z")
    out = [f'<defs><clipPath id="m{id(Po)}{int(cx)}"><path d="{path}"/></clipPath></defs>',
           f'<path d="{path}" fill="{inside}"/>',
           f'<g clip-path="url(#m{id(Po)}{int(cx)})">']
    if shape in ("B", "C", "D", "G", "H") or extra > 0:
        out.append(f'<rect x="{cx - w / 2:.1f}" y="{top - 10:.1f}" width="{w:.1f}" height="{12 if shape != "G" else 16}" fill="{teeth}"/>')
    if shape in ("D", "H", "C") or extra > 0.3:
        ty = cy + h + 2 - (8 if shape == "H" else 0)
        out.append(f'<ellipse cx="{cx:.1f}" cy="{ty:.1f}" rx="{w / 3:.1f}" ry="{max(h / 3, 6):.1f}" fill="{tongue}"/>')
    out.append("</g>")
    out.append(f'<path d="{path}" fill="none" stroke="{OUTLINE}" stroke-width="6" stroke-linejoin="round"/>')
    return "".join(out)


def eye_svg(Po, cx, cy, side, skin, eye_colour, uid):
    rx, ry = 22, 27 + Po.eye_wide * 4
    if Po.eyes_happy > 0.5:
        # closed happy eyes ^ ^
        return (f'<path d="M{pt(cx - 18, cy + 6)} Q{pt(cx, cy - 18)} {pt(cx + 18, cy + 6)}" fill="none" '
                f'stroke="{OUTLINE}" stroke-width="7" stroke-linecap="round"/>')
    px = cx + Po.look_x * 7
    py = cy + Po.look_y * 6 + 2
    pr = 12 - Po.eye_wide * 2
    open_ = max(0.0, min(1.0, Po.eye_open)) * (1 - 0.35 * Po.eyes_happy)
    cid = f"e{uid}{side}"
    lid_y = cy - ry + (2 * ry) * (1 - open_)
    out = [f'<defs><clipPath id="{cid}"><ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}"/></clipPath></defs>',
           f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{P["white"]}"/>',
           f'<g clip-path="url(#{cid})">',
           f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{pr + 3:.1f}" fill="{eye_colour}"/>',
           f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{pr - 4:.1f}" fill="#0E1018"/>',
           f'<circle cx="{px - 4:.1f}" cy="{py - 5:.1f}" r="4" fill="#FFFFFF"/>']
    if open_ < 0.999:
        out.append(f'<rect x="{cx - rx - 2}" y="{cy - ry - 4}" width="{2 * rx + 4}" height="{lid_y - (cy - ry) + 4:.1f}" fill="{skin}"/>')
        out.append(f'<path d="M{pt(cx - rx, lid_y)} L{pt(cx + rx, lid_y)}" stroke="{OUTLINE}" stroke-width="6"/>')
    if Po.eyes_happy > 0:
        # lower lid pushed up by cheeks
        ly = cy + ry - 2 * ry * 0.35 * Po.eyes_happy
        out.append(f'<path d="M{pt(cx - rx - 2, cy + ry + 4)} L{pt(cx - rx - 2, ly)} Q{pt(cx, ly - 8)} '
                   f'{pt(cx + rx + 2, ly)} L{pt(cx + rx + 2, cy + ry + 4)} Z" fill="{skin}"/>')
    out.append("</g>")
    out.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="none" stroke="{OUTLINE}" stroke-width="5"/>')
    return "".join(out)


def brow_svg(Po, cx, cy, side, colour):
    up = Po.brow_up * 12 + (Po.brow_asym * 14 if side == 1 else 0)
    inner = Po.brow_in * 9  # + pushes inner end down
    ix = cx - side * 20
    ox = cx + side * 20
    iy = cy - up + inner
    oy = cy - up - inner * 0.4 - 2
    mx = cx
    my = min(iy, oy) - 6
    return (f'<path d="M{pt(ix, iy)} Q{pt(mx, my)} {pt(ox, oy)}" fill="none" stroke="{colour}" '
            f'stroke-width="11" stroke-linecap="round"/>')


def hair_back_svg(L, hx, hy):
    c = L.hair
    if L.hair_style == "bob":
        return (f'<path d="M{pt(hx - 132, hy + 10)} Q{pt(hx - 150, hy + 140)} {pt(hx - 100, hy + 150)} '
                f'L{pt(hx + 100, hy + 150)} Q{pt(hx + 150, hy + 140)} {pt(hx + 132, hy + 10)} Z" '
                f'fill="{c}" stroke="{OUTLINE}" stroke-width="{OL}" stroke-linejoin="round"/>')
    if L.hair_style == "bun":
        return (f'<circle cx="{hx + 20}" cy="{hy - 150}" r="52" fill="{c}" stroke="{OUTLINE}" stroke-width="{OL}"/>')
    if L.hair_style == "curly":
        out = []
        for i in range(11):
            a = math.pi + i / 10 * math.pi
            out.append(f'<circle cx="{hx + math.cos(a) * 118:.1f}" cy="{hy - 10 + math.sin(a) * 128:.1f}" r="40" '
                       f'fill="{c}" stroke="{OUTLINE}" stroke-width="{OL}"/>')
        return "".join(out)
    return ""


def hair_front_svg(L, hx, hy, turn):
    c = L.hair
    t = turn * 14
    st = L.hair_style
    if st == "bald":
        return (f'<path d="M{pt(hx - 118, hy + 20)} Q{pt(hx - 126, hy - 30)} {pt(hx - 104, hy - 50)}" fill="none" '
                f'stroke="{c}" stroke-width="22" stroke-linecap="round"/>'
                f'<path d="M{pt(hx + 118, hy + 20)} Q{pt(hx + 126, hy - 30)} {pt(hx + 104, hy - 50)}" fill="none" '
                f'stroke="{c}" stroke-width="22" stroke-linecap="round"/>')
    if st == "curly":
        out = []
        for i in range(7):
            x = hx - 96 + i * 32 + t
            out.append(f'<circle cx="{x:.1f}" cy="{hy - 112 + abs(i - 3) * 9:.1f}" r="30" fill="{c}" '
                       f'stroke="{OUTLINE}" stroke-width="{OL}"/>')
        return "".join(out)
    if st == "bob" or st == "bun":
        return (f'<path d="M{pt(hx - 124, hy + 10)} Q{pt(hx - 130, hy - 130)} {pt(hx + t, hy - 134)} '
                f'Q{pt(hx + 130, hy - 130)} {pt(hx + 124, hy + 10)} Q{pt(hx + 100, hy - 50)} {pt(hx + 30 + t, hy - 70)} '
                f'Q{pt(hx - 30 + t, hy - 30)} {pt(hx - 110, hy - 20)} Q{pt(hx - 118, hy - 5)} {pt(hx - 124, hy + 10)} Z" '
                f'fill="{c}" stroke="{OUTLINE}" stroke-width="{OL}" stroke-linejoin="round"/>')
    if st == "side_part":
        return (f'<path d="M{pt(hx - 122, hy + 0)} Q{pt(hx - 132, hy - 132)} {pt(hx + t, hy - 138)} '
                f'Q{pt(hx + 128, hy - 132)} {pt(hx + 122, hy - 10)} Q{pt(hx + 110, hy - 70)} {pt(hx - 40 + t, hy - 80)} '
                f'Q{pt(hx - 100, hy - 60)} {pt(hx - 122, hy + 0)} Z" '
                f'fill="{c}" stroke="{OUTLINE}" stroke-width="{OL}" stroke-linejoin="round"/>'
                f'<path d="M{pt(hx - 40 + t, hy - 132)} Q{pt(hx - 60 + t, hy - 100)} {pt(hx - 90, hy - 62)}" '
                f'fill="none" stroke="{darker(c, 0.6)}" stroke-width="5"/>')
    # short
    return (f'<path d="M{pt(hx - 120, hy - 10)} Q{pt(hx - 128, hy - 128)} {pt(hx + t, hy - 136)} '
            f'Q{pt(hx + 128, hy - 128)} {pt(hx + 120, hy - 10)} L{pt(hx + 104, hy - 60)} '
            f'Q{pt(hx + 40 + t, hy - 92)} {pt(hx - 30 + t, hy - 74)} Q{pt(hx - 90, hy - 60)} {pt(hx - 104, hy - 56)} Z" '
            f'fill="{c}" stroke="{OUTLINE}" stroke-width="{OL}" stroke-linejoin="round"/>')


def head_svg(L, Po, hx, hy, uid):
    turn = Po.head_turn
    fx = turn * 26  # facial features shift with head turn
    out = [hair_back_svg(L, hx, hy)]
    # neck
    out.append(f'<rect x="{hx - 30}" y="{hy + 90}" width="60" height="70" fill="{L.skin}" stroke="{OUTLINE}" '
               f'stroke-width="{OL}"/>')
    out.append(f'<rect x="{hx - 26}" y="{hy + 100}" width="52" height="28" fill="{P["navy"]}" opacity="0.22"/>')
    # ears (the far ear hides when turning)
    for side in (-1, 1):
        if side * turn > 0.55:
            continue
        ex = hx + side * (118 - side * turn * 14)
        out.append(f'<ellipse cx="{ex:.1f}" cy="{hy + 18}" rx="20" ry="28" fill="{L.skin}" stroke="{OUTLINE}" '
                   f'stroke-width="{OL}"/>')
    # head shape (slightly squashed on turn)
    hp = (f"M{pt(hx, hy - 128)} C{pt(hx + 80, hy - 128)} {pt(hx + 122, hy - 80)} {pt(hx + 122, hy - 6)} "
          f"C{pt(hx + 122, hy + 76)} {pt(hx + 74, hy + 124)} {pt(hx, hy + 126)} "
          f"C{pt(hx - 74, hy + 124)} {pt(hx - 122, hy + 76)} {pt(hx - 122, hy - 6)} "
          f"C{pt(hx - 122, hy - 80)} {pt(hx - 80, hy - 128)} {pt(hx, hy - 128)} Z")
    out.append(f'<defs><clipPath id="h{uid}"><path d="{hp}"/></clipPath></defs>')
    out.append(f'<path d="{hp}" fill="{L.skin}"/>')
    out.append(f'<g clip-path="url(#h{uid})">'
               f'<path d="M{pt(hx + 70, hy - 140)} Q{pt(hx + 50, hy)} {pt(hx + 74, hy + 140)} L{pt(hx + 140, hy + 140)} '
               f'L{pt(hx + 140, hy - 140)} Z" fill="{P["navy"]}" opacity="0.16"/></g>')
    if L.beard:
        out.append(f'<g clip-path="url(#h{uid})"><path d="M{pt(hx - 125, hy + 20)} Q{pt(hx + fx, hy + 170)} '
                   f'{pt(hx + 125, hy + 20)} L{pt(hx + 125, hy + 140)} L{pt(hx - 125, hy + 140)} Z" fill="{L.hair}"/>'
                   f'</g>')
    out.append(f'<path d="{hp}" fill="none" stroke="{OUTLINE}" stroke-width="{OL}"/>')
    # blush
    if Po.blush > 0:
        for side in (-1, 1):
            out.append(f'<ellipse cx="{hx + fx + side * 64:.1f}" cy="{hy + 46}" rx="22" ry="12" fill="{P["coral"]}" '
                       f'opacity="{0.45 * Po.blush:.2f}"/>')
    # eyes, brows
    for side in (-1, 1):
        ex = hx + fx + side * 49 + (turn * side * -6)
        out.append(eye_svg(Po, ex, hy - 2, side, L.skin, L.eye_colour, uid))
        out.append(brow_svg(Po, ex, hy - 44, side, darker(L.hair, 0.8) if L.hair_style != "bald" else OUTLINE))
    if L.glasses:
        for side in (-1, 1):
            ex = hx + fx + side * 46
            out.append(f'<rect x="{ex - 30:.1f}" y="{hy - 28}" width="60" height="52" rx="14" fill="#FFFFFF" '
                       f'fill-opacity="0.12" stroke="{OUTLINE}" stroke-width="6"/>')
        out.append(f'<path d="M{pt(hx + fx - 16, hy - 6)} L{pt(hx + fx + 16, hy - 6)}" stroke="{OUTLINE}" stroke-width="6"/>')
    # nose
    nx = hx + fx * 1.3
    out.append(f'<path d="M{pt(nx - 2, hy + 18)} Q{pt(nx + 12 + turn * 6, hy + 38)} {pt(nx - 6, hy + 42)}" '
               f'fill="none" stroke="{darker(L.skin, 0.62)}" stroke-width="6" stroke-linecap="round"/>')
    out.append(mouth_svg(Po, hx + fx * 1.1, hy + 74, L.lips))
    out.append(hair_front_svg(L, hx, hy, turn))
    return "".join(out)


# ------------------------------------------------------------------ assemble
_uid = [0]


def character_svg(L: Look, Po: Pose, flip=False):
    _uid[0] += 1
    uid = _uid[0]
    ground = 1000
    hip_y = 680
    sh_y = 450 - Po.breath * 4
    head_x, head_y = 300, 290 - Po.breath * 5 + Po.head_nod
    sx_off = 98 * L.build - 14
    body = []
    # arms behind the body are not used: both arms drawn in front for clarity
    body.append(legs_svg(L, hip_y, ground, Po.walk))
    body.append(torso_svg(L, sh_y, hip_y, Po.breath, uid))
    head = head_svg(L, Po, head_x, head_y, uid)
    hs = 1.22  # big cartoon head
    body.append(f'<g transform="rotate({Po.head_tilt:.2f} {head_x} {head_y + 150}) translate({head_x} {head_y + 150}) '
                f'scale({hs}) translate({-head_x} {-(head_y + 150)})">{head}</g>')
    body.append(arm_svg(L, -1, 300 - sx_off, sh_y + 24, Po.l_sh, Po.l_el, Po.l_hand, Po.l_prop))
    body.append(arm_svg(L, 1, 300 + sx_off, sh_y + 24, Po.r_sh, Po.r_el, Po.r_hand, Po.prop))
    inner = "".join(body)
    sc = L.height
    tf = (f"translate(300 1000) scale({-sc if flip else sc} {sc}) translate(-300 -1000) "
          f"rotate({Po.lean:.2f} 300 1000)")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-100 -60 800 1080" width="800" height="1080">'
            f'<g transform="{tf}">{inner}</g></svg>')


def render(L, Po, px_height, flip=False):
    """Render to a PIL RGBA image. px_height = pixel height of the 1080-unit canvas."""
    svg = character_svg(L, Po, flip)
    png = cairosvg.svg2png(bytestring=svg.encode(), output_height=int(px_height),
                           output_width=int(px_height * 800 / 1080))
    return Image.open(io.BytesIO(png)).convert("RGBA")


# canvas geometry for the compositor: feet are at local (300,1000) inside viewBox (-100,-60,800,1080)
FOOT_X_FRAC = (300 + 100) / 800
FOOT_Y_FRAC = (1000 + 60) / 1080
# the drawn person (top of hair ~ y 95 to feet 1000) = 905 local units
PERSON_UNITS = 905


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/expr_sheet.png"
    maya = Look("Maya", skin="#C68B62", hair="#2B1E1A", hair_style="bun", shirt=P["cream"],
                jacket=P["teal"], pants=P["navy"], lips="#9C4A45")
    raj = Look("Raj", skin="#E0AC84", hair="#4A3226", hair_style="side_part", shirt=P["white"],
               jacket=P["navy"], tie=P["coral"], pants="#2E3557", glasses=True, beard=True, build=1.1)
    names = list(EXPRESSIONS)
    sheet = Image.new("RGBA", (len(names) * 240, 2 * 330), P["cream"])
    for row, L in enumerate((maya, raj)):
        for i, n in enumerate(names):
            po = Pose(**expression(n))
            if n == "thinking":
                po.r_sh, po.r_el, po.r_hand, po.look_x, po.look_y = 20, 150, "fist", 0.6, -0.8
            if n == "proud":
                po.l_sh, po.l_el, po.r_sh, po.r_el = 40, 120, 40, 120
            if n == "surprised":
                po.mouth = "E"
            if n == "laughing":
                po.mouth = "D"; po.head_tilt = -6
            if n == "happy":
                po.r_sh, po.r_el, po.r_hand = 70, 60, "open"
            im = render(L, po, 330)
            sheet.alpha_composite(im, (i * 240 - 0, row * 330))
    sheet.save(out)
    print("saved", out)
