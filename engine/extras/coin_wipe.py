"""A giant gold coin spins in, fills the screen, and spins away revealing the next scene."""
DESCRIBE = "a giant spinning gold coin fills the screen and flips away to the next scene: money themes, 'then the money came'"
TRANSITION = "coin_wipe"
DURATION = 1.0
SFX = "cash_register"


def draw(ctx, u, fw, fh):
    import math
    from engine.extras import kit as K
    k = 1 - abs(2 * u - 1)
    if k <= 0.001:
        return
    R = math.hypot(fw, fh) / 2 * 1.08
    r = R * K.ease(min(1.0, k * 1.12))
    flip = abs(math.cos(u * math.pi * 3)) * 0.6 + 0.4 if k < 0.9 else 1.0
    ctx.save()
    ctx.translate(fw / 2, fh / 2)
    ctx.scale(flip, 1)
    K.ellipse(ctx, 0, 0, r, r)
    ctx.set_source_rgb(*K.GOLD)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.75, 0.5, 0.08)
    ctx.set_line_width(max(2, r * 0.04))
    ctx.stroke()
    K.ellipse(ctx, 0, 0, r * 0.8, r * 0.8)
    ctx.set_source_rgba(1, 1, 1, 0.3)
    ctx.set_line_width(max(2, r * 0.03))
    ctx.stroke()
    K.text(ctx, "$", 0, min(fw, fh) * 0.12 * (r / R), min(fw, fh) * 0.35 * (r / R) + 1, (0.7, 0.46, 0.05))
    ctx.restore()
