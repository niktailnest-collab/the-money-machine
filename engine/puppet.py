"""Cut-out cartoon characters drawn in code (owner, 18 Dec 2026: the AI-painted people all looked alike, barely
moved, and you couldn't tell who was talking).

Every character is a small rig of flat shapes with clean outlines and one cel shadow: head, hair, eyes, brows,
mouth (Rhubarb visemes A-H/X), torso, two arms (shoulder + elbow + mitten hand). Designs are explicit, so two people
never look alike, and they look the same in every scene. Motion: pose-to-pose gestures with eased transitions,
breathing, blinks, head nods while talking, typing, holding a phone, pointing, thinking, celebrating.

    spec = Design(hair="messy", hair_color=(0.12,0.1,0.1), skin=SKIN[2], top="hoodie", top_color=(...), glasses=True)
    draw(ctx, spec, x, y, scale, t, state)   # cairo context; (x, y) = neck base; state: pose, mouth, facing...

Units: a head is about 100 units tall; scale = pixels per unit.
"""
import math
from dataclasses import dataclass, field

try:
    import cairocffi as _cairo
except Exception:  # (some tests draw without cairo installed under that name)
    import cairo as _cairo
cairo_linear = _cairo.LinearGradient

OUTLINE = (0.17, 0.11, 0.10)  # (21 Dec 2026: a warm dark brown, thinner - blends with the painted sets)
LW = 4.0  # outline width in units

SKIN = [(0.98, 0.86, 0.74), (0.95, 0.78, 0.64), (0.87, 0.67, 0.50), (0.72, 0.52, 0.37), (0.52, 0.36, 0.25)]


@dataclass
class Design:
    name: str = ""
    skin: tuple = SKIN[1]
    hair: str = "short"            # short | messy | side | curly | long | bun | buzz | ponytail
    hair_color: tuple = (0.12, 0.10, 0.10)
    top: str = "tshirt"            # tshirt | hoodie | shirt | blazer
    top_color: tuple = (0.25, 0.45, 0.75)
    accent: tuple = (0.95, 0.95, 0.95)
    glasses: bool = False
    beard: bool = False
    feminine: bool = False
    width: float = 1.0             # body width
    height: float = 1.0
    eye_color: tuple = (0.25, 0.18, 0.12)
    pants: tuple = (0.20, 0.22, 0.30)
    shoes: tuple = (0.15, 0.13, 0.13)


def shade(c, k):
    return tuple(max(0.0, min(1.0, v * k)) for v in c)


LIGHT = {"side": 1}  # where the room's light comes from, in the character's own (possibly mirrored) drawing space


def _fill_stroke(ctx, fill, lw=LW):
    """A shape filled with soft light and shade, not one flat colour (21 Dec 2026: flat-coloured people looked
    pasted onto the painted rooms): lighter towards the light and the top, darker on the far side and underneath,
    so every face, sleeve and lock of hair reads as round. Then the outline."""
    x0, y0, x1, y1 = ctx.fill_extents()
    if x1 - x0 > 6 and y1 - y0 > 6:
        sd = LIGHT["side"]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        dx, dy = (x1 - x0) * 0.55 * sd, (y1 - y0) * 0.55
        g = cairo_linear(cx + dx, cy - dy, cx - dx, cy + dy)
        g.add_color_stop_rgb(0.0, *shade(fill, 1.15))
        g.add_color_stop_rgb(0.42, *fill)
        g.add_color_stop_rgb(1.0, *shade(fill, 0.82))
        ctx.set_source(g)
    else:
        ctx.set_source_rgb(*fill)
    ctx.fill_preserve()
    ctx.set_source_rgb(*OUTLINE)
    ctx.set_line_width(lw)
    ctx.stroke()


def _ellipse(ctx, cx, cy, rx, ry):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(rx, ry)
    ctx.arc(0, 0, 1, 0, 2 * math.pi)
    ctx.restore()


