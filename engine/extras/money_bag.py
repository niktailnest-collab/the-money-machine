"""A bulging money bag with a $ on it."""
DESCRIBE = "a bulging money bag with a $: profit, a payout, a funding round, savings"
PROP = "money_bag"
SFX = "cash_register"


def draw(ctx, x, y, scale, t):
    from engine.extras import kit as K
    s = scale
    ctx.save()
    ctx.translate(x, y)
    ctx.move_to(-14 * s, -34 * s)
    ctx.curve_to(-60 * s, -10 * s, -58 * s, 50 * s, 0, 50 * s)
    ctx.curve_to(58 * s, 50 * s, 60 * s, -10 * s, 14 * s, -34 * s)
    ctx.close_path()
    K.fill_stroke(ctx, (0.80, 0.66, 0.42), 5 * s)
    ctx.move_to(-14 * s, -34 * s)
    ctx.line_to(-24 * s, -50 * s)
    ctx.line_to(24 * s, -50 * s)
    ctx.line_to(14 * s, -34 * s)
    ctx.close_path()
    K.fill_stroke(ctx, (0.80, 0.66, 0.42), 5 * s)
    K.rrect(ctx, -18 * s, -38 * s, 36 * s, 8 * s, 3 * s)
    K.fill_stroke(ctx, K.RED, 3 * s)
    K.text(ctx, "$", 0, 30 * s, 56 * s, (0.25, 0.45, 0.2))
    ctx.restore()
