"""Three bold colour bands sweep across the frame, slanted, and sweep off again."""
DESCRIBE = "three bold slanted colour bands sweep across and off: an energetic change of place, a new chapter, a jump in time"
TRANSITION = "color_swipe"
DURATION = 0.8
SFX = "whoosh"


def draw(ctx, u, fw, fh):
    from engine.extras import kit as K
    slant = fh * 0.35
    cols = (K.GOLD, K.TEAL, K.NAVY)
    span = fw + slant
    for i, col in enumerate(cols):  # each band's leading edge comes in, then its trailing edge goes out
        d = i * 0.06
        lead = K.ease(K.lin(u, d, 0.5)) * span
        trail = K.ease(K.lin(u, 0.5, 1.0 - 0.12 + d)) * span
        if lead - trail < 1:
            continue
        x0, x1 = -slant + trail, -slant + lead
        ctx.move_to(x0, fh)
        ctx.line_to(x0 + slant, 0)
        ctx.line_to(x1 + slant, 0)
        ctx.line_to(x1, fh)
        ctx.close_path()
        ctx.set_source_rgb(*col)
        ctx.fill()
