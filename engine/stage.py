"""Stage: puts cut-out characters (engine/puppet.py) on painted empty sets, with props, a moving camera, lip sync,
blinks, gestures and captions that always say who is talking.

A scene is plain data (the screenwriter will write it; the sample writes it by hand):

    {"set": "apartment", "lines": ["A03", "A04"], "cam": [[0, 1.0, 0.5, 0.55], [1, 1.08, 0.45, 0.5]],
     "actors": {"tony": {"x": 0.62, "y": 0.80, "h": 0.62, "facing": -1, "desk": true,
                          "poses": {"A03": "type", "A04": ["explain", "point"]}, "moods": {"A04": "proud"}},
                 "leo": {...}}}

x, y: the actor's feet (or seat line) as a fraction of the frame; h: standing height as a fraction of frame height.
cam keys: [time fraction of the scene, zoom, centre x, centre y]; eased between keys.
"""
import math
import random

import cairocffi as cairo
import numpy as np

from engine import puppet as P

W, H = 1920, 1080
FONT = "Poppins"


# ------------------------------------------------------------------ props (same flat style as the characters)
def desk(ctx, x, y, w, col=(0.55, 0.38, 0.25)):
    """A desk whose top edge is at y, centred on x (pixels): a wooden top with a lit front edge, a front panel in
    the shadow of the top, a drawer pedestal on one side and legs down to the floor (below the frame)."""
    t = w * 0.05
    lw = max(2.5, w * 0.006)
    ctx.save()
    ctx.set_line_join(1)
    x0, x1 = x - w / 2, x + w / 2
    # body: front panel set back from the top's edge, darker, with an ambient shadow under the top
    px0, px1 = x0 + t * 0.6, x1 - t * 0.6
    ctx.rectangle(px0, y + t, px1 - px0, H)
    P._fill_stroke(ctx, P.shade(col, 0.74), lw)
    g = cairo.LinearGradient(0, y + t, 0, y + t + w * 0.16)
    g.add_color_stop_rgba(0, 0, 0, 0, 0.30)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.0)
    ctx.rectangle(px0 + lw / 2, y + t, px1 - px0 - lw, w * 0.16)
    ctx.set_source(g)
    ctx.fill()
    # a drawer pedestal on the right with two drawers and handles
    dx0 = px1 - w * 0.3
    ctx.set_source_rgb(*P.OUTLINE)
    ctx.set_line_width(lw * 0.8)
    ctx.move_to(dx0, y + t)
    ctx.line_to(dx0, y + H)
    ctx.stroke()
    for k in range(3):
        yy = y + t + w * (0.035 + 0.17 * k)
        P._rrect(ctx, dx0 + w * 0.025, yy, w * 0.25, w * 0.145, w * 0.012)
        P._fill_stroke(ctx, P.shade(col, 0.82), lw * 0.7)
        P._rrect(ctx, dx0 + w * 0.11, yy + w * 0.03, w * 0.08, w * 0.018, w * 0.009)
        P._fill_stroke(ctx, (0.80, 0.80, 0.82), lw * 0.5)
    # a leg on the left
    ctx.rectangle(px0, y + t, w * 0.05, H)
    P._fill_stroke(ctx, P.shade(col, 0.66), lw)
    # the top: a slab with a lighter front edge and a soft highlight along it
    P._rrect(ctx, x0, y - t * 0.15, w, t * 1.15, t * 0.25)
    P._fill_stroke(ctx, P.shade(col, 1.08), lw)
    ctx.rectangle(x0 + lw, y + t * 0.45, w - 2 * lw, t * 0.4)
    ctx.set_source_rgba(*P.shade(col, 0.86), 1)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.28)
    ctx.set_line_width(max(1.5, t * 0.12))
    ctx.move_to(x0 + t * 0.5, y + t * 0.12)
    ctx.line_to(x1 - t * 0.5, y + t * 0.12)
    ctx.stroke()
    ctx.restore()


def chair(ctx, x, y, w, col=(0.22, 0.23, 0.27)):
    """An office chair's back seen behind a seated actor; y = the desk top, w = the back's width (pixels)."""
    ctx.save()
    h = w * 0.95
    P._rrect(ctx, x - w / 2, y - h, w, h + 10, w * 0.22)
    P._fill_stroke(ctx, col, max(2.5, w * 0.025))
    P._rrect(ctx, x - w * 0.36, y - h + w * 0.14, w * 0.72, h * 0.62, w * 0.16)
    ctx.set_source_rgba(1, 1, 1, 0.07)
    ctx.fill()
    ctx.restore()


