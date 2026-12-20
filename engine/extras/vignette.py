"""The edges of the frame close in, dark and a little red: tension."""
DESCRIBE = "the frame's edges darken and close in with a faint red, slowly breathing: tension, pressure, danger, doubt"
EFFECT = "vignette"
SFX = "heartbeat"


def draw(ctx, t, u, fw, fh):
    import math
    import cairocffi as cairo
    from engine.extras import kit as K
    k = K.seg(u, 0.0, 0.4) * (0.92 + 0.08 * math.sin(t * 2 * math.pi * 0.8))
    r = math.hypot(fw, fh) / 2
    g = cairo.RadialGradient(fw / 2, fh / 2, r * (0.62 - 0.12 * k), fw / 2, fh / 2, r * 1.02)
    g.add_color_stop_rgba(0, 0.05, 0.0, 0.02, 0)
    g.add_color_stop_rgba(0.55, 0.18, 0.02, 0.04, 0.42 * k)
    g.add_color_stop_rgba(1, 0.06, 0.0, 0.02, 0.85 * k)
    ctx.set_source(g)
    ctx.paint()
    _ = K
