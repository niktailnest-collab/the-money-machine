"""A small gold trophy."""
DESCRIBE = "a small gold trophy: an award, winning a contest, first place, a proud moment"
PROP = "mini_trophy"
SFX = "shimmer"


def draw(ctx, x, y, scale, t):
    import math
    from engine.extras import kit as K
    s = scale
    ctx.save()
    ctx.translate(x, y)
    for d in (-1, 1):
        ctx.arc(d * 36 * s, -22 * s, 14 * s, 0, 2 * math.pi)
        ctx.set_source_rgb(*K.INK)
        ctx.set_line_width(8 * s)
        ctx.stroke()
        ctx.arc(d * 36 * s, -22 * s, 14 * s, 0, 2 * math.pi)
        ctx.set_source_rgb(*K.GOLD)
        ctx.set_line_width(3.5 * s)
        ctx.stroke()
    ctx.move_to(-38 * s, -48 * s)
    ctx.line_to(38 * s, -48 * s)
    ctx.curve_to(38 * s, 0, 12 * s, 10 * s, 0, 10 * s)
    ctx.curve_to(-12 * s, 10 * s, -38 * s, 0, -38 * s, -48 * s)
    K.fill_stroke(ctx, K.GOLD, 5 * s)
    K.rrect(ctx, -8 * s, 8 * s, 16 * s, 22 * s, 3 * s)
    K.fill_stroke(ctx, K.GOLD, 4 * s)
    K.rrect(ctx, -30 * s, 28 * s, 60 * s, 20 * s, 4 * s)
    K.fill_stroke(ctx, (0.45, 0.3, 0.2), 4 * s)
    K.star(ctx, 0, -24 * s, 12 * s)
    ctx.set_source_rgb(1, 0.95, 0.7)
    ctx.fill()
    ctx.restore()
