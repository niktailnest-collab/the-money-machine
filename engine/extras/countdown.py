"""A stopwatch whose ring empties while its number counts down to zero."""
DESCRIBE = ("a stopwatch ring empties while its number counts down to 0 (value = '48 hours', '7 days'): a deadline, "
            "time running out, a race against the clock")
KIND = "countdown"
SFX = "tick_tock"
DEMO = {"value": "48 hours", "label": "until launch"}


def draw(ctx, show, u):
    import math
    import re
    from engine.extras import kit as K
    val = K.value(show, 20)
    n = K.number(val)
    g = K.seg(u, 0.05, 0.85)
    cx, cy, r = 800, 470, 300
    ctx.save()  # a little shake when it reaches zero
    if u > 0.85:
        ctx.translate(800, 470)
        ctx.rotate(0.03 * math.sin(u * 120) * (1 - K.lin(u, 0.85, 1.0)))
        ctx.translate(-800, -470)
    K.rrect(ctx, cx - 50, cy - r - 90, 100, 70, 16)  # the crown and button
    K.fill_stroke(ctx, (0.75, 0.77, 0.84), 7)
    K.rrect(ctx, cx - 30, cy - r - 40, 60, 50, 10)
    K.fill_stroke(ctx, (0.75, 0.77, 0.84), 7)
    ctx.save()
    ctx.translate(cx + r * 0.78, cy - r * 0.78)
    ctx.rotate(math.pi / 4)
    K.rrect(ctx, -26, -50, 52, 60, 12)
    K.fill_stroke(ctx, K.RED, 7)
    ctx.restore()
    K.ellipse(ctx, cx, cy, r, r)
    K.fill_stroke(ctx, K.PAPER, 10)
    left = 1 - g
    col = K.GREEN if left > 0.5 else K.GOLD if left > 0.2 else K.RED
    if left > 0.001:
        ctx.move_to(cx, cy)
        ctx.arc(cx, cy, r - 30, -math.pi / 2, -math.pi / 2 + 2 * math.pi * left)
        ctx.close_path()
        ctx.set_source_rgba(*col, 0.85)
        ctx.fill()
    for i in range(12):
        a = i / 12 * 2 * math.pi
        ctx.move_to(cx + math.sin(a) * (r - 22), cy - math.cos(a) * (r - 22))
        ctx.line_to(cx + math.sin(a) * (r - 52), cy - math.cos(a) * (r - 52))
        ctx.set_source_rgb(*K.INK)
        ctx.set_line_width(8)
        ctx.set_line_cap(1)
        ctx.stroke()
    a = -2 * math.pi * left  # the hand sweeps back to 12
    ctx.move_to(cx, cy)
    ctx.line_to(cx + math.sin(-a) * (r - 70), cy - math.cos(-a) * (r - 70))
    ctx.set_source_rgb(*K.INK)
    ctx.set_line_width(12)
    ctx.stroke()
    K.ellipse(ctx, cx, cy, 20, 20)
    K.fill_stroke(ctx, K.INK, 4)
    if n is not None:
        unit = re.sub(r"^[^a-zA-Z]*-?\d[\d,]*\.?\d*\s*", "", val).strip()[:12]
        cur = n * left
        s = f"{cur:,.0f}" if n >= 10 or cur == 0 else f"{cur:.1f}"
        s = f"{s} {unit}" if unit else s
        K.rrect(ctx, cx - 220, cy + 70, 440, 130, 30)
        K.fill_stroke(ctx, K.NAVY, 6)
        K.text(ctx, s, cx, cy + 165, K.fit(ctx, s, 84, 400), K.WHITE)
    ctx.restore()
    lab = K.label(show)
    if lab:
        K.text(ctx, lab, 800, 870, K.fit(ctx, lab, 58, 1400), K.WHITE, stroke=8)
