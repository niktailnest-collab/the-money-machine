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

OUTLINE = (0.13, 0.10, 0.13)
LW = 5.0  # outline width in units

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


def _fill_stroke(ctx, fill, lw=LW):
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
    prop: str = ""          # "phone" | "" ; drawn in the near (left) hand
    walk: object = None     # walking phase in radians, None = standing
    legs: bool = True       # False when a desk or the frame hides them
    type_phase: float = 0.0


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


def _arm(ctx, d, side, sx, sy, tx, ty, sleeve, prop="", thumb=False):
    up, fo = 82 * d.height, 80 * d.height
    ex, ey, hx, hy = _ik(sx, sy, tx, ty, up, fo, side)
    _limb(ctx, [(sx, sy), (ex, ey)], sleeve, 30)
    _limb(ctx, [(ex, ey), (hx, hy)], d.skin if d.top == "tshirt" else sleeve, 25)
    if d.top == "tshirt":  # short sleeve edge
        mx, my = (sx + ex) / 2, (sy + ey) / 2
        ang = math.atan2(ey - sy, ex - sx) + math.pi / 2
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(LW * 0.8)
        ctx.move_to(mx - math.cos(ang) * 17, my - math.sin(ang) * 17)
        ctx.line_to(mx + math.cos(ang) * 17, my + math.sin(ang) * 17)
        ctx.stroke()
    if prop == "phone":
        ctx.save()
        ctx.translate(hx, hy - 8)
        _rrect(ctx, -17, -44, 34, 62, 7)
        _fill_stroke(ctx, (0.12, 0.13, 0.17), LW * 0.8)
        _rrect(ctx, -12, -38, 24, 48, 3)
        ctx.set_source_rgb(0.45, 0.75, 1.0)
        ctx.fill()
        ctx.restore()
    if thumb:  # a thumb up above the fist
        _rrect(ctx, hx - 7, hy - 40, 14, 30, 7)
        _fill_stroke(ctx, d.skin, LW * 0.8)
    _ellipse(ctx, hx, hy, 18, 16)
    _fill_stroke(ctx, d.skin, LW * 0.9)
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
    """Hips at y=300. walk: phase in radians (None = standing)."""
    w = 40 * d.width
    sw = 0.0 if walk is None else math.sin(walk)
    for side, ph in ((-1, sw), (1, -sw)):
        hx, hy = side * w, 298
        fx, fy = hx + ph * 38, 465 - max(0.0, -ph if side < 0 else ph) * 0
        lift = 0.0 if walk is None else max(0.0, math.sin(walk + (0 if side < 0 else math.pi))) * 16
        kx, ky = (hx + fx) / 2 + abs(ph) * 6, 385 - lift * 0.5
        _limb(ctx, [(hx, hy), (kx, ky), (fx, fy - lift)], d.pants, 38)
        _ellipse(ctx, fx + 12, fy - lift + 10, 30, 14)
        _fill_stroke(ctx, d.shoes, LW * 0.9)


def _torso(ctx, d, k):
    w = 78 * d.width
    top, bot = 95, 300
    ctx.move_to(-w * 0.95, top + 18)
    ctx.curve_to(-w, top - 4, -w * 0.4, top - 10, 0, top - 10)
    ctx.curve_to(w * 0.4, top - 10, w, top - 4, w * 0.95, top + 18)
    ctx.line_to(w * (0.86 if d.feminine else 0.9), bot)
    ctx.line_to(-w * (0.86 if d.feminine else 0.9), bot)
    ctx.close_path()
    _fill_stroke(ctx, d.top_color)
    # cel shadow on the far side
    ctx.save()
    ctx.move_to(w * 0.35, top - 8)
    ctx.curve_to(w * 0.8, top, w, top + 10, w * 0.95, top + 18)
    ctx.line_to(w * 0.9, bot)
    ctx.line_to(w * 0.45, bot)
    ctx.close_path()
    ctx.set_source_rgba(*shade(d.top_color, 0.72), 0.85)
    ctx.fill()
    ctx.restore()
    ctx.set_source_rgb(*OUTLINE)
    ctx.set_line_width(LW * 0.7)
    if d.top == "hoodie":
        ctx.move_to(-w * 0.55, top - 6)
        ctx.curve_to(-w * 0.4, top + 30, w * 0.4, top + 30, w * 0.55, top - 6)
        ctx.stroke()
        for sx in (-12, 12):
            ctx.move_to(sx, top + 22)
            ctx.line_to(sx * 1.2, top + 70)
            ctx.stroke()
        _rrect(ctx, -w * 0.55, top + 130, w * 1.1, 55, 14)
        ctx.stroke()
    elif d.top == "shirt" or d.top == "blazer":
        ctx.move_to(-28, top - 8)
        ctx.line_to(0, top + 34)
        ctx.line_to(28, top - 8)
        ctx.stroke()
        ctx.move_to(0, top + 34)
        ctx.line_to(0, bot)
        ctx.stroke()
        for y in (top + 70, top + 110, top + 150):
            _ellipse(ctx, 6, y, 3, 3)
            ctx.fill()
        if d.top == "blazer":
            ctx.set_source_rgb(*d.accent)
            ctx.move_to(-20, top - 4)
            ctx.line_to(0, top + 34)
            ctx.line_to(20, top - 4)
            ctx.close_path()
            ctx.fill()
    else:  # tshirt collar
        ctx.move_to(-24, top - 9)
        ctx.curve_to(-18, top + 14, 18, top + 14, 24, top - 9)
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
    else:  # short
        ctx.curve_to(-56, -54, -26, -70, 2, -68)
        ctx.curve_to(34, -68, 56, -50, 50, -4)
        ctx.curve_to(36, -30, 10, -36, -8, -34)
        ctx.curve_to(-26, -32, -42, -22, -50, -2)
    ctx.close_path()
    _fill_stroke(ctx, c)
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