def _rrect(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


# ------------------------------------------------------------------ poses
# Hand targets in body units, per side: x > 0 = out to that side, x < 0 = across the body; y down from the face
# centre (chin ~70, shoulders 108, belt 300). The arm finds its own elbow (two-bone IK), so a pose is just
# "where are the hands", and blending two poses moves the hands along a natural path.
POSES = {
    "idle": {"lx": 92, "ly": 262, "rx": 92, "ry": 262, "tilt": 0, "lean": 0},
    "explain": {"lx": 92, "ly": 262, "rx": 135, "ry": 175, "tilt": 3, "lean": 2},
    "explain2": {"lx": 135, "ly": 170, "rx": 92, "ry": 262, "tilt": -3, "lean": 2},
    "open": {"lx": 150, "ly": 175, "rx": 150, "ry": 175, "tilt": 0, "lean": 0},
    "point": {"lx": 92, "ly": 262, "rx": 245, "ry": 118, "tilt": 4, "lean": 4},
    "think": {"lx": 22, "ly": 78, "rx": -20, "ry": 215, "tilt": -6, "lean": 0},
    "shrug": {"lx": 158, "ly": 125, "rx": 158, "ry": 125, "tilt": 7, "lean": -2},
    "cross": {"lx": -45, "ly": 185, "rx": -45, "ry": 200, "tilt": 0, "lean": -3},
    "celebrate": {"lx": 120, "ly": -70, "rx": 120, "ry": -70, "tilt": 0, "lean": 0},
    "type": {"lx": 30, "ly": 225, "rx": 30, "ry": 225, "tilt": 9, "lean": 5, "typing": 1.0},
    "phone": {"lx": 15, "ly": 160, "rx": 92, "ry": 262, "tilt": 12, "lean": 3},
    "facepalm": {"lx": 8, "ly": 12, "rx": 92, "ry": 262, "tilt": 12, "lean": 4},
    "worried": {"lx": -8, "ly": 150, "rx": -8, "ry": 158, "tilt": 8, "lean": 2},
    "wave": {"lx": 92, "ly": 262, "rx": 150, "ry": -20, "tilt": -4, "lean": 0},
    # clear actions (owner, 18 Dec 2026: "give viewers more clear actions")
    "call": {"lx": 52, "ly": 16, "rx": 92, "ry": 262, "tilt": -8, "lean": 0, "phone": 1.0},
    "read": {"lx": 62, "ly": 178, "rx": 62, "ry": 178, "tilt": 10, "lean": 3, "paper": 1.0},
    "thumbsup": {"lx": 118, "ly": 150, "rx": 92, "ry": 262, "tilt": -4, "lean": 2, "thumb": 1.0},
    "scratch": {"lx": 28, "ly": -78, "rx": 92, "ry": 262, "tilt": 9, "lean": 0},
    "slump": {"lx": 66, "ly": 290, "rx": 66, "ry": 290, "tilt": 12, "lean": 7},
}
EMOTIONS = {  # brow angle (+ = inner end up: worried), brow height, mouth curve (+ smile), eye squint
    "neutral": (0, 0, 0.2, 0), "happy": (-4, 2, 1.0, 0.25), "excited": (-8, 6, 1.2, 0), "worried": (14, 3, -0.6, 0),
    "sceptical": (-10, -2, -0.2, 0.3), "focused": (-6, -3, 0, 0.35), "surprised": (4, 9, 0.2, -0.2),
    "proud": (-5, 0, 0.8, 0.3), "tired": (6, -3, -0.3, 0.45), "angry": (-16, -4, -0.8, 0.3),
}


def ease(a, b, k):
    k = max(0.0, min(1.0, k))
    k = k * k * (3 - 2 * k)
    return a + (b - a) * k


def blend(p0, p1, k):
    keys = set(p0) | set(p1)
    return {key: ease(p0.get(key, 0.0), p1.get(key, 0.0), k) for key in keys}


@dataclass
class State:
    pose: dict = field(default_factory=lambda: dict(POSES["idle"]))
    emotion: str = "neutral"
    mouth: str = "X"        # Rhubarb viseme
    blink: float = 0.0      # 0 open .. 1 closed
    facing: int = 1         # 1 = faces right, -1 = faces left
    look: float = 0.0       # eyes -1..1 sideways
    nod: float = 0.0        # head offset while talking
    breath: float = 0.0
    prop: object = ""       # "phone" | "" | a workshop prop: draw(ctx, x, y, scale) ; drawn in the near (left) hand
    walk: object = None     # walking phase in radians, None = standing
    legs: bool = True       # False when a desk or the frame hides them
    type_phase: float = 0.0
    sway: float = 0.0       # body weight shift, degrees (idle motion)
    head_tilt: float = 0.0  # extra head tilt on top of the pose, degrees (idle motion)


# ------------------------------------------------------------------ parts
def _ik(sx, sy, tx, ty, a, b, side):
    """Elbow and hand for a two-bone arm from (sx, sy) toward (tx, ty); the elbow bends out and down."""
    dx, dy = tx - sx, ty - sy
    d = max(1e-3, min(math.hypot(dx, dy), a + b - 0.5))
    base = math.atan2(dy, dx)
    k = max(-1.0, min(1.0, (a * a + d * d - b * b) / (2 * a * d)))
    off = math.acos(k)
    best = None
    for sgn in (1, -1):
        ang = base + sgn * off
        ex, ey = sx + math.cos(ang) * a, sy + math.sin(ang) * a
        score = ex * side * 0.35 + ey  # prefer elbows out to the side and low
        if best is None or score > best[0]:
            best = (score, ex, ey)
    _, ex, ey = best
    hx, hy = sx + math.cos(base) * d, sy + math.sin(base) * d
    return ex, ey, hx, hy


def _tube_light(ctx, a, b, w, col):
    """A limb or sleeve as a rounded tube, not a flat band (21 Dec 2026): a soft shadow along its far side from the
    room's light and a thin highlight along the near side, both well inside its outline."""
    ux, uy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(ux, uy)
    if n < 2:
        return
    nx, ny = -uy / n, ux / n
    if nx * LIGHT["side"] - ny * 0.6 < 0:  # the normal pointing at the light (from the side, a little from above)
        nx, ny = -nx, -ny
    ctx.save()
    ctx.set_line_cap(0)
    for off, ww, c, al in ((-0.25, 0.40, shade(col, 0.76), 0.6), (0.22, 0.20, shade(col, 1.18), 0.5)):
        ctx.set_source_rgba(*c, al)
        ctx.set_line_width(w * ww)
        ctx.move_to(a[0] + nx * w * off, a[1] + ny * w * off)
        ctx.line_to(b[0] + nx * w * off, b[1] + ny * w * off)
        ctx.stroke()
    ctx.restore()


def _limb(ctx, pts, col, w):
    ctx.set_line_cap(1)
    ctx.set_line_join(1)
    for c, ww in ((OUTLINE, w + 2 * LW), (col, w)):
        ctx.set_source_rgb(*c)
        ctx.set_line_width(ww)
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.stroke()
    for a, b in zip(pts, pts[1:]):
        _tube_light(ctx, a, b, w, col)


def _hand(ctx, d, hx, hy, ang, thumb_up=False):
    """A mitten hand along the forearm direction `ang`, with a thumb on top (drawn first, the palm overlaps it)."""
    ctx.save()
    ctx.translate(hx, hy)
    ctx.rotate(ang)
    if not thumb_up:
        _ellipse(ctx, 2, -11, 6.5, 9)
        _fill_stroke(ctx, d.skin, LW * 0.75)
    _ellipse(ctx, 6, 0, 15, 12.5)
    _fill_stroke(ctx, d.skin, LW * 0.85)
    ctx.set_source_rgba(*shade(d.skin, 0.8), 0.9)  # finger crease
    ctx.set_line_width(2.2)
    ctx.move_to(12, 3)
    ctx.line_to(19, 3)
    ctx.move_to(11, -3.5)
    ctx.line_to(17, -3.5)
    ctx.stroke()
    ctx.restore()


def _arm(ctx, d, side, sx, sy, tx, ty, sleeve, prop="", thumb=False):
    up, fo = 82 * d.height, 80 * d.height
    ex, ey, hx, hy = _ik(sx, sy, tx, ty, up, fo, side)
    fore = d.skin if d.top == "tshirt" else sleeve
    wu, wf = (28, 22) if d.feminine else (31, 25)
    ctx.set_line_cap(1)
    ctx.set_line_join(1)
    # outlines of every piece first, then the fills: no seam at the elbow
    if d.top == "tshirt":  # bare arm, then a short sleeve over it cut straight at its hem
        mx, my = sx + (ex - sx) * 0.6, sy + (ey - sy) * 0.6
        pieces = [((sx, sy), (ex, ey), wf, fore), ((ex, ey), (hx, hy), wf, fore)]
    else:
        pieces = [((sx, sy), (ex, ey), wu, sleeve), ((ex, ey), (hx, hy), wf, fore)]
    for a, b, w, c in pieces:
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(w + 2 * LW)
        ctx.move_to(*a)
        ctx.line_to(*b)
        ctx.stroke()
    for a, b, w, c in pieces[::-1]:
        ctx.set_source_rgb(*c)
        ctx.set_line_width(w)
        ctx.move_to(*a)
        ctx.line_to(*b)
        ctx.stroke()
    for a, b, w, c in pieces[::-1]:
        _tube_light(ctx, a, b, w, c)
    if d.top == "tshirt":
        ux, uy = ex - sx, ey - sy
        n = math.hypot(ux, uy) or 1.0
        ux, uy = ux / n, uy / n
        ctx.save()  # keep only the shoulder side of the hem line
        ctx.move_to(mx - uy * 200, my + ux * 200)
        ctx.line_to(mx + uy * 200, my - ux * 200)
        ctx.line_to(mx + uy * 200 - ux * 300, my - ux * 200 - uy * 300)
        ctx.line_to(mx - uy * 200 - ux * 300, my + ux * 200 - uy * 300)
        ctx.close_path()
        ctx.clip()
        for c, w in ((OUTLINE, wu + 2 + 2 * LW), (sleeve, wu + 2)):
            ctx.set_source_rgb(*c)
            ctx.set_line_width(w)
            ctx.move_to(sx, sy)
            ctx.line_to(mx + ux * 20, my + uy * 20)
            ctx.stroke()
        _tube_light(ctx, (sx, sy), (mx + ux * 20, my + uy * 20), wu + 2, sleeve)
        ctx.restore()
        hw = (wu + 2) / 2 + LW
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(LW)
        ctx.set_line_cap(0)
        ctx.move_to(mx - uy * hw, my + ux * hw)
        ctx.line_to(mx + uy * hw, my - ux * hw)
        ctx.stroke()
        ctx.set_line_cap(1)
    elif d.top in ("hoodie", "shirt", "blazer"):  # a cuff at the wrist
        cx, cy = hx + (ex - hx) * 0.16, hy + (ey - hy) * 0.16
        ang = math.atan2(hy - ey, hx - ex) + math.pi / 2
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(LW * 0.6)
        hw = wf / 2
        ctx.move_to(cx - math.cos(ang) * hw, cy - math.sin(ang) * hw)
        ctx.line_to(cx + math.cos(ang) * hw, cy + math.sin(ang) * hw)
        ctx.stroke()
    if callable(prop):  # a workshop prop (engine/extras): held just above the hand, upright, 2/3 of a head tall
        ctx.save()
        px = hx  # (kept clear of the face: near the head it is held out to the side, by its edge)
        if hy < 200 and abs(hx) < 100:
            px = (100 if hx >= 0 else -100) * (1 - max(0.0, hy - 120) / 80) + hx * max(0.0, hy - 120) / 80
        ctx.translate(px, hy - 30)
        if ctx.get_matrix().xx < 0:  # (never mirrored: a word or a label on it reads the right way round)
            ctx.scale(-1, 1)
        try:
            prop(ctx, 0.0, 0.0, 0.8)
        except Exception as e:  # (a broken prop never stops a film)
            print(f"[puppet] prop failed: {type(e).__name__}", flush=True)
        ctx.restore()
    if prop == "phone":
        ctx.save()
        ctx.translate(hx, hy - 8)
        _rrect(ctx, -17, -44, 34, 62, 7)
        _fill_stroke(ctx, (0.12, 0.13, 0.17), LW * 0.8)
        _rrect(ctx, -12, -38, 24, 48, 3)
        ctx.set_source_rgb(0.45, 0.75, 1.0)
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.35)
        ctx.move_to(-9, -34)
        ctx.line_to(4, -34)
        ctx.line_to(-9, -16)
        ctx.close_path()
        ctx.fill()
        ctx.restore()
    if thumb:  # a thumb up above the fist
        _rrect(ctx, hx - 6.5, hy - 38, 13, 30, 6.5)
        _fill_stroke(ctx, d.skin, LW * 0.8)
        _ellipse(ctx, hx, hy, 15, 13)
        _fill_stroke(ctx, d.skin, LW * 0.85)
    else:
        _hand(ctx, d, hx, hy, math.atan2(hy - ey, hx - ex) - 0.0)
    return hx, hy


