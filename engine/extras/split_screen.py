"""A bold slanted divider splits the frame into two tinted panels, comic-style."""
DESCRIBE = ("a bold slanted divider splits the frame into a cool left and a warm right panel: two sides, a phone "
            "call between two people, two lives at once, us vs them")
EFFECT = "split_screen"
SFX = "swoosh_up"


def draw(ctx, t, u, fw, fh):
    from engine.extras import kit as K
    k = K.seg(u, 0.0, 0.12)
    s = min(fw, fh) / 1080
    slant = fw * 0.05
    w = 26 * s
    top = -fh * 0.1
    bot = top + (fh * 1.2) * k
    cx = fw / 2
    xt, xb = cx + slant, cx - slant

    def side(sign):
        ctx.new_path()
        ctx.move_to(xt, -10)
        ctx.line_to(xb, fh + 10)
        ctx.line_to(-10 if sign < 0 else fw + 10, fh + 10)
        ctx.line_to(-10 if sign < 0 else fw + 10, -10)
        ctx.close_path()
    side(-1)
    ctx.set_source_rgba(0.2, 0.45, 0.9, 0.13 * k)
    ctx.fill()
    side(1)
    ctx.set_source_rgba(1.0, 0.6, 0.2, 0.13 * k)
    ctx.fill()
    ctx.save()
    ctx.rectangle(0, top, fw, bot - top)
    ctx.clip()
    ctx.move_to(xt - w, -10)
    ctx.line_to(xt + w, -10)
    ctx.line_to(xb + w, fh + 10)
    ctx.line_to(xb - w, fh + 10)
    ctx.close_path()
    K.fill_stroke(ctx, K.WHITE, 6 * s)
    ctx.restore()
