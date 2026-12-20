"""A glowing light bulb."""
DESCRIBE = "a glowing light bulb held up: an idea, the moment it clicked, inspiration"
PROP = "lightbulb"
SFX = "ding"


def draw(ctx, x, y, scale, t):
    import math
    from engine.extras import kit as K
    s = scale
    glow = 0.5 + 0.5 * math.sin(t * 3)
    for i in range(8):
        a = i / 8 * 2 * math.pi
        ctx.move_to(x + math.cos(a) * 40 * s, y - 14 * s + math.sin(a) * 40 * s)
        ctx.line_to(x + math.cos(a) * (50 + 6 * glow) * s, y - 14 * s + math.sin(a) * (50 + 6 * glow) * s)
        ctx.set_source_rgb(*K.GOLD)
        ctx.set_line_width(5 * s)
        ctx.set_line_cap(1)
        ctx.stroke()
    K.ellipse(ctx, x, y - 14 * s, 30 * s, 30 * s)
    K.fill_stroke(ctx, (1, 0.93, 0.55), 5 * s)
    K.rrect(ctx, x - 14 * s, y + 14 * s, 28 * s, 26 * s, 5 * s)
    K.fill_stroke(ctx, K.GREY, 4 * s)
