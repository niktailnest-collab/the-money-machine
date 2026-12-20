"""Explainer graphics drawn in code, in the films' flat style (owner, 19 Dec 2026: "they're just talking, talking,
talking - it feels boring to watch till the end"). The narration SHOWS what it says: a chart climbs, a counter
spins, a timeline moves, steps tick off, an icon acts out the sentence.

    draw(ctx, show, k, u, fw, fh)
        show: {"kind": ..., "value": "...", "label": "...", "items": [...]}  (see KINDS)
        k: entrance 0..1 (pops in), u: progress through its time on screen 0..1 (the inner animation)

Every value comes from the line it illustrates (the screenwriter checks numbers); app windows are generic
illustrations with made-up layouts, never a real product's screen or logo.
"""
import math
import re

from engine import puppet as P

INK = (0.08, 0.06, 0.10)
GOLD = (0.99, 0.72, 0.16)
TEAL = (0.16, 0.72, 0.70)
RED = (0.92, 0.33, 0.32)
GREEN = (0.30, 0.78, 0.45)
PAPER = (0.98, 0.97, 0.94)
NAVY = (0.10, 0.13, 0.24)
FONT = "Poppins"

ICONS = ("rocket", "coins", "fire", "bug", "idea", "clock", "storm", "trophy", "deal", "mail", "warning", "heart",
         "users", "laptop", "cash", "down")
KINDS = ("chart_up", "chart_down", "counter", "timeline", "versus", "steps", "app", "map", "icon")
SFX = {"chart_up": "whoosh", "chart_down": "boom", "counter": "chime", "timeline": "whoosh", "versus": "click",
       "steps": "click", "app": "click", "map": "whoosh", "icon": "ping"}


