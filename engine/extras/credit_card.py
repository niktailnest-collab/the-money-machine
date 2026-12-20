"""A generic credit card (no real bank or brand)."""
DESCRIBE = "a generic credit card (no brand): paying, maxed-out debt, the first customer's payment, buying the tool"
PROP = "credit_card"


def draw(ctx, x, y, scale, t):
    from engine.extras import kit as K
    s = scale
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(-0.12)
    K.rrect(ctx, -56 * s, -36 * s, 112 * s, 72 * s, 9 * s)
    K.fill_stroke(ctx, K.PURPLE, 5 * s)
    K.rrect(ctx, -40 * s, -16 * s, 22 * s, 16 * s, 3 * s)
    K.fill_stroke(ctx, K.GOLD, 2.5 * s)
    for i in range(4):
        K.rrect(ctx, (-40 + i * 21) * s, 10 * s, 16 * s, 6 * s, 3 * s)
        ctx.set_source_rgba(1, 1, 1, 0.8)
        ctx.fill()
    K.ellipse(ctx, 34 * s, -20 * s, 8 * s, 8 * s)
    ctx.set_source_rgba(1, 1, 1, 0.55)
    ctx.fill()
    ctx.restore()
