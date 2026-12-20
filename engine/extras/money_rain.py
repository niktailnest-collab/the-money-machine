"""Banknotes flutter down across the frame."""
DESCRIBE = "banknotes flutter down across the frame: making it rain, a big payday, the money finally coming in"
EFFECT = "money_rain"
SFX = "cash_register"


def draw(ctx, t, u, fw, fh):
    import math
    import random
    from engine.extras import kit as K
    s = min(fw, fh) / 1080
    rnd = random.Random(8)
    fade = 1 - K.seg(u, 0.88, 1.0)
    for i in range(26):
        x0, sp, ph, w = rnd.random(), rnd.uniform(0.25, 0.45), rnd.uniform(0, 6.3), rnd.uniform(90, 140) * s
        start = rnd.uniform(0, 1)
        y = ((start + u * sp * 2.5) % 1.25 - 0.15) * fh if u > 0.02 or start < 0.15 else -200
        x = x0 * fw + math.sin(t * 1.6 + ph) * 60 * s
        if 0.3 < x / fw < 0.7 and 0.15 < y / fh < 0.6:  # (thinner over the faces)
            continue
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(1, 0.55 + 0.45 * math.cos(t * 3 + ph))
        ctx.push_group()
        K.bill(ctx, 0, 0, w, math.sin(t * 2 + ph) * 0.6)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(fade)
        ctx.restore()