def _head(ctx, d, st):
    brow, bh, curve, squint = EMOTIONS.get(st.emotion, EMOTIONS["neutral"])
    _hair_back(ctx, d)
    # ears
    for sx in (-1, 1):
        _ellipse(ctx, sx * 47, 4, 9, 13)
        _fill_stroke(ctx, d.skin, LW * 0.8)
    # face
    ctx.move_to(-46, -24)
    ctx.curve_to(-48, 20, -34, 52, 0, 58)
    ctx.curve_to(34, 52, 48, 20, 46, -24)
    ctx.curve_to(40, -62, -40, -62, -46, -24)
    ctx.close_path()
    _fill_stroke(ctx, d.skin)
    ctx.save()  # cel shadow under the hair line and on the far cheek
    ctx.move_to(20, -40)
    ctx.curve_to(46, -30, 48, 20, 34, 44)
    ctx.curve_to(40, 10, 38, -20, 20, -40)
    ctx.set_source_rgba(*shade(d.skin, 0.82), 0.9)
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
        ctx.set_line_width(LW * 0.6)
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
        # brows
        ctx.set_source_rgb(*shade(d.hair_color, 0.8))
        ctx.set_line_width(5)
        ctx.set_line_cap(1)
        bx, by = cx, ey - 20 - bh
        inner = -sx  # the inner end of each brow points to the nose
        ctx.move_to(bx + inner * 10, by - math.tan(math.radians(brow)) * 10)
        ctx.line_to(bx - inner * 10, by)
        ctx.stroke()
    if d.glasses:
        ctx.set_source_rgb(0.10, 0.09, 0.12)
        ctx.set_line_width(3.5)
        for sx in (-1, 1):
            _rrect(ctx, sx * 19 - 16, ey - 13, 32, 26, 9)
            ctx.stroke()
        ctx.move_to(-3, ey - 3)
        ctx.line_to(3, ey - 3)
        ctx.stroke()
    # nose
    ctx.set_source_rgb(*shade(d.skin, 0.7))
    ctx.set_line_width(3)
    ctx.move_to(2, 10)
    ctx.curve_to(6, 18, 4, 20, -2, 20)
    ctx.stroke()
    _mouth(ctx, d, st, curve)
    _hair_front(ctx, d)


HEAD = 1.22  # head scale: big, readable faces


def draw(ctx, d, x, y, scale, t, st):
    """The character with its face centre at (x, y); its feet are about 470 * scale lower."""
    p = st.pose
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(scale * st.facing, scale)
    ctx.set_line_join(1)
    if st.legs:
        _legs(ctx, d, st.walk)
    ctx.translate(0, 300)
    ctx.rotate(math.radians(p.get("lean", 0)) * 0.5)
    ctx.translate(0, -300)
    br = 1 + 0.012 * math.sin(st.breath)
    ctx.translate(0, 300)
    ctx.scale(1, br)
    ctx.translate(0, -300)
    sleeve = shade(d.top_color, 0.92)
    sy = 112
    sw = 70 * d.width
    typing = p.get("typing", 0.0)
    tl, tr = 7 * typing * math.sin(st.type_phase), 7 * typing * math.sin(st.type_phase + 1.9)
    # far arm (+x side), torso, head, near arm (-x side)
    _arm(ctx, d, 1, sw * 0.88, sy, p["rx"], p["ry"] + tr, shade(sleeve, 0.86))
    _torso(ctx, d, 1)
    ctx.rectangle(-15, 50, 30, 52)
    _fill_stroke(ctx, shade(d.skin, 0.88), LW * 0.8)
    ctx.save()
    ctx.translate(st.nod * 0.6, 8 + st.nod)
    ctx.rotate(math.radians(p.get("tilt", 0)))
    ctx.scale(HEAD, HEAD)
    _head(ctx, d, st)
    ctx.restore()
    prop = "phone" if p.get("phone", 0) > 0.5 else st.prop
    if p.get("paper", 0) > 0.05:
        _paper(ctx, p["paper"])
    _arm(ctx, d, -1, -sw * 0.88, sy, -p["lx"], p["ly"] + tl, sleeve, prop, thumb=p.get("thumb", 0) > 0.5)
    ctx.restore()
