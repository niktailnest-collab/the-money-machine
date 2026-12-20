"""The workshop's toolbox: small helpers any feature file may use (it has no DESCRIBE, so it is not a feature).

    from engine.extras import kit as K      (inside your functions, like every engine import)

Timing:   K.seg(u, a, b) eased 0..1 progress of u between a and b; K.lin(u, a, b) the same, straight;
          K.ease(x), K.pop(x) (overshoot entrance), K.back(x) (springs past 1 and settles), K.clamp(x)
Show:     K.items(show, n) the show's items (or "a | b" in value); K.label(show); K.value(show);
          K.number(text) first number in a text ("$1.2k" -> 1200.0); K.price(item) -> (name, "$45")
Shapes:   K.rrect(ctx, x, y, w, h, r); K.ellipse(ctx, cx, cy, rx, ry); K.fill_stroke(ctx, rgb, lw=6) (flat fill +
          the films' dark outline); K.shadow(ctx, x, y, w, h, r) (soft drop shadow under a card); K.star(ctx, x, y,
          r, inner=0.45, n=5, rot=0); K.sparkle(ctx, x, y, r, rgb, a=1); K.arrow(ctx, x0, y0, x1, y1, rgb, w=12)
Objects:  K.coin(ctx, x, y, r); K.bill(ctx, x, y, w, rot=0); K.phone(ctx, x, y, w) -> screen (x, y, w, h)
Text:     K.text(ctx, s, x, y, size, rgb, align="center"|"left"|"right", stroke=0, bold=True) (y = baseline);
          K.fit(ctx, s, size, max_w) -> size; K.wrap(ctx, s, size, max_w) -> lines
Frame:    K.snapshot(ctx) -> a copy of everything drawn so far; K.repaint(ctx, snap, fw, fh, zoom=1, dx=0, dy=0,
          rot=0) paints it back moved (effects that zoom or shake the picture)
Sound:    K.fade(a, sr, fade_in=0.005, fade_out=0.03) (no clicks); K.norm(a, peak=0.5); K.tone(sr, secs, hz) (a
          sine, hz may be an array for glides); K.noise(rng, n, smooth=0) (white, or smoothed by a running mean)
Colours:  K.INK K.GOLD K.TEAL K.RED K.GREEN K.PAPER K.NAVY K.WHITE K.GREY K.PURPLE K.ORANGE K.SKY; K.PALETTE
"""
import math
import re

INK = (0.08, 0.06, 0.10)
GOLD = (0.99, 0.72, 0.16)
TEAL = (0.16, 0.72, 0.70)
RED = (0.92, 0.33, 0.32)
GREEN = (0.30, 0.78, 0.45)
PAPER = (0.98, 0.97, 0.94)
NAVY = (0.10, 0.13, 0.24)
WHITE = (1.0, 1.0, 1.0)
GREY = (0.72, 0.74, 0.80)
PURPLE = (0.55, 0.42, 0.86)
ORANGE = (0.98, 0.55, 0.22)
SKY = (0.45, 0.72, 0.98)
MONEY = (0.40, 0.72, 0.42)
PALETTE = (TEAL, GOLD, RED, GREEN, PURPLE, ORANGE, SKY)


# ------------------------------------------------------------------ timing
def clamp(x, a=0.0, b=1.0):
    return min(b, max(a, x))