def ease(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def pop(x):
    """An entrance with a little overshoot."""
    x = min(1.0, max(0.0, x))
    return 1 + 0.12 * math.sin(x * math.pi) * (1 - x) if x < 1 else 1.0


def text(ctx, s, x, y, size, col, align="center", bold=True, stroke=0.0):
    import cairocffi as cairo
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    xb, yb, w, h, xa, ya = ctx.text_extents(s)
    x0 = x - (w / 2 + xb) if align == "center" else x - (w + xb) if align == "right" else x
    ctx.move_to(x0, y)
    ctx.text_path(s)
    if stroke:
        ctx.set_source_rgb(*INK)
        ctx.set_line_width(stroke)
        ctx.set_line_join(1)
        ctx.stroke_preserve()
    ctx.set_source_rgb(*col)
    ctx.fill()
    return w


def fit(ctx, s, size, max_w):
    import cairocffi as cairo
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    while size > 18:
        ctx.set_font_size(size)
        if ctx.text_extents(s)[2] <= max_w:
            break
        size *= 0.92
    return size


def card(ctx, x, y, w, h, col=PAPER, r=26):
    P._rrect(ctx, x + 10, y + 12, w, h, r)  # a soft drop shadow
    ctx.set_source_rgba(0, 0, 0, 0.25)
    ctx.fill()
    P._rrect(ctx, x, y, w, h, r)
    P._fill_stroke(ctx, col, 6)


def number_parts(value):
    """'$22,000' -> ('$', 22000.0, '', 0 decimals); '1.2M users' -> ('', 1.2, 'M users', 1)."""
    m = re.search(r"(-?\d[\d,]*\.?\d*)", value or "")
    if not m:
        return None
    raw = m.group(1)
    num = float(raw.replace(",", ""))
    dec = len(raw.split(".")[1]) if "." in raw else 0
    return value[:m.start()], num, value[m.end():], dec, "," in raw


def counting(value, u):
    parts = number_parts(value)
    if not parts:
        return value
    pre, num, post, dec, comma = parts
    cur = num * ease(u * 1.15)
    s = f"{cur:,.{dec}f}" if comma or num >= 10000 else f"{cur:.{dec}f}"
    return f"{pre}{s}{post}"


# ------------------------------------------------------------------ the graphics (drawn in a 1600x900 box at 0,0)
def chart(ctx, show, u, up=True):
    card(ctx, 0, 0, 1600, 900)
    label = str(show.get("label") or "")[:48]
    if label:
        text(ctx, label, 70, 110, fit(ctx, label, 56, 1000), INK, align="left")
    x0, y0, x1, y1 = 120, 780, 1480, 230
    ctx.set_source_rgba(*INK, 0.15)
    ctx.set_line_width(3)
    for i in range(4):
        y = y0 - (y0 - y1) * i / 3
        ctx.move_to(x0, y)
        ctx.line_to(x1, y)
        ctx.stroke()
    n = 9
    shape = [0.08, 0.12, 0.10, 0.22, 0.30, 0.42, 0.55, 0.74, 1.0] if up else \
        [1.0, 0.94, 0.97, 0.80, 0.66, 0.58, 0.40, 0.30, 0.18]
    g = ease(u * 1.2)
    pts = [(x0 + (x1 - x0) * i / (n - 1), y0 - (y0 - y1) * v) for i, v in enumerate(shape)]
    m = max(1, int(1 + g * (n - 1) + 0.999))
    vis = pts[:m]
    if m < n and g < 1:  # the last segment grows smoothly
        f = g * (n - 1) - (m - 2)
        a, b = pts[m - 2], pts[m - 1]
        vis[-1] = (a[0] + (b[0] - a[0]) * min(1, f), a[1] + (b[1] - a[1]) * min(1, f))
    col = GREEN if up else RED
    ctx.move_to(vis[0][0], y0)
    for p in vis:
        ctx.line_to(*p)
    ctx.line_to(vis[-1][0], y0)
    ctx.close_path()
    ctx.set_source_rgba(*col, 0.22)
    ctx.fill()
    ctx.move_to(*vis[0])
    for p in vis[1:]:
        ctx.line_to(*p)
    ctx.set_source_rgb(*col)
    ctx.set_line_width(12)
    ctx.set_line_cap(1)
    ctx.set_line_join(1)
    ctx.stroke()
    P._ellipse(ctx, vis[-1][0], vis[-1][1], 20, 20)
    P._fill_stroke(ctx, col, 5)
    val = str(show.get("value") or "")
    if val:
        x = min(1300, vis[-1][0])
        text(ctx, counting(val, u), x, max(170, vis[-1][1] - 50), 96, col, align="center", stroke=10)


def counter(ctx, show, u):
    val = str(show.get("value") or "")
    s = counting(val, u)
    size = fit(ctx, s, 230, 1500)
    text(ctx, s, 800, 520, size, GOLD, stroke=18)
    label = str(show.get("label") or "")[:60]
    if label:
        text(ctx, label, 800, 680, fit(ctx, label, 64, 1300), (1, 1, 1), stroke=8)
    for i in range(10):  # coins/sparks flying out when it lands
        if u > 0.75:
            a = i / 10 * 2 * math.pi
            d = 380 + 260 * ease((u - 0.75) * 4)
            P._ellipse(ctx, 800 + math.cos(a) * d, 470 + math.sin(a) * d * 0.55, 16, 16)
            ctx.set_source_rgba(*GOLD, max(0.0, 1 - (u - 0.75) * 4))
            ctx.fill()


def items_of(show, n=4):
    it = show.get("items")
    if isinstance(it, list):
        return [str(x)[:40] for x in it if str(x).strip()][:n]
    return [x.strip()[:40] for x in re.split(r"[|;]", str(show.get("value") or "")) if x.strip()][:n]


def timeline(ctx, show, u):
    items = items_of(show, 5) or ["Then", "Now"]
    x0, x1, y = 160, 1440, 470
    ctx.set_source_rgb(1, 1, 1)
    ctx.set_line_width(14)
    ctx.set_line_cap(1)
    ctx.move_to(x0, y)
    ctx.line_to(x1, y)
    ctx.stroke()
    n = len(items)
    reach = ease(u * 1.1)
    ctx.set_source_rgb(*GOLD)
    ctx.move_to(x0, y)
    ctx.line_to(x0 + (x1 - x0) * reach, y)
    ctx.stroke()
    for i, it in enumerate(items):
        x = x0 + (x1 - x0) * (i / max(1, n - 1))
        on = reach >= i / max(1, n - 1) - 0.01
        P._ellipse(ctx, x, y, 34 if on else 24, 34 if on else 24)
        P._fill_stroke(ctx, GOLD if on else (0.75, 0.75, 0.8), 6)
        up = i % 2 == 0
        size = fit(ctx, it, 52, 1200 / n + 60)
        text(ctx, it, x, y - 80 if up else y + 120, size, (1, 1, 1) if on else (0.7, 0.7, 0.75), stroke=7)
    label = str(show.get("label") or "")[:50]
    if label:
        text(ctx, label, 800, 160, fit(ctx, label, 70, 1400), GOLD, stroke=9)


def versus(ctx, show, u):
    items = items_of(show, 2)
    left, right = (items + ["Before", "After"])[:2] if len(items) >= 2 else ("Before", "After")
    for i, (s, col) in enumerate(((left, (0.72, 0.74, 0.80)), (right, GOLD))):
        k = ease(u * 2 - i * 0.5)
        x = 80 + i * 820
        card(ctx, x, 200 + (1 - k) * 80, 700, 520, col)
        text(ctx, s, x + (320 if i == 0 else 380), 500 + (1 - k) * 80, fit(ctx, s, 84, 540), INK)  # (clear of the VS)
    P._ellipse(ctx, 800, 460, 90, 90)
    P._fill_stroke(ctx, RED, 7)
    text(ctx, "VS", 800, 492, 76, (1, 1, 1))
    label = str(show.get("label") or "")[:50]
    if label:
        text(ctx, label, 800, 130, fit(ctx, label, 66, 1400), (1, 1, 1), stroke=8)


def steps(ctx, show, u):
    items = items_of(show, 4) or [str(show.get("value") or "")[:40]]
    label = str(show.get("label") or "")[:50]
    card(ctx, 160, 60, 1280, 790)
    if label:
        text(ctx, label, 800, 160, fit(ctx, label, 64, 1150), INK)
    for i, it in enumerate(items):
        k = ease(u * (len(items) + 0.6) - i)
        if k <= 0:
            continue
        y = 270 + i * 140
        P._rrect(ctx, 240, y, 80, 80, 18)
        P._fill_stroke(ctx, TEAL if k >= 1 else (0.85, 0.87, 0.9), 5)
        if k >= 1:  # tick
            ctx.move_to(258, y + 42)
            ctx.line_to(276, y + 60)
            ctx.line_to(306, y + 22)
            ctx.set_source_rgb(1, 1, 1)
            ctx.set_line_width(10)
            ctx.set_line_cap(1)
            ctx.stroke()
        ctx.save()
        ctx.push_group()
        text(ctx, it, 360, y + 58, fit(ctx, it, 56, 1000), INK, align="left")
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(min(1.0, k))
        ctx.restore()


def app(ctx, show, u):
    """A generic made-up app window (an illustration, never a real product's screen)."""
    name = ""  # (never a product's name: a generic window must not pass for how a real app looks)
    card(ctx, 140, 50, 1320, 800, (0.95, 0.96, 0.99), r=30)
    P._rrect(ctx, 140, 50, 1320, 90, 30)
    ctx.set_source_rgb(*NAVY)
    ctx.fill()
    ctx.rectangle(140, 110, 1320, 30)
    ctx.fill()
    for i, c in enumerate((RED, GOLD, GREEN)):
        P._ellipse(ctx, 190 + i * 44, 95, 13, 13)
        ctx.set_source_rgb(*c)
        ctx.fill()
    if name:
        text(ctx, name, 800, 110, fit(ctx, name, 44, 700), (1, 1, 1))
    ctx.rectangle(140, 140, 260, 710)  # sidebar
    ctx.set_source_rgb(0.86, 0.89, 0.95)
    ctx.fill()
    for i in range(6):
        P._rrect(ctx, 175, 185 + i * 80, 190, 36, 10)
        ctx.set_source_rgb(*(TEAL if i == 1 else (0.75, 0.79, 0.88)))
        ctx.fill()
    # chat-like bubbles appearing one by one (an AI app, generic)
    for i in range(4):
        k = ease(u * 4.5 - i)
        if k <= 0:
            continue
        right = i % 2 == 0
        w = 520 - (i % 3) * 90
        x = 1400 - w if right else 450
        y = 190 + i * 150
        P._rrect(ctx, x, y + (1 - k) * 30, w, 110, 26)
        ctx.set_source_rgba(*(TEAL if right else (1, 1, 1)), k)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, 0.25 * k)
        ctx.set_line_width(3)
        ctx.stroke()
        for j in range(2):
            P._rrect(ctx, x + 30, y + 30 + j * 36 + (1 - k) * 30, w - 80 - j * 120, 18, 9)
            ctx.set_source_rgba(*((1, 1, 1) if right else (0.75, 0.78, 0.85)), k)
            ctx.fill()
    text(ctx, "illustration", 1430, 835, 24, (0.55, 0.57, 0.65), align="right", bold=False)


