"""Horizontal blinds close over the picture and open again."""
DESCRIBE = "horizontal blinds close over the picture and open on the next scene: an office change, a new day at work"
TRANSITION = "blinds"
DURATION = 0.9
SFX = "click"


def draw(ctx, u, fw, fh):
    from engine.extras import kit as K
    n = 8
    k = K.ease(1 - abs(2 * u - 1))
    if k <= 0.001:
        return
    h = fh / n
    for i in range(n):
        y = i * h
        bh = h * min(1.0, k * 1.08) + (1 if k > 0.98 else 0)
        if u < 0.5:  # closing from the top of each slat, opening toward the bottom
            ctx.rectangle(0, y, fw, bh)
        else:
            ctx.rectangle(0, y + h - bh, fw, bh)
        ctx.set_source_rgb(*(K.NAVY if i % 2 else (0.14, 0.18, 0.32)))
        ctx.fill()