def _paper(ctx, k):
    """A sheet of paper held up in front of the chest (fades in with the pose)."""
    ctx.save()
    ctx.translate(0, 150)
    ctx.rotate(math.radians(-4))
    ctx.push_group()
    ctx.rectangle(-58, -48, 116, 96)
    _fill_stroke(ctx, (0.97, 0.96, 0.92), LW * 0.8)
    ctx.set_source_rgb(0.62, 0.64, 0.72)
    for i in range(5):
        ctx.rectangle(-44, -32 + i * 15, 88 - (i % 2) * 26, 5)
        ctx.fill()
    ctx.pop_group_to_source()
    ctx.paint_with_alpha(min(1.0, k))
    ctx.restore()


def _legs(ctx, d, walk):
    """Hips at y=300, feet at ~465. walk: phase in radians (None = standing). Each leg swings from the hip, the knee
    bends forward while the foot passes, and the lifted foot clears the floor."""
    w = 34 * d.width
    lw = 34 if d.feminine else 38
    legs = []
    for side, ph in ((-1, 0.0), (1, math.pi)):
        hx, hy = side * w, 296
        if walk is None:
            fx, fy, kx, ky = hx + side * 4, 462, hx + side * 2, 382
        else:
            a = walk + ph
            fx = hx + math.sin(a) * 46
            lift = max(0.0, math.cos(a)) * 20  # the foot swinging forward is in the air
            fy = 462 - lift
            kx, ky = (hx + fx) / 2 + 6 + lift * 0.9, 382 - lift * 0.4
        legs.append((math.cos(walk + ph) if walk is not None else side, hx, hy, kx, ky, fx, fy))
    legs.sort(key=lambda l: -l[0] if walk is not None else l[0])  # the far leg first
    for _, hx, hy, kx, ky, fx, fy in legs:
        _limb(ctx, [(hx, hy), (kx, ky), (fx, fy)], d.pants, lw)
        ctx.move_to(fx - 20, fy + 14)  # a shoe: flat sole, rounded toe pointing forward
        ctx.line_to(fx - 20, fy - 4)
        ctx.curve_to(fx - 14, fy - 12, fx + 10, fy - 10, fx + 22, fy)
        ctx.curve_to(fx + 40, fy + 2, fx + 44, fy + 14, fx + 40, fy + 14)
        ctx.close_path()
        _fill_stroke(ctx, d.shoes, LW * 0.9)
        ctx.set_source_rgba(1, 1, 1, 0.5)
        ctx.set_line_width(3)
        ctx.move_to(fx - 18, fy + 9)
        ctx.line_to(fx + 40, fy + 9)
        ctx.stroke()


