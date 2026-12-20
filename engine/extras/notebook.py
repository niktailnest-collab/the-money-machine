"""A spiral notebook with scribbles."""
DESCRIBE = "a spiral notebook full of scribbles: planning, ideas, a to-do list, studying"
PROP = "notebook"
SFX = "paper"


def draw(ctx, x, y, scale, t):
    from engine.extras import kit as K
    s = scale
    K.rrect(ctx, x - 40 * s, y - 50 * s, 80 * s, 100 * s, 6 * s)
    K.fill_stroke(ctx, K.TEAL, 5 * s)
    K.rrect(ctx, x - 32 * s, y - 42 * s, 66 * s, 86 * s, 4 * s)
    ctx.set_source_rgb(*K.PAPER)
    ctx.fill()
    for i in range(6):
        K.ellipse(ctx, x - 40 * s, y + (-40 + i * 16) * s, 6 * s, 4 * s)
        ctx.set_source_rgb(*K.INK)
        ctx.set_line_width(2.5 * s)
        ctx.stroke()
    for i in range(5):
        ctx.move_to(x - 22 * s, y + (-26 + i * 15) * s)
        for j in range(5):
            ctx.line_to(x + (-18 + j * 10) * s, y + (-26 + i * 15 + (3 if j % 2 else -3)) * s)
        ctx.set_source_rgba(*K.INK, 0.5)
        ctx.set_line_width(2.5 * s)
        ctx.stroke()