def soft_shadow(ctx, x, y, rx, ry, alpha=0.32):
    """A soft contact shadow on the floor (a radial falloff, no hard edge)."""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(rx, ry)
    g = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
    g.add_color_stop_rgba(0, 0, 0, 0, alpha)
    g.add_color_stop_rgba(0.55, 0, 0, 0, alpha * 0.7)
    g.add_color_stop_rgba(1, 0, 0, 0, 0)
    ctx.set_source(g)
    ctx.arc(0, 0, 1, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()


def laptop(ctx, x, y, w, t, screen="chart", facing=1, glow=1.0):
    """An open laptop standing on a desk top at y, seen from behind-ish (screen faces the actor at `facing`)."""
    h = w * 0.62
    if glow > 0:
        soft_shadow(ctx, x, y, w * 0.62, w * 0.05, 0.35)
    ctx.save()
    ctx.translate(x, y)
    # base
    ctx.move_to(-w * 0.55, 0)
    ctx.line_to(w * 0.55, 0)
    ctx.line_to(w * 0.48, -w * 0.05)
    ctx.line_to(-w * 0.48, -w * 0.05)
    ctx.close_path()
    P._fill_stroke(ctx, (0.62, 0.64, 0.68), 4)
    # lid, tilted away from the viewer: we see its screen (a 3/4 view toward camera)
    ctx.save()
    ctx.translate(0, -w * 0.05)
    P._rrect(ctx, -w / 2, -h, w, h, 10)
    P._fill_stroke(ctx, (0.18, 0.19, 0.23), 4)
    sx, sy, sw, sh = -w / 2 + 10, -h + 10, w - 20, h - 20
    ctx.rectangle(sx, sy, sw, sh)
    ctx.set_source_rgb(0.97, 0.97, 0.99)
    ctx.fill()
    if screen == "chart":  # a generic sales chart that keeps climbing (no real product's interface)
        ctx.set_source_rgb(0.85, 0.87, 0.92)
        ctx.rectangle(sx, sy, sw, sh * 0.13)
        ctx.fill()
        n = 24
        grow = min(1.0, 0.35 + t * 0.14)
        pts = []
        rnd = random.Random(7)
        v = 0.1
        for i in range(n):
            v += rnd.uniform(0.0, 0.08) + i * 0.002
            pts.append((sx + sw * 0.06 + sw * 0.88 * i / (n - 1), sy + sh * 0.92 - sh * 0.62 * min(1, v) * grow))
        ctx.move_to(pts[0][0], sy + sh * 0.92)
        for p in pts:
            ctx.line_to(*p)
        ctx.line_to(pts[-1][0], sy + sh * 0.92)
        ctx.close_path()
        ctx.set_source_rgba(0.35, 0.75, 0.45, 0.25)
        ctx.fill()
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.set_source_rgb(0.20, 0.62, 0.35)
        ctx.set_line_width(4)
        ctx.stroke()
    elif screen == "code":
        rnd = random.Random(3)
        for i in range(9):
            ctx.set_source_rgb(*rnd.choice([(0.35, 0.45, 0.85), (0.85, 0.45, 0.3), (0.3, 0.6, 0.4), (0.4, 0.4, 0.45)]))
            ctx.rectangle(sx + 14 + rnd.randint(0, 3) * 18, sy + 16 + i * sh * 0.1, sw * rnd.uniform(0.25, 0.7), 6)
            ctx.fill()
    else:  # blank: a soft lit screen
        g = cairo.LinearGradient(sx, sy, sx + sw, sy + sh)
        g.add_color_stop_rgb(0, 0.80, 0.88, 1.0)
        g.add_color_stop_rgb(1, 0.62, 0.72, 0.92)
        ctx.rectangle(sx, sy, sw, sh)
        ctx.set_source(g)
        ctx.fill()
    ctx.restore()
    ctx.restore()
    if glow > 0:  # screen light on the actor
        g = cairo.RadialGradient(x, y - h * 0.6, 10, x, y - h * 0.6, w * 1.4)
        g.add_color_stop_rgba(0, 0.6, 0.8, 1.0, 0.10 * glow)
        g.add_color_stop_rgba(1, 0.6, 0.8, 1.0, 0)
        ctx.set_source(g)
        ctx.paint()


def mug(ctx, x, y, s, col=(0.85, 0.3, 0.3)):
    P._rrect(ctx, x - s / 2, y - s, s, s, s * 0.12)
    P._fill_stroke(ctx, col, 3.5)
    ctx.arc(x + s / 2, y - s / 2, s * 0.25, -math.pi / 2, math.pi / 2)
    ctx.set_source_rgb(*P.OUTLINE)
    ctx.set_line_width(5)
    ctx.stroke()


def _text(ctx, s, x, y, size, col, bold=False, align="left"):
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    xb, yb, tw, th, xa, ya = ctx.text_extents(s)
    if align == "center":
        x -= tw / 2 + xb
    ctx.move_to(x, y)
    ctx.set_source_rgb(*col)
    ctx.show_text(s)
    return tw


def wrap(ctx, s, size, max_w):
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    lines, cur = [], ""
    for w in s.split():
        nxt = (cur + " " + w).strip()
        if ctx.text_extents(nxt)[4] > max_w and cur:
            lines.append(cur)
            cur = w
        else:
            cur = nxt
    if cur:
        lines.append(cur)
    return lines


def caption(ctx, who, colour, text, k_in=1.0):
    """Bottom caption with the speaker's name in their colour (narrator: no name)."""
    size = 40
    lines = wrap(ctx, text, size, W * 0.72)[-2:]
    bh = 30 + len(lines) * size * 1.25 + (52 if who else 0)
    y0 = H - 38 - bh
    ctx.save()
    ctx.push_group()
    P._rrect(ctx, W * 0.11, y0, W * 0.78, bh, 22)
    ctx.set_source_rgba(0.07, 0.07, 0.1, 0.72)
    ctx.fill()
    y = y0 + 20
    if who:
        P._rrect(ctx, W * 0.11 + 26, y, 26 + len(who) * 22, 42, 12)
        ctx.set_source_rgb(*colour)
        ctx.fill()
        _text(ctx, who.upper(), W * 0.11 + 39, y + 31, 28, (1, 1, 1), bold=True)
        y += 52
    for ln in lines:
        y += size * 1.12
        _text(ctx, ln, W / 2, y, size, (1, 1, 1), bold=True, align="center")
    ctx.pop_group_to_source()
    ctx.paint_with_alpha(k_in)
    ctx.restore()


# ------------------------------------------------------------------ animation helpers
def mouth_at(cues, t):
    for c in cues:
        if c["start"] <= t < c["end"]:
            return c["value"]
    return "X"


def blink_at(seed, t):
    rnd = random.Random(seed)
    s = rnd.uniform(0.3, 2.0)
    while s < t + 1:
        if s <= t < s + 0.16:
            return math.sin((t - s) / 0.16 * math.pi)
        s += rnd.uniform(2.2, 5.0)
    return 0.0


def envelope(wav_samples, sr, t, win=0.06):
    i0, i1 = int((t - win) * sr), int((t + win) * sr)
    seg = wav_samples[max(0, i0):max(0, i1)]
    return float(np.sqrt(np.mean(seg.astype(np.float32) ** 2))) if len(seg) else 0.0


def cam_at(keys, k):
    if k <= keys[0][0]:
        return keys[0][1:]
    for a, b in zip(keys, keys[1:]):
        if a[0] <= k <= b[0]:
            u = (k - a[0]) / max(1e-6, b[0] - a[0])
            return [P.ease(a[i], b[i], u) for i in (1, 2, 3)]
    return keys[-1][1:]


def pose_at(seq, t, dur, tr=0.45):
    """seq: list of pose names spread evenly over the line; eased changes between them."""
    if isinstance(seq, str):
        seq = [seq]
    n = len(seq)
    seg = dur / n
    i = min(n - 1, int(t / seg))
    cur = dict(P.POSES[seq[i]])
    prev = dict(P.POSES[seq[i - 1]]) if i > 0 else None
    if prev is not None:
        u = (t - i * seg) / tr
        if u < 1:
            return P.blend(prev, cur, u)
    return cur
