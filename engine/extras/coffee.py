"""A steaming coffee mug."""
DESCRIBE = "a steaming coffee mug: late nights, early mornings, grinding, a calm chat"
PROP = "coffee"


def draw(ctx, x, y, scale, t):
    import math
    from engine.extras import kit as K
    s = scale
    ctx.save()
    ctx.translate(x, y)
    for i in range(2):  # steam
        ph = t * 1.5 + i * 2
        ctx.move_to(-12 * s + i * 22 * s, -22 * s)
        ctx.curve_to(-22 * s + i * 22 * s + 8 * s * math.sin(ph), -38 * s, -2 * s + i * 22 * s, -46 * s,
                     -12 * s + i * 22 * s + 6 * s * math.sin(ph + 1), -60 * s)
        ctx.set_source_rgba(1, 1, 1, 0.75)
        ctx.set_line_width(6 * s)
        ctx.set_line_cap(1)
        ctx.stroke()
    ctx.arc(32 * s, 12 * s, 17 * s, -math.pi / 2, math.pi / 2)  # handle
    ctx.set_source_rgb(*K.INK)
    ctx.set_line_width(14 * s)
    ctx.stroke()
    ctx.arc(32 * s, 12 * s, 17 * s, -math.pi / 2, math.pi / 2)
    ctx.set_source_rgb(*K.RED)
    ctx.set_line_width(6 * s)
    ctx.stroke()
    K.rrect(ctx, -34 * s, -20 * s, 68 * s, 70 * s, 12 * s)
    K.fill_stroke(ctx, K.RED, 5 * s)
    K.ellipse(ctx, 0, -20 * s, 34 * s, 7 * s)
    K.fill_stroke(ctx, (0.35, 0.2, 0.12), 4 * s)
    ctx.rectangle(-22 * s, 4 * s, 10 * s, 30 * s)
    ctx.set_source_rgba(1, 1, 1, 0.3)
    ctx.fill()
    ctx.restore()