def _torso_path(ctx, d, w, top, bot):
    if d.feminine:  # narrower shoulders, a waist, then hips
        sh, wa, hi = w * 0.86, w * 0.68, w * 0.9
    else:  # broad shoulders, a gentle taper
        sh, wa, hi = w * 0.98, w * 0.86, w * 0.88
    ctx.move_to(-sh, top + 24)
    ctx.curve_to(-sh, top - 2, -w * 0.5, top - 10, 0, top - 10)
    ctx.curve_to(w * 0.5, top - 10, sh, top - 2, sh, top + 24)
    ctx.curve_to(sh * 1.0, top + 80, wa, bot - 110, wa, bot - 80)
    ctx.curve_to(wa, bot - 40, hi, bot - 30, hi, bot)
    ctx.line_to(-hi, bot)
    ctx.curve_to(-hi, bot - 30, -wa, bot - 40, -wa, bot - 80)
    ctx.curve_to(-wa, bot - 110, -sh * 1.0, top + 80, -sh, top + 24)
    ctx.close_path()


def _torso(ctx, d, k):
    w = 78 * d.width
    top, bot = 95, 300
    _torso_path(ctx, d, w, top, bot)
    _fill_stroke(ctx, d.top_color)
    # cel shadow on the far side, clipped to the body
    ctx.save()
    _torso_path(ctx, d, w - LW * 0.5, top, bot)
    ctx.clip()
    ctx.move_to(w * 0.3, top - 12)
    ctx.curve_to(w * 0.62, top + 60, w * 0.5, bot - 90, w * 0.58, bot + 4)
    ctx.line_to(w * 1.2, bot + 4)
    ctx.line_to(w * 1.2, top - 12)
    ctx.close_path()
    ctx.set_source_rgba(*shade(d.top_color, 0.72), 0.85)
    ctx.fill()
    ctx.rectangle(-w * 1.2, bot - 16, w * 2.4, 20)  # hem / belt shadow
    ctx.set_source_rgba(*shade(d.top_color, 0.6), 0.55)
    ctx.fill()
    ctx.rectangle(-w * 1.2, top - 12, w * 2.4, 26)  # under the chin
    ctx.set_source_rgba(*shade(d.top_color, 0.7), 0.35)
    ctx.fill()
    ctx.set_source_rgba(*shade(d.top_color, 0.66), 0.45)  # two soft folds from the armpits (21 Dec 2026)
    ctx.set_line_width(3.0)
    ctx.set_line_cap(1)
    for sx in (-1, 1):
        ctx.move_to(sx * w * 0.80, top + 58)
        ctx.curve_to(sx * w * 0.62, top + 82, sx * w * 0.52, top + 104, sx * w * 0.50, top + 128)
        ctx.stroke()
    ctx.restore()
    ctx.set_source_rgb(*OUTLINE)
    ctx.set_line_width(LW * 0.7)
    if d.top == "hoodie":
        ctx.move_to(-w * 0.62, top - 4)  # hood folded round the neck
        ctx.curve_to(-w * 0.5, top + 36, w * 0.5, top + 36, w * 0.62, top - 4)
        ctx.set_source_rgb(*shade(d.top_color, 0.85))
        ctx.fill_preserve()
        ctx.set_source_rgb(*OUTLINE)
        ctx.stroke()
        ctx.set_source_rgb(*d.accent)
        ctx.set_line_width(3)
        for sx in (-12, 12):
            ctx.move_to(sx, top + 24)
            ctx.line_to(sx * 1.25, top + 72)
            ctx.stroke()
        for sx in (-12, 12):
            _ellipse(ctx, sx * 1.25, top + 75, 3.2, 4)
            ctx.fill()
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(LW * 0.6)
        ctx.move_to(-w * 0.5, top + 190)
        ctx.line_to(-w * 0.4, top + 135)
        ctx.line_to(w * 0.4, top + 135)
        ctx.line_to(w * 0.5, top + 190)
        ctx.stroke()
    elif d.top == "shirt" or d.top == "blazer":
        if d.top == "blazer":  # an open jacket over a light shirt
            ctx.move_to(-26, top - 8)
            ctx.line_to(-14, bot)
            ctx.line_to(14, bot)
            ctx.line_to(26, top - 8)
            ctx.close_path()
            ctx.set_source_rgb(*d.accent)
            ctx.fill_preserve()
            ctx.set_source_rgb(*OUTLINE)
            ctx.stroke()
            for sx in (-1, 1):  # lapels
                ctx.move_to(sx * 26, top - 8)
                ctx.line_to(sx * 44, top + 40)
                ctx.line_to(sx * 22, top + 70)
                ctx.line_to(sx * 14, bot - 40)
                ctx.stroke()
        else:
            for sx in (-1, 1):  # collar points
                ctx.move_to(sx * 4, top + 6)
                ctx.line_to(sx * 28, top - 8)
                ctx.line_to(sx * 22, top + 22)
                ctx.close_path()
                ctx.set_source_rgb(*shade(d.top_color, 1.12))
                ctx.fill_preserve()
                ctx.set_source_rgb(*OUTLINE)
                ctx.stroke()
            ctx.move_to(0, top + 8)
            ctx.line_to(0, bot)
            ctx.stroke()
            for y in (top + 50, top + 100, top + 150):
                _ellipse(ctx, 7, y, 3.2, 3.2)
                ctx.fill()
    else:  # tshirt collar
        ctx.move_to(-26, top - 9)
        ctx.curve_to(-20, top + 16, 20, top + 16, 26, top - 9)
        ctx.stroke()


