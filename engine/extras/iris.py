"""A cartoon iris: a black circle closes in on the middle and opens again on the new scene."""
DESCRIBE = "a classic cartoon iris: a circle closes to black and opens on the next scene: 'meanwhile', the end of a chapter"
TRANSITION = "iris"
DURATION = 1.0
SFX = "swoosh_up"


def draw(ctx, u, fw, fh):
    import math
    import cairocffi as cairo
    from engine.extras import kit as K
    k = 1 - abs(2 * u - 1)  # 0 -> 1 (closed) -> 0
    if k <= 0.001:
        return
    R = math.hypot(fw, fh) / 2 * 1.02
    r = R * (1 - k)
    if k > 0.94:
        r = 0
    ctx.rectangle(0, 0, fw, fh)
    if r > 0.5:
        ctx.arc(fw / 2, fh / 2, r, 0, 2 * math.pi)
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    ctx.set_source_rgb(0.04, 0.04, 0.07)
    ctx.fill()
    ctx.set_fill_rule(cairo.FILL_RULE_WINDING)
