"""A burst of colourful confetti tumbling down from the top."""
DESCRIBE = "colourful confetti bursts from the top and tumbles down: a celebration, a milestone, a launch day, a party"
EFFECT = "confetti"
SFX = "cheer_crowd"


def draw(ctx, t, u, fw, fh):
    import math
    import random
    from engine.extras import kit as K
    s = min(fw, fh) / 1080
    rnd = random.Random(21)
    fade = 1 - K.seg(u, 0.85, 1.0)
    for i in range(120):
        x0, vy, spin, w = rnd.random(), rnd.uniform(0.35, 0.7), rnd.uniform(2, 6), rnd.uniform(12, 22) * s
        delay = rnd.uniform(0, 0.25)
        p = max(0.0, u - delay) * 2.2  # (by u, not t: the burst always starts with the line)
        if p <= 0:
            continue
        y = -0.08 * fh + p * vy * fh * 1.3
        if y > fh + 40:
            continue
        x = x0 * fw + math.sin(p * 4 + i) * 50 * s
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(p * spin + i)
        ctx.scale(1, abs(math.cos(p * spin * 1.3 + i)) * 0.8 + 0.2)
        ctx.rectangle(-w / 2, -w * 0.3, w, w * 0.6)
        ctx.set_source_rgba(*K.PALETTE[i % len(K.PALETTE)], fade)
        ctx.fill()
        ctx.restore()
