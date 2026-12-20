"""A plain energy-drink can (no brand)."""
DESCRIBE = "a plain energy drink can (no brand): an all-nighter, hustle, running on caffeine"
PROP = "energy_drink"


def draw(ctx, x, y, scale, t):
    from engine.extras import kit as K
    s = scale
    K.rrect(ctx, x - 22 * s, y - 46 * s, 44 * s, 92 * s, 8 * s)
    K.fill_stroke(ctx, K.SKY, 5 * s)
    ctx.move_to(x - 8 * s, y - 24 * s)
    ctx.line_to(x + 8 * s, y - 2 * s)
    ctx.line_to(x - 2 * s, y)
    ctx.line_to(x + 10 * s, y + 24 * s)
    ctx.line_to(x - 10 * s, y + 2 * s)
    ctx.line_to(x, y)
    ctx.close_path()
    ctx.set_source_rgb(*K.GOLD)
    ctx.fill()
    K.rrect(ctx, x - 18 * s, y - 50 * s, 36 * s, 8 * s, 3 * s)
    K.fill_stroke(ctx, K.GREY, 3 * s)
    ctx.rectangle(x - 14 * s, y - 36 * s, 5 * s, 70 * s)
    ctx.set_source_rgba(1, 1, 1, 0.35)
    ctx.fill()