def map_(ctx, show, u):
    items = items_of(show, 2)
    a, b = (items + ["Here", "There"])[:2] if len(items) >= 2 else ("Here", "There")
    ctx.set_source_rgba(1, 1, 1, 0.08)  # a dotted "world"
    for gx in range(0, 1600, 46):
        for gy in range(120, 860, 46):
            if math.sin(gx * 0.004 + gy * 0.006) + math.cos(gx * 0.007 - gy * 0.003) > 0.35:
                ctx.arc(gx, gy, 7, 0, 2 * math.pi)
                ctx.fill()
    p1, p2 = (330, 560), (1270, 400)
    c = ((p1[0] + p2[0]) / 2, 120)
    g = ease(u * 1.3)
    ctx.set_source_rgb(*GOLD)
    ctx.set_line_width(10)
    ctx.set_dash([28, 20])
    steps_ = 40
    for i in range(int(steps_ * g) + 1):
        t = i / steps_
        x = (1 - t) ** 2 * p1[0] + 2 * (1 - t) * t * c[0] + t ** 2 * p2[0]
        y = (1 - t) ** 2 * p1[1] + 2 * (1 - t) * t * c[1] + t ** 2 * p2[1]
        (ctx.move_to if i == 0 else ctx.line_to)(x, y)
    ctx.stroke()
    ctx.set_dash([])
    for (x, y), s, on in ((p1, a, True), (p2, b, g >= 1)):
        pin(ctx, x, y, GOLD if on else (0.7, 0.7, 0.75))
        text(ctx, s, x, y + 110, fit(ctx, s, 60, 560), (1, 1, 1), stroke=8)
    label = str(show.get("label") or "")[:50]
    if label:
        text(ctx, label, 800, 820, fit(ctx, label, 56, 1400), GOLD, stroke=8)


