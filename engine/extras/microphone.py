"""A podcast microphone."""
DESCRIBE = "a podcast microphone: an interview, a podcast, a talk, going public with the story"
PROP = "microphone"


def draw(ctx, x, y, scale, t):
    from engine.extras import kit as K
    s = scale
    K.rrect(ctx, x - 7 * s, y + 4 * s, 14 * s, 46 * s, 5 * s)
    K.fill_stroke(ctx, (0.25, 0.26, 0.30), 4 * s)
    K.rrect(ctx, x - 24 * s, y - 50 * s, 48 * s, 62 * s, 24 * s)
    K.fill_stroke(ctx, (0.55, 0.57, 0.63), 5 * s)
    for i in range(4):
        ctx.rectangle(x - 18 * s, y + (-38 + i * 11) * s, 36 * s, 3 * s)
        ctx.set_source_rgba(*K.INK, 0.45)
        ctx.fill()
    K.rrect(ctx, x - 27 * s, y + 4 * s, 54 * s, 8 * s, 4 * s)
    K.fill_stroke(ctx, K.RED, 3 * s)