def _hair_back(ctx, d):
    c = d.hair_color
    if d.hair in ("long", "ponytail"):
        ctx.move_to(-56, -20)
        ctx.curve_to(-70, 60, -62, 120, -40, 140 if d.hair == "long" else 60)
        ctx.line_to(40, 140 if d.hair == "long" else 60)
        ctx.curve_to(62, 120, 70, 60, 56, -20)
        ctx.close_path()
        _fill_stroke(ctx, shade(c, 0.85))
    if d.hair == "ponytail":
        _ellipse(ctx, 62, -10, 20, 34)
        _fill_stroke(ctx, shade(c, 0.85))
    if d.hair == "bun":
        _ellipse(ctx, 0, -78, 26, 22)
        _fill_stroke(ctx, c)


def _hair_locks(ctx, d):
    """Long hair: locks that fall in front of the shoulders, framing the face."""
    if d.hair != "long":
        return
    for sx in (-1, 1):
        ctx.move_to(sx * 50, -10)
        ctx.curve_to(sx * 60, 30, sx * 58, 70, sx * 62, 104)
        ctx.curve_to(sx * 54, 100, sx * 46, 96, sx * 40, 86)
        ctx.curve_to(sx * 46, 50, sx * 44, 20, sx * 40, -4)
        ctx.close_path()
        _fill_stroke(ctx, d.hair_color, LW * 0.8)


