"""Soft snowflakes drifting down."""
DESCRIBE = "soft snowflakes drift down over a slightly cooler picture: winter, a quiet calm moment, holidays, time frozen"
EFFECT = "snow"
SFX = "shimmer"


def draw(ctx, t, u, fw, fh):
    import math
    import random
    from engine.extras import kit as K
    k = K.seg(u, 0.0, 0.15)
    ctx.set_source_rgba(0.75, 0.85, 1.0, 0.10 * k)
    ctx.paint()
    s = min(fw, fh) / 1080
    rnd = random.Random(3)
    for i in range(90):
        x0, sp, r, ph = rnd.random(), rnd.uniform(0.08, 0.18), rnd.uniform(3, 9) * s, rnd.uniform(0, 6.3)
        y = ((rnd.random() + t * sp) % 1.1 - 0.05) * fh
        x = x0 * fw + math.sin(t * 0.9 + ph) * 30 * s
        K.ellipse(ctx, x, y, r, r)
        ctx.set_source_rgba(1, 1, 1, 0.85 * k)
        ctx.fill()
