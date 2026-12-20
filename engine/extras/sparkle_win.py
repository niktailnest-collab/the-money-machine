"""Golden sparkles twinkle around the edges of the frame, with a warm glow."""
DESCRIBE = "golden sparkles twinkle around the frame's edges with a warm glow: a win, success, something magical"
EFFECT = "sparkle_win"
SFX = "shimmer"


def draw(ctx, t, u, fw, fh):
    import math
    import random
    import cairocffi as cairo
    from engine.extras import kit as K
    k = K.seg(u, 0.0, 0.15) * (1 - K.seg(u, 0.85, 1.0) * 0.6)
    g = cairo.RadialGradient(fw / 2, fh / 2, min(fw, fh) * 0.35, fw / 2, fh / 2, max(fw, fh) * 0.7)
    g.add_color_stop_rgba(0, 1, 0.85, 0.4, 0)
    g.add_color_stop_rgba(1, 1, 0.8, 0.3, 0.28 * k)
    ctx.set_source(g)
    ctx.paint()
    rnd = random.Random(5)
    s = min(fw, fh) / 1080
    for i in range(26):
        edge = rnd.random()
        x = rnd.uniform(0, 1) * fw
        y = rnd.uniform(0, 1) * fh
        if 0.22 < x / fw < 0.78 and 0.15 < y / fh < 0.85:  # (keep them off the middle, where faces are)
            x = fw * (rnd.uniform(0, 0.2) if edge < 0.5 else rnd.uniform(0.8, 1.0))
        tw = 0.5 + 0.5 * math.sin(t * 2 * math.pi * rnd.uniform(0.5, 1.1) + rnd.uniform(0, 6))
        K.sparkle(ctx, x, y - u * 30 * s, (18 + 30 * rnd.random()) * s * tw * k, (1.0, 0.86, 0.35) if i % 3 else K.WHITE,
                  0.9 * k)
