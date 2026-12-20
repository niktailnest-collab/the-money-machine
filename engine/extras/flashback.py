"""Warm sepia tones with soft hazy edges: the past."""
DESCRIBE = "warm sepia tones and soft hazy edges: a flashback, years ago, a memory (pair with ' young' characters)"
EFFECT = "flashback"
SFX = "shimmer"


def draw(ctx, t, u, fw, fh):
    import math
    import cairocffi as cairo
    from engine.extras import kit as K
    k = K.seg(u, 0.0, 0.12)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_HSL_SATURATION)
    ctx.set_source_rgba(0.5, 0.5, 0.5, 0.6 * k)
    ctx.paint()
    ctx.set_operator(cairo.OPERATOR_SOFT_LIGHT)
    ctx.set_source_rgba(0.85, 0.6, 0.3, 0.65 * k)
    ctx.paint()
    ctx.restore()
    r = math.hypot(fw, fh) / 2
    g = cairo.RadialGradient(fw / 2, fh / 2, r * 0.55, fw / 2, fh / 2, r)
    g.add_color_stop_rgba(0, 1, 0.95, 0.85, 0)
    g.add_color_stop_rgba(1, 1, 0.93, 0.80, 0.55 * k)
    ctx.set_source(g)
    ctx.paint()
    _ = K