def ease(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def lin(u, a, b):
    return clamp((u - a) / max(1e-6, b - a))


def seg(u, a, b):
    return ease(lin(u, a, b))


def pop(x):
    x = clamp(x)
    return 1 + 0.12 * math.sin(x * math.pi) * (1 - x) if x < 1 else 1.0


def back(x):
    """0 -> 1 with a springy overshoot (for things that land)."""
    x = clamp(x)
    c = 1.9
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


# ------------------------------------------------------------------ the show's words
def items(show, n=4, size=40):
    it = show.get("items")
    if isinstance(it, list):
        return [str(x).strip()[:size] for x in it if str(x).strip()][:n]
    return [x.strip()[:size] for x in re.split(r"[|;]", str(show.get("value") or "")) if x.strip()][:n]


def label(show, n=50):
    return str(show.get("label") or "").strip()[:n]


def value(show, n=40):
    return str(show.get("value") or "").strip()[:n]


def number(s):
    """The first number in a text, with k/M/B understood: '$1.2k' -> 1200.0; None when there is none."""
    m = re.search(r"(-?\d[\d,]*\.?\d*)\s*([kKmMbB])?\b", str(s or ""))
    if not m:
        return None
    v = float(m.group(1).replace(",", ""))
    return v * {"k": 1e3, "m": 1e6, "b": 1e9}.get((m.group(2) or "").lower(), 1)


def price(item):
    """'Hosting $20' -> ('Hosting', '$20'); 'Coffee' -> ('Coffee', '')."""
    m = re.search(r"([$€£¥]?\s?-?\d[\d,]*\.?\d*\s?[kKmM%]?)\s*$", item)
    if not m:
        return item.strip(), ""
    return item[:m.start()].strip(" :-="), m.group(1).strip()


# ------------------------------------------------------------------ shapes
def rrect(ctx, x, y, w, h, r):
    from engine import puppet as P
    P._rrect(ctx, x, y, w, h, max(0.1, min(r, w / 2, h / 2)))


def ellipse(ctx, cx, cy, rx, ry):
    from engine import puppet as P
    P._ellipse(ctx, cx, cy, max(0.1, rx), max(0.1, ry))


def fill_stroke(ctx, rgb, lw=6):
    from engine import puppet as P
    P._fill_stroke(ctx, rgb, lw)


def shadow(ctx, x, y, w, h, r=20, a=0.25):
    rrect(ctx, x + 10, y + 12, w, h, r)
    ctx.set_source_rgba(0, 0, 0, a)
    ctx.fill()


def star(ctx, x, y, r, inner=0.45, n=5, rot=0.0):
    for i in range(2 * n):
        a = rot - math.pi / 2 + i * math.pi / n
        rr = r if i % 2 == 0 else r * inner
        (ctx.move_to if i == 0 else ctx.line_to)(x + math.cos(a) * rr, y + math.sin(a) * rr)
    ctx.close_path()


def sparkle(ctx, x, y, r, rgb=GOLD, a=1.0):
    """A four-pointed twinkle (curved sides), filled."""
    if r <= 0 or a <= 0:
        return
    pts = ((0, -1), (1, 0), (0, 1), (-1, 0))
    ctx.move_to(x, y - r)
    for i in range(4):
        p0, p1 = pts[i], pts[(i + 1) % 4]
        cx, cy = x + 0.12 * r * (p0[0] + p1[0]), y + 0.12 * r * (p0[1] + p1[1])
        ctx.curve_to(cx, cy, cx, cy, x + p1[0] * r, y + p1[1] * r)
    ctx.close_path()
    ctx.set_source_rgba(*rgb, a)
    ctx.fill()


def arrow(ctx, x0, y0, x1, y1, rgb=INK, w=12, head=34):
    ang = math.atan2(y1 - y0, x1 - x0)
    bx, by = x1 - math.cos(ang) * head * 0.8, y1 - math.sin(ang) * head * 0.8
    ctx.move_to(x0, y0)
    ctx.line_to(bx, by)
    ctx.set_source_rgb(*rgb)
    ctx.set_line_width(w)
    ctx.set_line_cap(1)
    ctx.stroke()
    ctx.move_to(x1, y1)
    ctx.line_to(x1 - math.cos(ang - 0.5) * head, y1 - math.sin(ang - 0.5) * head)
    ctx.line_to(x1 - math.cos(ang + 0.5) * head, y1 - math.sin(ang + 0.5) * head)
    ctx.close_path()
    ctx.fill()


# ------------------------------------------------------------------ objects
def coin(ctx, x, y, r, rgb=GOLD):
    ellipse(ctx, x, y, r, r)
    fill_stroke(ctx, rgb, max(2, r * 0.1))
    ellipse(ctx, x, y, r * 0.72, r * 0.72)
    ctx.set_source_rgba(1, 1, 1, 0.35)
    ctx.set_line_width(max(1.5, r * 0.07))
    ctx.stroke()
    text(ctx, "$", x, y + r * 0.36, r * 1.05, (0.62, 0.42, 0.05))


def bill(ctx, x, y, w, rot=0.0, rgb=MONEY):
    """A generic green banknote centred on (x, y), w wide (no real currency's design)."""
    h = w * 0.48
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    rrect(ctx, -w / 2, -h / 2, w, h, w * 0.05)
    fill_stroke(ctx, rgb, max(2, w * 0.025))
    rrect(ctx, -w / 2 + w * 0.07, -h / 2 + w * 0.07, w - w * 0.14, h - w * 0.14, w * 0.03)
    ctx.set_source_rgba(1, 1, 1, 0.45)
    ctx.set_line_width(max(1, w * 0.012))
    ctx.stroke()
    ellipse(ctx, 0, 0, h * 0.30, h * 0.30)
    ctx.set_source_rgba(1, 1, 1, 0.30)
    ctx.fill()
    text(ctx, "$", 0, h * 0.17, h * 0.5, (1, 1, 1))
    ctx.restore()


def phone(ctx, x, y, w, rgb=(0.12, 0.13, 0.17), screen=(0.93, 0.95, 0.99)):
    """A generic phone (no real brand) with its top left at (x, y); returns the screen (x, y, w, h)."""
    h = w * 2.0
    shadow(ctx, x, y, w, h, w * 0.14)
    rrect(ctx, x, y, w, h, w * 0.14)
    fill_stroke(ctx, rgb, max(3, w * 0.018))
    m = w * 0.05
    rrect(ctx, x + m, y + m, w - 2 * m, h - 2 * m, w * 0.10)
    ctx.set_source_rgb(*screen)
    ctx.fill()
    rrect(ctx, x + w * 0.38, y + m * 1.6, w * 0.24, w * 0.045, w * 0.022)  # the camera notch
    ctx.set_source_rgb(*rgb)
    ctx.fill()
    return x + m, y + m, w - 2 * m, h - 2 * m


# ------------------------------------------------------------------ text
def text(ctx, s, x, y, size, rgb=INK, align="center", stroke=0.0, bold=True):
    from engine import shows as SH
    return SH.text(ctx, str(s), x, y, size, rgb, align=align, bold=bold, stroke=stroke)


def fit(ctx, s, size, max_w):
    from engine import shows as SH
    return SH.fit(ctx, str(s), size, max_w)


def wrap(ctx, s, size, max_w):
    from engine import stage as S
    return S.wrap(ctx, str(s), size, max_w)


# ------------------------------------------------------------------ the frame (for effects)
def snapshot(ctx):
    """A copy of everything drawn on this frame so far (so an effect can zoom, shake or tilt it)."""
    import cairocffi as cairo
    tgt = ctx.get_group_target()
    tgt.flush()
    try:
        w, h = tgt.get_width(), tgt.get_height()
    except Exception:
        return None
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(s)
    c.set_source_surface(tgt, 0, 0)
    c.paint()
    s.flush()
    return s


def repaint(ctx, snap, fw, fh, zoom=1.0, dx=0.0, dy=0.0, rot=0.0):
    """Paints a snapshot back over the frame, zoomed about the centre, moved and turned (edges never show black:
    the picture's edge pixels are stretched)."""
    import cairocffi as cairo
    if snap is None:
        return
    ctx.save()
    ctx.translate(fw / 2 + dx, fh / 2 + dy)
    ctx.rotate(rot)
    ctx.scale(zoom * fw / snap.get_width(), zoom * fh / snap.get_height())
    ctx.translate(-snap.get_width() / 2, -snap.get_height() / 2)
    ctx.set_source_surface(snap, 0, 0)
    ctx.get_source().set_extend(cairo.EXTEND_PAD)
    ctx.get_source().set_filter(cairo.FILTER_BILINEAR)
    ctx.paint()
    ctx.restore()


# ------------------------------------------------------------------ sound (for SOUND features)
def fade(a, sr, fade_in=0.005, fade_out=0.03):
    """The sound with short fades at both ends (no clicks)."""
    import numpy as np
    a = np.asarray(a, dtype=np.float32).copy()
    i, o = max(1, int(sr * fade_in)), max(1, int(sr * fade_out))
    a[:i] *= np.linspace(0, 1, min(i, a.size))[:a[:i].size]
    a[-o:] *= np.linspace(1, 0, min(o, a.size))[-a[-o:].size:]
    return a


def norm(a, peak=0.5):
    import numpy as np
    a = np.asarray(a, dtype=np.float32)
    m = float(np.abs(a).max()) if a.size else 0.0
    return a * (peak / m) if m > 1e-9 else a


def tone(sr, secs, hz):
    """A sine of secs seconds; hz is a number or an array (one value a sample) for glides."""
    import numpy as np
    n = int(sr * secs)
    f = np.broadcast_to(np.asarray(hz, dtype=np.float64), (n,))
    return np.sin(2 * np.pi * np.cumsum(f) / sr).astype(np.float32)


def noise(rng, n, smooth=0):
    """White noise, or softer (smoothed by a running mean of `smooth` samples)."""
    import numpy as np
    x = rng.normal(0, 1, n).astype(np.float32)
    if smooth > 1:
        x = np.convolve(x, np.ones(int(smooth), np.float32) / smooth, mode="same")
    return x
