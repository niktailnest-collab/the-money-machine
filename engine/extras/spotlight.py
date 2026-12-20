"""Everything goes dark except a soft spotlight on the middle of the frame."""
DESCRIBE = "the room goes dark except a soft spotlight in the middle: all eyes on one person, a big moment, on stage"
EFFECT = "spotlight"
SFX = "impact"


def draw(ctx, t, u, fw, fh):
    import cairocffi as cairo
    from engine.extras import kit as K
    k = K.seg(u, 0.0, 0.12)
    r = min(fw, fh) * 0.42
    g = cairo.RadialGradient(fw / 2, fh * 0.45, r * 0.75, fw / 2, fh * 0.45, r * 1.5)
    g.add_color_stop_rgba(0, 0, 0, 0.03, 0)
    g.add_color_stop_rgba(1, 0, 0, 0.03, 0.72 * k)
    ctx.set_source(g)
    ctx.paint()
    _ = K