def _hair_front(ctx, d):
    c = d.hair_color
    h = d.hair
    if h == "buzz":
        ctx.move_to(-46, -22)
        ctx.curve_to(-46, -66, 46, -66, 46, -22)
        ctx.curve_to(30, -40, -30, -40, -46, -22)
        _fill_stroke(ctx, c, LW * 0.8)
        return
    if h == "curly":
        for (x, y, r) in ((-40, -36, 22), (-20, -54, 24), (6, -58, 25), (30, -50, 23), (46, -30, 20),
                          (-50, -10, 16), (52, -6, 15)):
            _ellipse(ctx, x, y, r, r)
            _fill_stroke(ctx, c, LW * 0.8)
        return
    ctx.move_to(-50, -2)
    if h == "messy":
        ctx.curve_to(-60, -50, -30, -72, 0, -70)
        ctx.line_to(8, -84)
        ctx.line_to(18, -68)
        ctx.line_to(32, -78)
        ctx.line_to(36, -62)
        ctx.curve_to(58, -50, 56, -20, 50, -2)
        ctx.curve_to(40, -30, 20, -36, 10, -24)
        ctx.line_to(4, -38)
        ctx.curve_to(-10, -26, -30, -30, -50, -2)
    elif h == "side":
        ctx.curve_to(-58, -56, -20, -74, 12, -70)
        ctx.curve_to(48, -66, 58, -34, 50, -6)
        ctx.curve_to(30, -40, -10, -44, -30, -30)
        ctx.curve_to(-40, -22, -46, -12, -50, -2)
    elif h in ("long", "ponytail", "bun"):
        ctx.curve_to(-58, -56, -24, -72, 0, -70)
        ctx.curve_to(26, -72, 58, -56, 50, -2)
        ctx.curve_to(40, -26, 20, -40, 0, -40)
        ctx.curve_to(-20, -40, -40, -26, -50, -2)
    else:  # short, with a fringe that breaks into a few locks over the forehead
        ctx.curve_to(-56, -54, -26, -70, 2, -68)
        ctx.curve_to(34, -68, 56, -50, 50, -4)
        ctx.curve_to(46, -22, 40, -32, 30, -36)
        ctx.curve_to(26, -30, 22, -26, 16, -24)
        ctx.curve_to(14, -32, 10, -36, 4, -38)
        ctx.curve_to(-2, -30, -8, -28, -14, -27)
        ctx.curve_to(-16, -34, -20, -38, -26, -38)
        ctx.curve_to(-36, -32, -44, -22, -50, -2)
    ctx.close_path()
    _fill_stroke(ctx, c)
    ctx.set_source_rgba(*shade(c, 0.6), 0.9)  # a couple of strand lines give the hair a direction
    ctx.set_line_width(2.5)
    ctx.set_line_cap(1)
    for x0 in (-30, 14):
        ctx.move_to(x0, -60)
        ctx.curve_to(x0 + 4, -52, x0 + 6, -46, x0 + 4, -40)
        ctx.stroke()
    ctx.set_source_rgba(1, 1, 1, 0.18)  # a soft highlight band
    ctx.set_line_width(5)
    ctx.move_to(-26, -50)
    ctx.curve_to(-10, -58, 10, -58, 24, -52)
    ctx.stroke()


def _mouth(ctx, d, st, curve):
    m = st.mouth
    ctx.save()
    ctx.translate(0, 34)
    if m in ("X", "A"):  # closed: a line that smiles or frowns
        ctx.move_to(-14, 0)
        ctx.curve_to(-6, curve * 8, 6, curve * 8, 14, 0)
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(LW * 0.8)
        ctx.stroke()
    else:
        w, h = {"B": (15, 5), "C": (17, 10), "D": (20, 16), "E": (12, 11), "F": (9, 8), "G": (15, 6),
                "H": (16, 10)}.get(m, (14, 6))
        _ellipse(ctx, 0, 3 + curve * 1.5, w, h)
        ctx.set_source_rgb(0.35, 0.08, 0.10)
        ctx.fill_preserve()
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(LW * 0.7)
        ctx.stroke()
        if m in ("B", "C", "D", "G"):  # upper teeth
            ctx.save()
            _ellipse(ctx, 0, 3 + curve * 1.5, w - 2, h - 1)
            ctx.clip()
            ctx.rectangle(-w, 3 + curve * 1.5 - h, 2 * w, h * 0.55)
            ctx.set_source_rgb(1, 1, 1)
            ctx.fill()
            ctx.restore()
        if m in ("D", "H"):  # tongue
            ctx.save()
            _ellipse(ctx, 0, 3 + curve * 1.5, w - 2, h - 1)
            ctx.clip()
            _ellipse(ctx, 0, 3 + h * 0.7, w * 0.6, h * 0.5)
            ctx.set_source_rgb(0.85, 0.40, 0.45)
            ctx.fill()
            ctx.restore()
    ctx.restore()


