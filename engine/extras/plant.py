"""A little potted plant."""
DESCRIBE = "a little potted plant (best on a desk): a cosy home office, growth, a fresh start"
PROP = "plant"


def draw(ctx, x, y, scale, t):
    import math
    from engine.extras import kit as K
    s = scale
    for i, a in enumerate((-0.9, -0.4, 0.05, 0.5, 0.95)):
        ctx.save()
        ctx.translate(x, y + 5 * s)
        ctx.rotate(a + 0.04 * math.sin(t * 1.2 + i))
        K.ellipse(ctx, 0, -32 * s, 11 * s, 30 * s)
        K.fill_stroke(ctx, K.GREEN if i % 2 else (0.22, 0.62, 0.38), 4 * s)
        ctx.restore()
    ctx.move_to(x - 30 * s, y + 4 * s)
    ctx.line_to(x + 30 * s, y + 4 * s)
    ctx.line_to(x + 22 * s, y + 50 * s)
    ctx.line_to(x - 22 * s, y + 50 * s)
    ctx.close_path()
    K.fill_stroke(ctx, K.ORANGE, 5 * s)
