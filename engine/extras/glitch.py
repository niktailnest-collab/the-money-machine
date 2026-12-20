"""A gentle digital glitch: now and then a few slices of the picture slip sideways with a colour fringe."""
DESCRIBE = ("a gentle digital glitch: slices of the picture slip sideways in short bursts (slow, never flashing): a "
            "bug, AI weirdness, something going wrong, a system breaking")
EFFECT = "glitch"
SFX = "glitch_buzz"


def draw(ctx, t, u, fw, fh):
    import random
    from engine.extras import kit as K
    burst = int(t * 1.3)  # about one burst a second, each a fifth of a second long
    if (t * 1.3) % 1.0 > 0.26 and u > 0.04:
        return
    rnd = random.Random(burst * 7919)
    snap = K.snapshot(ctx)
    for _ in range(rnd.randint(3, 5)):
        y = rnd.uniform(0.1, 0.85) * fh
        h = rnd.uniform(0.03, 0.09) * fh
        dx = rnd.choice((-1, 1)) * rnd.uniform(0.015, 0.04) * fw
        ctx.save()
        ctx.rectangle(0, y, fw, h)
        ctx.clip()
        K.repaint(ctx, snap, fw, fh, dx=dx)
        ctx.set_source_rgba(*rnd.choice(((0.2, 0.9, 1.0), (1.0, 0.25, 0.6))), 0.16)
        ctx.paint()
        ctx.restore()
    ctx.rectangle(0, 0, fw, fh)
    ctx.set_source_rgba(0.1, 0.9, 1.0, 0.05)
    ctx.fill()