def _face_path(ctx, j=1.0):
    ctx.move_to(-46, -24)
    ctx.curve_to(-48, 18, -34 * j, 50, 0, 58)
    ctx.curve_to(34 * j, 50, 48, 18, 46, -24)
    ctx.curve_to(40, -62, -40, -62, -46, -24)
    ctx.close_path()


def _head(ctx, d, st):
    brow, bh, curve, squint = EMOTIONS.get(st.emotion, EMOTIONS["neutral"])
    # ears
    for sx in (-1, 1):
        _ellipse(ctx, sx * 47, 4, 9, 13)
        _fill_stroke(ctx, d.skin, LW * 0.8)
    # face (a softer, narrower jaw for feminine designs)
    j = 0.86 if d.feminine else 1.0
    _face_path(ctx, j)
    _fill_stroke(ctx, d.skin)
    ctx.save()  # cel shadow on the far cheek, clipped to the face
    _face_path(ctx, j)
    ctx.clip()
    ctx.move_to(18, -70)
    ctx.curve_to(40, -30, 42, 20, 20, 64)
    ctx.line_to(60, 64)
    ctx.line_to(60, -70)
    ctx.close_path()
    ctx.set_source_rgba(*shade(d.skin, 0.84), 0.85)
    ctx.fill()
    ctx.restore()
    if d.beard:
        ctx.move_to(-40, 12)
        ctx.curve_to(-36, 50, -10, 60, 0, 60)
        ctx.curve_to(10, 60, 36, 50, 40, 12)
        ctx.curve_to(30, 40, -30, 40, -40, 12)
        ctx.set_source_rgba(*d.hair_color, 0.9)
        ctx.fill()
    # cheeks
    ctx.set_source_rgba(0.95, 0.45, 0.45, 0.18)
    for sx in (-1, 1):
        _ellipse(ctx, sx * 26, 22, 10, 6)
        ctx.fill()
    # eyes
    ey = -2
    open_ = max(0.08, (1 - st.blink) * (1 - squint * 0.5))
    for sx in (-1, 1):
        cx = sx * 19 + st.look * 2
        _ellipse(ctx, cx, ey, 11, 13 * open_)
        ctx.set_source_rgb(1, 1, 1)
        ctx.fill_preserve()
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(LW * 0.5)
        ctx.stroke()
        if open_ > 0.6:  # a heavier upper lid gives the eye a direction
            ctx.save()
            ctx.translate(cx, ey)
            ctx.scale(1, open_)
            ctx.arc(0, 0, 11, math.pi * 1.1, math.pi * 1.9)
            ctx.restore()
            ctx.set_line_width(LW * 0.85)
            ctx.set_line_cap(1)
            ctx.stroke()
        if open_ > 0.3:
            ctx.save()
            _ellipse(ctx, cx, ey, 11, 13 * open_)
            ctx.clip()
            _ellipse(ctx, cx + st.look * 4, ey + 1, 7.5, 9)
            ctx.set_source_rgb(*d.eye_color)
            ctx.fill()
            _ellipse(ctx, cx + st.look * 4, ey + 2, 4, 5)
            ctx.set_source_rgb(0.05, 0.04, 0.05)
            ctx.fill()
            _ellipse(ctx, cx + st.look * 4 + 3, ey - 3, 2.4, 2.4)
            ctx.set_source_rgb(1, 1, 1)
            ctx.fill()
            ctx.restore()
        if d.feminine:  # lashes
            ctx.set_source_rgb(*OUTLINE)
            ctx.set_line_width(LW * 0.6)
            ctx.move_to(cx + sx * 9, ey - 9 * open_)
            ctx.line_to(cx + sx * 15, ey - 13 * open_)
            ctx.stroke()
        # brows: thick tapered strokes in the hair colour
        bx, by = cx, ey - 21 - bh
        inner = -sx  # the inner end of each brow points to the nose
        lift = math.tan(math.radians(brow)) * 11
        ix, iy = bx + inner * 11, by - lift
        ox, oy = bx - inner * 12, by + 1
        mx, my = bx, by - 4.5 - lift * 0.35
        ctx.move_to(ix, iy + 2.6)
        ctx.curve_to(ix, iy - 3.2, mx, my - 3.6, ox, oy - 0.5)
        ctx.curve_to(mx, my + 2.6, ix, iy + 3.4, ix, iy + 2.6)
        ctx.close_path()
        ctx.set_source_rgb(*shade(d.hair_color, 0.8))
        ctx.set_line_width(2.4)
        ctx.set_line_join(1)
        ctx.fill_preserve()
        ctx.stroke()
    if d.glasses:  # frames a little larger than the eyes, a tinted lens and a glint
        for sx in (-1, 1):
            _rrect(ctx, sx * 20 - 18, ey - 14, 36, 28, 10)
            ctx.set_source_rgba(0.75, 0.85, 1.0, 0.07)
            ctx.fill_preserve()
            ctx.set_source_rgb(0.10, 0.09, 0.12)
            ctx.set_line_width(4.2)
            ctx.stroke()
            ctx.set_source_rgba(1, 1, 1, 0.55)
            ctx.set_line_width(2.4)
            ctx.move_to(sx * 20 + 6, ey - 9)
            ctx.line_to(sx * 20 + 12, ey - 3)
            ctx.stroke()
        ctx.set_source_rgb(0.10, 0.09, 0.12)
        ctx.set_line_width(4)
        ctx.move_to(-3, ey - 4)
        ctx.curve_to(-1, ey - 7, 1, ey - 7, 3, ey - 4)
        ctx.stroke()
        for sx in (-1, 1):  # arms to the ears
            ctx.move_to(sx * 38, ey - 6)
            ctx.line_to(sx * 47, ey - 4)
            ctx.stroke()
    # nose
    ctx.set_source_rgb(*shade(d.skin, 0.7))
    ctx.set_line_width(3)
    ctx.move_to(2, 10)
    ctx.curve_to(6, 18, 4, 20, -2, 20)
    ctx.stroke()
    _mouth(ctx, d, st, curve)
    _hair_locks(ctx, d)
    _hair_front(ctx, d)


