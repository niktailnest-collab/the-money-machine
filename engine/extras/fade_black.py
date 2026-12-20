"""A gentle dip to black and back."""
DESCRIBE = "a gentle dip to black and back: time passing quietly, a serious or sad turn, the next day"
TRANSITION = "fade_black"
DURATION = 1.2


def draw(ctx, u, fw, fh):
    from engine.extras import kit as K
    k = 1 - abs(2 * u - 1)
    a = min(1.0, K.ease(k) * 1.15) if k < 0.999 else 1.0
    if a > 0.001:
        ctx.set_source_rgba(0.02, 0.02, 0.04, a)
        ctx.paint()
