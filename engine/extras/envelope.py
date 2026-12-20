"""A sealed envelope with a red seal."""
DESCRIBE = "a sealed envelope: an offer letter, a rejection, a cheque in the mail, a big email"
PROP = "envelope"
SFX = "paper"


def draw(ctx, x, y, scale, t):
    from engine.extras import kit as K
    s = scale
    K.rrect(ctx, x - 55 * s, y - 36 * s, 110 * s, 72 * s, 6 * s)
    K.fill_stroke(ctx, K.PAPER, 5 * s)
    ctx.move_to(x - 53 * s, y - 33 * s)
    ctx.line_to(x, y + 6 * s)
    ctx.line_to(x + 53 * s, y - 33 * s)
    ctx.set_source_rgb(*K.INK)
    ctx.set_line_width(4 * s)
    ctx.stroke()
    K.ellipse(ctx, x, y + 4 * s, 11 * s, 11 * s)
    K.fill_stroke(ctx, K.RED, 3 * s)