HEAD = 1.22  # head scale: big, readable faces


def draw(ctx, d, x, y, scale, t, st):
    """The character with its face centre at (x, y); its feet are about 470 * scale lower."""
    p = st.pose
    LIGHT["side"] = LIGHT.get("room", 1) * (1 if st.facing >= 0 else -1)
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(scale * st.facing, scale)
    ctx.set_line_join(1)
    if st.walk is not None:  # the body rises as each leg passes under it
        ctx.translate(0, -5 * abs(math.cos(st.walk)))
    if st.legs:
        _legs(ctx, d, st.walk)
    ctx.translate(0, 300)
    ctx.rotate(math.radians(p.get("lean", 0) * 0.5 + st.sway))
    ctx.translate(0, -300)
    br = 1 + 0.012 * math.sin(st.breath)
    ctx.translate(0, 300)
    ctx.scale(1, br)
    ctx.translate(0, -300)
    sleeve = shade(d.top_color, 0.92)
    sy = 112 + 1.5 * math.sin(st.breath)  # shoulders rise a little with each breath
    sw = 70 * d.width * (0.9 if d.feminine else 1.0)
    typing = p.get("typing", 0.0)
    tl, tr = 7 * typing * math.sin(st.type_phase), 7 * typing * math.sin(st.type_phase + 1.9)
    # moving gestures: "clap" parts and meets the hands (about 2.5 times a second), "pump" bounces both fists
    clap = p.get("clap", 0.0) * 18 * (0.5 + 0.5 * math.sin(st.type_phase * 0.8))
    pump = p.get("pump", 0.0) * 16 * math.sin(st.type_phase * 0.6)
    tl, tr = tl + pump, tr + pump
    hx, hy = st.nod * 0.6, 8 + st.nod
    tilt = p.get("tilt", 0) + st.head_tilt

    def head_space():
        ctx.translate(hx, hy)
        ctx.rotate(math.radians(tilt))
        ctx.scale(HEAD, HEAD)

    # hair behind the body, far arm, torso, neck, head, near arm
    if d.hair in ("long", "ponytail", "bun"):
        ctx.save()
        head_space()
        ctx.rotate(math.radians(-st.head_tilt * 0.6))  # long hair lags a little behind the head
        _hair_back(ctx, d)
        ctx.restore()
    _arm(ctx, d, 1, sw * 0.88, sy, p["rx"] + clap, p["ry"] + tr, shade(sleeve, 0.86))
    _torso(ctx, d, 1)
    nw = 13 if d.feminine else 16
    ctx.move_to(-nw, 46)
    ctx.line_to(-nw - 1, 96)
    ctx.curve_to(-nw * 0.5, 104, nw * 0.5, 104, nw + 1, 96)
    ctx.line_to(nw, 46)
    ctx.close_path()
    _fill_stroke(ctx, shade(d.skin, 0.9), LW * 0.8)
    ctx.rectangle(-nw + 2, 46, 2 * nw - 4, 26 + max(0.0, st.nod))  # the chin's shadow on the neck
    ctx.set_source_rgba(*shade(d.skin, 0.72), 0.8)
    ctx.fill()
    ctx.save()
    head_space()
    _head(ctx, d, st)
    ctx.restore()
    prop = "phone" if p.get("phone", 0) > 0.5 else st.prop
    if p.get("paper", 0) > 0.05:
        _paper(ctx, p["paper"])
    _arm(ctx, d, -1, -sw * 0.88, sy, -(p["lx"] + clap), p["ly"] + tl, sleeve, prop, thumb=p.get("thumb", 0) > 0.5)
    ctx.restore()
