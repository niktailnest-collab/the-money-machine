"""A signed contract: a page of lines with a signature scrawl."""
DESCRIBE = "a contract page with a signature: signing a deal, a job offer, an investment, a lease"
PROP = "contract"
SFX = "paper"


def draw(ctx, x, y, scale, t):
    from engine.extras import kit as K
    s = scale
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(-0.05)
    K.rrect(ctx, -38 * s, -50 * s, 76 * s, 100 * s, 5 * s)
    K.fill_stroke(ctx, K.WHITE, 5 * s)
    for i in range(5):
        ctx.rectangle(-26 * s, (-36 + i * 11) * s, (52 - (i % 2) * 14) * s, 4 * s)
        ctx.set_source_rgba(*K.INK, 0.35)
        ctx.fill()
    ctx.move_to(-24 * s, 32 * s)  # the signature
    ctx.curve_to(-14 * s, 14 * s, -8 * s, 44 * s, 2 * s, 26 * s)
    ctx.curve_to(8 * s, 16 * s, 14 * s, 40 * s, 26 * s, 26 * s)
    ctx.set_source_rgb(0.15, 0.3, 0.75)
    ctx.set_line_width(3.5 * s)
    ctx.stroke()
    ctx.rectangle(-26 * s, 38 * s, 52 * s, 2.5 * s)
    ctx.set_source_rgb(*K.INK)
    ctx.fill()
    ctx.restore()