def pin(ctx, x, y, col):
    ctx.move_to(x, y)
    ctx.curve_to(x - 60, y - 70, x - 50, y - 150, x, y - 150)
    ctx.curve_to(x + 50, y - 150, x + 60, y - 70, x, y)
    P._fill_stroke(ctx, col, 6)
    P._ellipse(ctx, x, y - 100, 20, 20)
    ctx.set_source_rgb(1, 1, 1)
    ctx.fill()


def icon(ctx, show, u):
    name = show.get("value") if show.get("value") in ICONS else show.get("icon") if show.get("icon") in ICONS \
        else "idea"
    t = u * 6
    ctx.save()
    ctx.translate(800, 430)
    if name == "rocket":
        ctx.translate(0, 200 - 420 * ease(u * 1.1))
        ctx.rotate(-0.12)
        for i in range(3):  # flame
            fl = 60 + 25 * math.sin(t * 9 + i)
            ctx.move_to(-30 + i * 30, 150)
            ctx.line_to(-15 + i * 30, 150 + fl)
            ctx.line_to(0 + i * 30, 150)
        ctx.set_source_rgb(*GOLD)
        ctx.fill()
        ctx.move_to(0, -220)
        ctx.curve_to(110, -120, 90, 60, 70, 150)
        ctx.line_to(-70, 150)
        ctx.curve_to(-90, 60, -110, -120, 0, -220)
        P._fill_stroke(ctx, (0.95, 0.95, 0.98), 8)
        P._ellipse(ctx, 0, -60, 42, 42)
        P._fill_stroke(ctx, TEAL, 7)
        for s in (-1, 1):
            ctx.move_to(s * 70, 60)
            ctx.line_to(s * 140, 170)
            ctx.line_to(s * 70, 150)
            P._fill_stroke(ctx, RED, 7)
    elif name in ("coins", "cash"):
        n = 1 + int(ease(u * 1.2) * 7)
        for i in range(n):
            y = 180 - i * 46
            P._ellipse(ctx, (i % 2) * 8, y, 170, 52)
            P._fill_stroke(ctx, GOLD, 7)
        if name == "cash":
            for i in range(3):
                ctx.save()
                ctx.translate(-260 + i * 260, -180 + 40 * math.sin(t + i))
                ctx.rotate(-0.2 + 0.2 * i)
                P._rrect(ctx, -110, -60, 220, 120, 12)
                P._fill_stroke(ctx, GREEN, 6)
                text(ctx, "$", 0, 28, 80, (1, 1, 1))
                ctx.restore()
    elif name == "fire":
        for i, (s, col) in enumerate(((1.0, RED), (0.72, GOLD), (0.42, (1, 0.95, 0.7)))):
            w = 1 + 0.06 * math.sin(t * 7 + i)
            ctx.save()
            ctx.scale(s * w, s)
            ctx.move_to(0, 230)
            ctx.curve_to(-230, 200, -170, -60, 0, -260)
            ctx.curve_to(30, -120, 170, -80, 150, 60)
            ctx.curve_to(210, 120, 140, 230, 0, 230)
            ctx.set_source_rgb(*col)
            ctx.fill_preserve()
            ctx.set_source_rgb(*INK)
            ctx.set_line_width(7 / s)
            ctx.stroke()
            ctx.restore()
    elif name == "bug":
        ctx.rotate(0.15 * math.sin(t * 3))
        for s in (-1, 1):
            for j in range(3):
                ctx.move_to(s * 60, -40 + j * 60)
                ctx.line_to(s * (170 + 15 * math.sin(t * 8 + j)), -90 + j * 80)
                ctx.set_source_rgb(*INK)
                ctx.set_line_width(14)
                ctx.set_line_cap(1)
                ctx.stroke()
        P._ellipse(ctx, 0, 30, 120, 160)
        P._fill_stroke(ctx, RED, 8)
        P._ellipse(ctx, 0, -150, 70, 60)
        P._fill_stroke(ctx, INK, 4)
        ctx.move_to(0, -120)
        ctx.line_to(0, 190)
        ctx.set_source_rgb(*INK)
        ctx.set_line_width(7)
        ctx.stroke()
    elif name == "idea":
        glow = 0.5 + 0.5 * math.sin(t * 4)
        for i in range(10):
            a = i / 10 * 2 * math.pi
            ctx.move_to(math.cos(a) * 240, -60 + math.sin(a) * 240)
            ctx.line_to(math.cos(a) * (290 + 30 * glow), -60 + math.sin(a) * (290 + 30 * glow))
            ctx.set_source_rgb(*GOLD)
            ctx.set_line_width(16)
            ctx.set_line_cap(1)
            ctx.stroke()
        P._ellipse(ctx, 0, -80, 170, 170)
        P._fill_stroke(ctx, (1, 0.93, 0.55), 8)
        P._rrect(ctx, -80, 90, 160, 110, 20)
        P._fill_stroke(ctx, (0.7, 0.72, 0.78), 8)
    elif name == "clock":
        P._ellipse(ctx, 0, 0, 250, 250)
        P._fill_stroke(ctx, PAPER, 10)
        for i in range(12):
            a = i / 12 * 2 * math.pi
            ctx.move_to(math.sin(a) * 200, -math.cos(a) * 200)
            ctx.line_to(math.sin(a) * 225, -math.cos(a) * 225)
            ctx.set_source_rgb(*INK)
            ctx.set_line_width(10)
            ctx.stroke()
        for length, speed, w in ((150, 12, 16), (200, 60, 10)):
            a = u * speed
            ctx.move_to(0, 0)
            ctx.line_to(math.sin(a) * length, -math.cos(a) * length)
            ctx.set_source_rgb(*(RED if w == 10 else INK))
            ctx.set_line_width(w)
            ctx.set_line_cap(1)
            ctx.stroke()
    elif name == "storm":
        for i in range(8):  # rain
            x = -220 + i * 62
            y = 90 + ((t * 160 + i * 47) % 220)
            ctx.move_to(x, y)
            ctx.line_to(x - 14, y + 50)
            ctx.set_source_rgb(*TEAL)
            ctx.set_line_width(10)
            ctx.set_line_cap(1)
            ctx.stroke()
        for cx, cy, r in ((-150, -40, 120), (20, -100, 160), (180, -30, 120)):
            ctx.arc(cx, cy, r, 0, 2 * math.pi)
            ctx.new_sub_path()
        P._rrect(ctx, -260, -40, 540, 130, 60)
        P._fill_stroke(ctx, (0.55, 0.58, 0.66), 8)
        if int(t * 2) % 3 == 0:
            ctx.move_to(30, 60)
            ctx.line_to(-30, 180)
            ctx.line_to(20, 180)
            ctx.line_to(-30, 300)
            ctx.set_source_rgb(*GOLD)
            ctx.set_line_width(14)
            ctx.stroke()
    elif name == "trophy":
        ctx.scale(pop(u * 2), pop(u * 2))
        ctx.move_to(-170, -200)
        ctx.line_to(170, -200)
        ctx.curve_to(170, 40, 60, 80, 0, 80)
        ctx.curve_to(-60, 80, -170, 40, -170, -200)
        P._fill_stroke(ctx, GOLD, 9)
        for s in (-1, 1):
            ctx.arc(s * 190, -100, 70, 0, 2 * math.pi)
            ctx.set_source_rgb(*INK)
            ctx.set_line_width(14)
            ctx.stroke()
        P._rrect(ctx, -40, 80, 80, 100, 8)
        P._fill_stroke(ctx, GOLD, 8)
        P._rrect(ctx, -140, 180, 280, 70, 14)
        P._fill_stroke(ctx, (0.5, 0.32, 0.2), 8)
    elif name == "deal":  # two arms meet in a handshake, then a sparkle
        k = ease(u * 1.6)
        for side, sleeve in ((-1, TEAL), (1, NAVY)):
            x_end = side * (40 + 260 * (1 - k))
            P._rrect(ctx, min(side * 520, x_end), -55, abs(side * 520 - x_end), 110, 40)
            P._fill_stroke(ctx, sleeve, 8)
        if k > 0.95:
            P._rrect(ctx, -120, -75, 240, 150, 60)
            P._fill_stroke(ctx, (0.93, 0.76, 0.60), 8)
            for i in range(3):
                ctx.move_to(-60 + i * 45, -60)
                ctx.line_to(-40 + i * 45, 60)
                ctx.set_source_rgb(*INK)
                ctx.set_line_width(6)
                ctx.stroke()
            sp = min(1.0, (u - 0.6) * 4) if u > 0.6 else 0
            for i in range(8):
                a = i / 8 * 2 * math.pi
                ctx.move_to(math.cos(a) * 170, math.sin(a) * 170 - 20)
                ctx.line_to(math.cos(a) * (170 + 90 * sp), math.sin(a) * (170 + 90 * sp) - 20)
                ctx.set_source_rgba(*GOLD, sp)
                ctx.set_line_width(12)
                ctx.set_line_cap(1)
                ctx.stroke()
    elif name == "mail":
        ctx.translate(-500 + 500 * ease(u * 1.4), -100 * math.sin(ease(u * 1.4) * math.pi))
        P._rrect(ctx, -220, -140, 440, 280, 20)
        P._fill_stroke(ctx, PAPER, 9)
        ctx.move_to(-220, -140)
        ctx.line_to(0, 40)
        ctx.line_to(220, -140)
        ctx.set_source_rgb(*INK)
        ctx.set_line_width(9)
        ctx.stroke()
    elif name == "warning":
        s = 1 + 0.05 * math.sin(t * 8)
        ctx.scale(s, s)
        ctx.move_to(0, -250)
        ctx.line_to(260, 200)
        ctx.line_to(-260, 200)
        ctx.close_path()
        P._fill_stroke(ctx, GOLD, 12)
        text(ctx, "!", 0, 160, 300, INK)
    elif name == "heart":
        s = 1 + 0.08 * abs(math.sin(t * 4))
        ctx.scale(s, s)
        ctx.move_to(0, 200)
        ctx.curve_to(-320, -20, -160, -280, 0, -110)
        ctx.curve_to(160, -280, 320, -20, 0, 200)
        P._fill_stroke(ctx, RED, 10)
    elif name == "users":
        n = 1 + int(ease(u * 1.2) * 8)
        for i in range(n):
            x, y = -360 + (i % 5) * 180, -120 + (i // 5) * 230
            P._ellipse(ctx, x, y - 40, 50, 50)
            P._fill_stroke(ctx, [TEAL, GOLD, RED, GREEN][i % 4], 6)
            ctx.arc(x, y + 80, 80, math.pi, 2 * math.pi)
            ctx.close_path()
            P._fill_stroke(ctx, [TEAL, GOLD, RED, GREEN][i % 4], 6)
    elif name == "laptop":
        P._rrect(ctx, -300, -220, 600, 380, 20)
        P._fill_stroke(ctx, NAVY, 9)
        for i in range(6):
            w = (160 + (i * 97) % 300) * ease(u * 3 - i * 0.4)
            P._rrect(ctx, -250, -180 + i * 55, max(1, w), 24, 10)
            ctx.set_source_rgb(*[TEAL, GOLD, (0.8, 0.8, 0.9)][i % 3])
            ctx.fill()
        ctx.move_to(-360, 160)
        ctx.line_to(360, 160)
        ctx.line_to(400, 210)
        ctx.line_to(-400, 210)
        ctx.close_path()
        P._fill_stroke(ctx, (0.7, 0.72, 0.78), 9)
    elif name == "down":
        ctx.translate(0, -150 + 300 * ease(u * 1.2))
        ctx.move_to(-90, -200)
        ctx.line_to(90, -200)
        ctx.line_to(90, 40)
        ctx.line_to(190, 40)
        ctx.line_to(0, 230)
        ctx.line_to(-190, 40)
        ctx.line_to(-90, 40)
        ctx.close_path()
        P._fill_stroke(ctx, RED, 10)
    ctx.restore()
    label = str(show.get("label") or "")[:50]
    if label:
        text(ctx, label, 800, 840, fit(ctx, label, 72, 1400), (1, 1, 1), stroke=9)


DRAW = {"chart_up": lambda c, s, u: chart(c, s, u, True), "chart_down": lambda c, s, u: chart(c, s, u, False),
        "counter": counter, "timeline": timeline, "versus": versus, "steps": steps, "app": app, "map": map_,
        "icon": icon}


try:  # graphics the studio built for itself (engine/extras)
    from engine import extras as _X
    for _k, _m in _X.load()["graphics"].items():
        if _k not in DRAW:
            DRAW[_k] = (lambda m: lambda c, s, u: m.draw(c, s, u))(_m)
            KINDS = KINDS + (_k,)
            SFX[_k] = getattr(_m, "SFX", "pop") if isinstance(getattr(_m, "SFX", None), str) else "click"
except Exception as _e:
    print(f"[shows] extras: {type(_e).__name__}", flush=True)


def draw(ctx, show, k, u, fw, fh):
    """The graphic, centred in the frame, popping in (k) and animating (u)."""
    kind = show.get("kind")
    if kind not in DRAW:
        return
    # (kept above the speaker's name and the captions at the bottom of the frame)
    s = min(fw / 1600, fh / 900) * (0.74 if fh <= fw else 0.92) * pop(k)
    ctx.save()
    ctx.translate(fw / 2, fh * (0.43 if fh <= fw else 0.40))
    ctx.scale(s, s)
    ctx.translate(-800, -450)
    ctx.push_group()
    DRAW[kind](ctx, show, u)
    ctx.pop_group_to_source()
    ctx.paint_with_alpha(min(1.0, k * 1.6))
    ctx.restore()
